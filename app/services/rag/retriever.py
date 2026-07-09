"""
retriever.py — Modul Retrieval-Augmented Generation (RAG) ke Database.

Bertugas mengambil data terbaru dan relevan dari database (Article, Analysis, IndustryImpact)
berdasarkan pertanyaan user, untuk menekan halusinasi LLM.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any

from sqlalchemy import select, and_, or_, desc, func
from app.database.connection import get_db_session
from app.database.models import Article, Analysis, IndustryImpact
from app.core.logger import get_logger
from app.services.rag.embeddings import get_embedding_service
from app.services.rag.vector_store import get_faiss_store

logger = get_logger(__name__)

class DatabaseRetriever:
    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.faiss_store = get_faiss_store()

    async def retrieve_context(self, question: str, max_results: int = 5, days_limit: int = 30) -> List[Dict[str, Any]]:
        """
        Cari konteks dari database berdasarkan pertanyaan user menggunakan FAISS Semantic Search.
        """
        logger.info(f"RAG Semantic Search for: '{question}'")

        # 1. Ubah pertanyaan menjadi vektor
        query_vector = self.embedding_service.embed_query(question)
        
        # 2. Cari vektor di FAISS untuk mendapatkan article_id
        # Kita ambil lebih banyak dari max_results karena nanti akan difilter berdasarkan tanggal
        search_limit = max_results * 3
        matched_ids, distances = self.faiss_store.search(query_vector, top_k=search_limit)
        
        if not matched_ids:
            logger.info("FAISS search tidak menemukan kecocokan.")
            return []
            
        logger.info(f"FAISS menemukan {len(matched_ids)} artikel (IDs: {matched_ids[:5]}...)")

        # 3. Ambil data lengkap dari MySQL berdasarkan ID yang ditemukan
        cutoff_date = datetime.utcnow() - timedelta(days=days_limit)
        
        async with get_db_session() as session:
            query = (
                select(IndustryImpact, Analysis, Article)
                .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
                .join(Article, Analysis.article_id == Article.id)
                .where(
                    and_(
                        Article.id.in_(matched_ids),
                        Article.published_date >= cutoff_date
                    )
                )
            )

            result = await session.execute(query)
            rows = result.all()
            
            # 4. Urutkan berdasarkan kemiripan FAISS (karena MySQL mengembalikan unordered result untuk IN clause)
            # Kita buat dictionary untuk mempermudah pengurutan
            # Perhatikan bahwa satu Article bisa punya beberapa IndustryImpact
            rows_by_article_id = {}
            for impact, analysis, article in rows:
                if article.id not in rows_by_article_id:
                    rows_by_article_id[article.id] = []
                rows_by_article_id[article.id].append((impact, analysis, article))
                
            sorted_rows = []
            for m_id in matched_ids:
                if m_id in rows_by_article_id:
                    sorted_rows.extend(rows_by_article_id[m_id])
                    
            # Batasi kembali sesuai max_results
            sorted_rows = sorted_rows[:max_results]
            
            context_data = []
            for impact, analysis, article in sorted_rows:
                date_str = article.published_date.strftime("%d %B %Y") if article.published_date else "Tanggal Tidak Diketahui"
                context_data.append({
                    "title": article.title,
                    "source": article.source,
                    "date": date_str,
                    "url": article.url,
                    "topic": analysis.topic,
                    "sentiment": analysis.sentiment,
                    "industry": impact.industry,
                    "risk": impact.risk or "-",
                    "opportunity": impact.opportunity or "-",
                    "recommendation": impact.recommendation or "-",
                    "summary": analysis.summary or "-"
                })
                
            return context_data
