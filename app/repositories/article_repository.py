"""
ArticleRepository — semua operasi database untuk tabel articles.
Menggunakan SQLAlchemy async dengan pattern Repository.
"""

import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import get_logger
from app.database.models import Analysis, Article

logger = get_logger(__name__)


class ArticleRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ── Utility ───────────────────────────────────────────────────────────────
    @staticmethod
    def _hash_url(url: str) -> str:
        return hashlib.sha256(url.encode()).hexdigest()

    # ── Create ────────────────────────────────────────────────────────────────
    async def create(self, data: Dict) -> Article:
        """Buat artikel baru. URL hash di-generate otomatis."""
        from sqlalchemy.exc import IntegrityError
        
        url_hash = self._hash_url(data["url"])
        
        # Cek apakah artikel sudah ada untuk mencegah duplikasi
        existing = await self.get_by_url(data["url"])
        if existing:
            logger.debug(f"Article already exists (skipped duplicate): url={data['url']}")
            return existing

        article = Article(
            title=data["title"],
            content=data["content"],
            content_clean=data.get("content_clean"),
            source=data["source"],
            url=data["url"],
            url_hash=url_hash,
            author=data.get("author"),
            language=data.get("language", "id"),
            credibility_score=data.get("credibility_score", 0.7),
            published_date=data.get("published_date"),
            is_processed=False,
        )
        self.session.add(article)
        try:
            await self.session.flush()
            await self.session.refresh(article)
            logger.debug(f"Article created: id={article.id} source={article.source}")
            return article
        except IntegrityError:
            await self.session.rollback()
            existing = await self.get_by_url(data["url"])
            if existing:
                logger.debug(f"Article already exists (caught IntegrityError): url={data['url']}")
                return existing
            raise

    # ── Read ──────────────────────────────────────────────────────────────────
    async def get_by_id(self, article_id: int) -> Optional[Article]:
        result = await self.session.execute(
            select(Article).where(Article.id == article_id)
        )
        return result.scalar_one_or_none()

    async def get_by_url(self, url: str) -> Optional[Article]:
        url_hash = self._hash_url(url)
        result = await self.session.execute(
            select(Article).where(Article.url_hash == url_hash)
        )
        return result.scalar_one_or_none()

    async def exists_by_url(self, url: str) -> bool:
        url_hash = self._hash_url(url)
        result = await self.session.execute(
            select(func.count(Article.id)).where(Article.url_hash == url_hash)
        )
        return result.scalar_one() > 0

    async def get_recent(
        self,
        days: int = 2,
        source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Article]:
        """Ambil artikel N hari terakhir, opsional filter per source."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        conditions = [
            or_(
                Article.published_date >= cutoff,
                Article.created_at >= cutoff,
            )
        ]
        if source:
            conditions.append(Article.source == source)

        result = await self.session.execute(
            select(Article)
            .where(and_(*conditions))
            .order_by(Article.published_date.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_unprocessed(self, limit: int = 50) -> List[Article]:
        """Ambil artikel yang belum dianalisis."""
        result = await self.session.execute(
            select(Article)
            .where(Article.is_processed == False)  # noqa: E712
            .order_by(Article.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_without_analysis(self, limit: int = 20) -> List[Article]:
        """Artikel yang belum punya baris di tabel analysis."""
        result = await self.session.execute(
            select(Article)
            .outerjoin(Analysis, Article.id == Analysis.article_id)
            .where(Analysis.id.is_(None))
            .order_by(Article.id.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def search(
        self,
        query: str,
        days: Optional[int] = None,
        source: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Article]:
        """Full-text search di title dan content."""
        conditions = [
            or_(
                Article.title.ilike(f"%{query}%"),
                Article.content.ilike(f"%{query}%"),
            )
        ]
        if days:
            cutoff = datetime.utcnow() - timedelta(days=days)
            conditions.append(Article.published_date >= cutoff)
        if source:
            conditions.append(Article.source == source)

        result = await self.session.execute(
            select(Article)
            .where(and_(*conditions))
            .order_by(Article.published_date.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_source(self, days: int = 7) -> Dict[str, int]:
        """Hitung jumlah artikel per source N hari terakhir."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Article.source, func.count(Article.id).label("count"))
            .where(Article.created_at >= cutoff)
            .group_by(Article.source)
            .order_by(func.count(Article.id).desc())
        )
        return {row.source: row.count for row in result.all()}

    async def count_total(self, days: Optional[int] = None) -> int:
        condition = []
        if days:
            cutoff = datetime.utcnow() - timedelta(days=days)
            condition.append(Article.created_at >= cutoff)
        result = await self.session.execute(
            select(func.count(Article.id)).where(and_(*condition))
        )
        return result.scalar_one()

    # ── Update ────────────────────────────────────────────────────────────────
    async def mark_processed(self, article_id: int, content_clean: Optional[str] = None):
        article = await self.get_by_id(article_id)
        if article:
            article.is_processed = True
            if content_clean:
                article.content_clean = content_clean
            await self.session.flush()

    # ── Delete ────────────────────────────────────────────────────────────────
    async def delete_old(self, days: int = 90) -> int:
        """Hapus artikel lebih tua dari N hari. Return jumlah yang dihapus."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Article).where(Article.created_at < cutoff)
        )
        articles = result.scalars().all()
        count = len(articles)
        for article in articles:
            await self.session.delete(article)
        await self.session.flush()
        logger.info(f"Deleted {count} articles older than {days} days")
        return count