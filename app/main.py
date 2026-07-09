"""
Economic Intelligence Platform — Main Entry Point
FastAPI application dengan scheduler untuk auto-ingestion berita ekonomi Indonesia.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel

from app.api import analysis, chatbot, news, recommendation
from app.core.config import settings
from app.core.logger import get_logger
from app.database.connection import engine, init_db
from app.services.task_manager import task_manager
from app.services.ingestion.google_news_scraper import GoogleNewsScraper
from app.services.ingestion.rss_scraper import RssScraper
from app.services.ingestion.bi_scraper import BiScraper
from app.services.ingestion.bps_scraper import BpsScraper
from app.services.ingestion.ojk_scraper import OjkScraper
from app.services.ingestion.article_filter import ArticleFilter
from app.services.nlp.analysis_pipeline import AnalysisPipeline
from app.services.impact.impact_engine import ImpactEngine
from app.repositories.article_repository import ArticleRepository
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.industry_repository import IndustryRepository
from app.database.connection import get_db_session

logger = get_logger(__name__)
scheduler = AsyncIOScheduler()


async def run_ingestion_pipeline():
    """Pipeline utama: scrape → preprocess → analyze → impact → simpan."""
    logger.info("=== Memulai pipeline ingestion berita ekonomi ===")
    try:
        async with get_db_session() as session:
            article_repo = ArticleRepository(session)
            analysis_repo = AnalysisRepository(session)
            industry_repo = IndustryRepository(session)

            # 1. Scraping dari semua sumber
            scrapers = [
                GoogleNewsScraper(),
                RssScraper(),
                BiScraper(),
                BpsScraper(),
                OjkScraper(),
            ]
            all_articles = []
            for scraper in scrapers:
                try:
                    articles = await scraper.fetch()
                    all_articles.extend(articles)
                    logger.info(f"{scraper.__class__.__name__}: {len(articles)} artikel")
                except Exception as e:
                    logger.error(f"Scraper {scraper.__class__.__name__} gagal: {e}")

            # 2. Deduplikasi & seleksi terbaik (cross-source)
            article_filter = ArticleFilter()
            best_articles = article_filter.filter(
                all_articles,
                max_articles=settings.PIPELINE_MAX_ARTICLES,
            )
            logger.info(f"ArticleFilter: {len(all_articles)} → {len(best_articles)} artikel terpilih")

            # 3. Simpan hanya artikel baru (belum ada di DB)
            new_articles = []
            for art in best_articles:
                exists = await article_repo.exists_by_url(art["url"])
                if not exists:
                    saved = await article_repo.create(art)
                    new_articles.append(saved)

            logger.info(f"Artikel baru disimpan: {len(new_articles)}")
            if not new_articles:
                return

            # 3. NLP Analysis
            pipeline = AnalysisPipeline(
                enable_zero_shot=settings.HF_ENABLE_ZERO_SHOT,
                enable_sentiment_model=settings.HF_ENABLE_SENTIMENT_MODEL,
            )

            faiss_texts = []
            faiss_ids = []

            for article in new_articles:
                try:
                    output = pipeline.process_article(article)
                    analysis = await analysis_repo.create(output.to_repository_dict())
                    article.is_processed = True

                    # 4. Industry Impact Analysis
                    impact_engine = ImpactEngine()
                    impacts = impact_engine.analyze(
                        topic=output.topic,
                        sentiment=output.sentiment,
                        content=article.content,
                        keywords=output.keywords,
                    )

                    for impact in impacts:
                        await industry_repo.create_impact({
                            "analysis_id": analysis.id,
                            **impact.to_dict(),
                        })
                    
                    # Persiapkan data untuk FAISS
                    faiss_texts.append(f"{article.title}. {output.topic}. {output.summary}")
                    faiss_ids.append(article.id)

                except Exception as e:
                    logger.error(f"Error analisis artikel {article.id}: {e}")

            # 5. Update FAISS Index
            if faiss_texts:
                try:
                    from app.services.rag.embeddings import get_embedding_service
                    from app.services.rag.vector_store import get_faiss_store
                    embedding_service = get_embedding_service()
                    faiss_store = get_faiss_store()
                    logger.info(f"Mengindeks {len(faiss_texts)} artikel baru ke FAISS...")
                    embeddings = embedding_service.embed_documents(faiss_texts)
                    faiss_store.add_vectors(faiss_ids, embeddings)
                    faiss_store.save_local()
                except Exception as e:
                    logger.error(f"Gagal memperbarui FAISS: {e}")

        logger.info("=== Pipeline ingestion selesai ===")

    except Exception as e:
        logger.error(f"Pipeline ingestion gagal: {e}", exc_info=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle handler: startup & shutdown."""
    logger.info("Starting Economic Intelligence Platform...")

    # Inisialisasi database
    await init_db()
    logger.info("Database initialized")
    
    # Load model embedding & FAISS index ke memori
    from app.services.rag.embeddings import get_embedding_service
    from app.services.rag.vector_store import get_faiss_store
    logger.info("Loading Embedding model and FAISS index...")
    get_embedding_service()
    get_faiss_store()
    logger.info("FAISS system ready")

    # Jalankan pipeline pertama kali saat startup
    asyncio.create_task(run_ingestion_pipeline())

    # Schedule pipeline setiap 6 jam
    scheduler.add_job(
        run_ingestion_pipeline,
        CronTrigger(hour="*/6"),
        id="ingestion_pipeline",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started — pipeline berjalan setiap 6 jam")

    yield

    # Shutdown
    scheduler.shutdown()
    logger.info("Scheduler stopped")


# ── FastAPI App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Economic Intelligence Platform",
    description="AI-powered platform untuk analisis berita ekonomi Indonesia dan dampak industri",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Routers
app.include_router(news.router, prefix="/api/v1/news", tags=["News"])
app.include_router(analysis.router, prefix="/api/v1/analysis", tags=["Analysis"])
app.include_router(recommendation.router, prefix="/api/v1/recommendations", tags=["Recommendations"])
app.include_router(chatbot.router, prefix="/api/v1/chatbot", tags=["Chatbot"])


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "Economic Intelligence Platform",
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "scheduler": scheduler.running}


class ScheduleRequest(BaseModel):
    frequency: str

@app.post("/api/v1/admin/trigger-pipeline", tags=["Admin"])
async def trigger_pipeline():
    """Trigger manual pipeline ingestion."""
    try:
        task_manager.start_task(run_ingestion_pipeline(), "Scraping Berita")
        return {"message": "Pipeline ingestion dimulai di latar belakang"}
    except Exception as e:
        return {"error": str(e)}

@app.post("/api/v1/admin/schedule", tags=["Admin"])
async def update_schedule(req: ScheduleRequest):
    """Update APScheduler interval."""
    freq = req.frequency
    if freq == "daily":
        trigger = CronTrigger(hour="0") # Runs at midnight
    elif freq == "12_hours":
        trigger = CronTrigger(hour="*/12")
    elif freq == "6_hours":
        trigger = CronTrigger(hour="*/6")
    else:
        return {"error": "Invalid frequency. Use daily, 12_hours, or 6_hours."}
    
    scheduler.reschedule_job("ingestion_pipeline", trigger=trigger)
    logger.info(f"Scheduler updated to frequency: {freq}")
    return {"message": f"Jadwal scraping diubah menjadi {freq}"}

@app.post("/api/v1/admin/run-analysis", tags=["Admin"])
async def run_analysis_manual():
    """Jalankan ulang analisis NLP dan Impact untuk artikel yang pending."""
    async def _run():
        logger.info("=== Memulai Analisis Manual ===")
        try:
            async with get_db_session() as session:
                article_repo = ArticleRepository(session)
                analysis_repo = AnalysisRepository(session)
                industry_repo = IndustryRepository(session)
                
                from sqlalchemy import select
                from app.database.models import Article
                
                # Cari artikel yang belum diproses
                result = await session.execute(select(Article).where(Article.is_processed == False))
                pending_articles = result.scalars().all()
                logger.info(f"Ditemukan {len(pending_articles)} artikel pending untuk dianalisis.")
                
                if not pending_articles:
                    return

                pipeline = AnalysisPipeline(
                    enable_zero_shot=settings.HF_ENABLE_ZERO_SHOT,
                    enable_sentiment_model=settings.HF_ENABLE_SENTIMENT_MODEL,
                )
                impact_engine = ImpactEngine()
                
                for article in pending_articles:
                    try:
                        output = pipeline.process_article(article)
                        analysis = await analysis_repo.create(output.to_repository_dict())
                        article.is_processed = True
                        
                        impacts = impact_engine.analyze(
                            topic=output.topic,
                            sentiment=output.sentiment,
                            content=article.content,
                            keywords=output.keywords,
                        )
                        for impact in impacts:
                            await industry_repo.create_impact({
                                "analysis_id": analysis.id,
                                **impact.to_dict(),
                            })
                    except Exception as e:
                        logger.error(f"Error analisis artikel {article.id}: {e}")
                
                await session.commit()
                logger.info("=== Analisis Manual Selesai ===")
        except Exception as e:
            logger.error(f"Analisis manual gagal: {e}")
            raise e
            
    try:
        task_manager.start_task(_run(), "Analisis NLP")
        return {"message": "Analisis NLP & Impact dijalankan di latar belakang"}
    except Exception as e:
        return {"error": str(e)}

@app.post("/api/v1/admin/reset-analysis", tags=["Admin"])
async def reset_analysis():
    """Hapus data analysis dan impact, tapi simpan artikel."""
    try:
        async with get_db_session() as session:
            from sqlalchemy import text
            # Nonaktifkan check foreign key sebentar jika pakai MySQL untuk truncate/delete
            await session.execute(text("SET FOREIGN_KEY_CHECKS=0;"))
            await session.execute(text("TRUNCATE TABLE industry_impact;"))
            await session.execute(text("TRUNCATE TABLE analysis;"))
            await session.execute(text("UPDATE articles SET is_processed = 0;"))
            await session.execute(text("SET FOREIGN_KEY_CHECKS=1;"))
            await session.commit()
            logger.info("Analysis data reset successfully.")
            return {"message": "Data analisis dan impact berhasil direset. Artikel tetap aman."}
    except Exception as e:
        logger.error(f"Gagal mereset analisis: {e}")
        return {"error": str(e)}

@app.delete("/api/v1/admin/purge-database", tags=["Admin"])
async def purge_database():
    """Hapus SELURUH data (articles, analysis, impact)."""
    try:
        async with get_db_session() as session:
            from sqlalchemy import text
            await session.execute(text("SET FOREIGN_KEY_CHECKS=0;"))
            await session.execute(text("TRUNCATE TABLE industry_impact;"))
            await session.execute(text("TRUNCATE TABLE analysis;"))
            await session.execute(text("TRUNCATE TABLE articles;"))
            await session.execute(text("SET FOREIGN_KEY_CHECKS=1;"))
            await session.commit()
            logger.info("Database purged successfully.")
            return {"message": "Seluruh data berita dan analisis berhasil dihapus."}
    except Exception as e:
        logger.error(f"Gagal menghapus seluruh data: {e}")
        return {"error": str(e)}

@app.get("/api/v1/admin/status", tags=["Admin"])
async def get_task_status():
    """Mendapatkan status dari background task saat ini."""
    return task_manager.get_status()

@app.post("/api/v1/admin/status/reset", tags=["Admin"])
async def reset_task_status():
    """Mereset status menjadi idle setelah ditampilkan di UI."""
    task_manager.reset_status()
    return {"message": "Status di-reset ke idle"}

@app.post("/api/v1/admin/cancel", tags=["Admin"])
async def cancel_task():
    """Membatalkan background task yang sedang berjalan."""
    success = task_manager.cancel_task()
    if success:
        return {"message": "Sinyal pembatalan dikirim ke proses latar belakang"}
    return {"error": "Tidak ada proses yang sedang berjalan"}