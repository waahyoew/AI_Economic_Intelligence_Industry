"""
Integration test — Full Analysis Pipeline → tabel analysis.

Flow:
  Article → Topic → Sentiment → Summary → Keywords → analysis (upsert)

Jalankan:
  python -m tests.test_analysis
"""

import asyncio
import logging

from app.database.connection import engine, get_db_session
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.article_repository import ArticleRepository
from app.services.nlp.analysis_pipeline import AnalysisPipeline

ARTICLE_LIMIT = 20


async def main():
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    print("=" * 80)
    print("ANALYSIS PIPELINE — Topic → Sentiment → Summary → DB")
    print("=" * 80)

    pipeline = AnalysisPipeline(
        enable_zero_shot=False,
        enable_sentiment_model=False,
    )

    async with get_db_session() as session:
        article_repo = ArticleRepository(session)
        analysis_repo = AnalysisRepository(session)

        articles = await article_repo.get_without_analysis(limit=ARTICLE_LIMIT)
        if not articles:
            print("Semua artikel sudah punya analysis, atau DB kosong.")
            print("Ambil artikel terbaru untuk re-run (upsert)...")
            from sqlalchemy import select
            from app.database.models import Article

            result = await session.execute(
                select(Article).order_by(Article.id.desc()).limit(ARTICLE_LIMIT)
            )
            articles = list(result.scalars().all())

        if not articles:
            print("Tidak ada artikel. Jalankan test_ingestion dulu.")
            return

        print(f"Memproses {len(articles)} artikel...\n")
        print(
            f"{'ID':>6} | {'TOPIC':<18} | {'SENT':<8} | {'CONF_T':>6} | {'CONF_S':>6} | TITLE"
        )
        print("-" * 100)

        saved = 0
        for article in articles:
            output = pipeline.process_article(article)
            await analysis_repo.upsert_for_article(output.to_repository_dict())

            article.is_processed = True
            if not article.content_clean:
                article.content_clean = (article.content or "")[:5000]

            title = (article.title or "")[:35]
            print(
                f"{article.id:>6} | {output.topic_slug:<18} | {output.sentiment:<8} | "
                f"{output.topic_confidence:>6.2f} | {output.sentiment_score:>6.2f} | {title}"
            )
            saved += 1

    print("\n" + "=" * 80)
    print(f"Disimpan ke tabel analysis: {saved} baris")
    print("=" * 80)


async def _run():
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
