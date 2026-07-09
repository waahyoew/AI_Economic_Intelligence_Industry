"""
backfill_faiss.py — Skrip untuk membuat index FAISS dari artikel yang sudah ada di database (MySQL).
Hanya perlu dijalankan sekali untuk mengindeks data lama.
"""

import asyncio
import os
import sys

# Pastikan path import benar jika dijalankan dari root project
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from app.database.connection import get_db_session
from app.database.models import Article, Analysis
from app.services.rag.embeddings import EmbeddingService
from app.services.rag.vector_store import FaissStore
from app.core.logger import get_logger

logger = get_logger("backfill_faiss")

async def run_backfill():
    logger.info("=== Memulai proses Backfill FAISS Index ===")
    
    # Inisialisasi service
    embedding_service = EmbeddingService()
    vector_store = FaissStore(dimension=embedding_service.dimension)
    
    # Ambil semua artikel yang sudah dianalisis dari DB
    async with get_db_session() as session:
        query = (
            select(Article, Analysis)
            .join(Analysis, Article.id == Analysis.article_id)
            .where(Article.is_processed == True)
        )
        
        result = await session.execute(query)
        rows = result.all()
        
        if not rows:
            logger.info("Tidak ada artikel yang diproses di database.")
            return

        logger.info(f"Ditemukan {len(rows)} artikel untuk diindeks.")
        
        batch_size = 50
        total_batches = (len(rows) + batch_size - 1) // batch_size
        
        for i in range(total_batches):
            batch_rows = rows[i*batch_size : (i+1)*batch_size]
            
            ids = []
            texts = []
            
            for article, analysis in batch_rows:
                # Gabungkan Judul, Topik, dan Summary untuk mendapatkan konteks maksimal
                context_text = f"{article.title}. {analysis.topic}. {analysis.summary}"
                texts.append(context_text)
                ids.append(article.id)
                
            logger.info(f"Memproses batch {i+1}/{total_batches} ({len(texts)} artikel)...")
            
            # Generate embeddings
            embeddings = embedding_service.embed_documents(texts)
            
            # Simpan ke FAISS
            vector_store.add_vectors(ids, embeddings)
            
        # Simpan index ke disk setelah semua selesai
        vector_store.save_local()
        logger.info("=== Backfill FAISS selesai ===")

if __name__ == "__main__":
    # Menjalankan script async
    asyncio.run(run_backfill())
