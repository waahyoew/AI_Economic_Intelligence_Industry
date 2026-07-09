"""
AnalysisRepository — operasi database untuk tabel analysis.
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.logger import get_logger
from app.database.models import Analysis, Article

logger = get_logger(__name__)


class AnalysisRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: Dict) -> Analysis:
        analysis = Analysis(
            article_id=data["article_id"],
            topic=data.get("topic", "unknown"),
            topic_confidence=data.get("topic_confidence", 0.0),
            topic_method=data.get("topic_method", "keyword"),
            sentiment=data.get("sentiment", "neutral"),
            sentiment_score=data.get("sentiment_score", 0.0),
            summary=data.get("summary"),
            keywords_json=json.dumps(data.get("keywords", []), ensure_ascii=False),
            embedding_stored=data.get("embedding_stored", False),
        )
        self.session.add(analysis)
        await self.session.flush()
        await self.session.refresh(analysis)
        return analysis

    async def upsert_for_article(self, data: Dict) -> Analysis:
        """Buat atau perbarui analysis untuk satu article_id."""
        existing = await self.get_by_article_id(data["article_id"])
        if existing:
            existing.topic = data.get("topic", existing.topic)
            existing.topic_confidence = data.get("topic_confidence", existing.topic_confidence)
            existing.topic_method = data.get("topic_method", existing.topic_method)
            existing.sentiment = data.get("sentiment", existing.sentiment)
            existing.sentiment_score = data.get("sentiment_score", existing.sentiment_score)
            if data.get("summary") is not None:
                existing.summary = data["summary"]
            if data.get("keywords") is not None:
                existing.keywords_json = json.dumps(
                    data["keywords"], ensure_ascii=False
                )
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        return await self.create(data)

    async def get_by_id(self, analysis_id: int) -> Optional[Analysis]:
        result = await self.session.execute(
            select(Analysis)
            .options(joinedload(Analysis.article))
            .where(Analysis.id == analysis_id)
        )
        return result.unique().scalar_one_or_none()

    async def get_by_article_id(self, article_id: int) -> Optional[Analysis]:
        result = await self.session.execute(
            select(Analysis).where(Analysis.article_id == article_id)
        )
        return result.scalar_one_or_none()

    async def get_by_topic(
        self,
        topic: str,
        days: int = 7,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Analysis]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Analysis)
            .options(joinedload(Analysis.article))
            .join(Article, Analysis.article_id == Article.id)
            .where(
                and_(
                    Analysis.topic == topic,
                    Analysis.created_at >= cutoff,
                )
            )
            .order_by(Analysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.unique().scalars().all())

    async def get_by_sentiment(
        self,
        sentiment: str,
        days: int = 7,
        limit: int = 50,
    ) -> List[Analysis]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Analysis)
            .options(joinedload(Analysis.article))
            .where(
                and_(
                    Analysis.sentiment == sentiment,
                    Analysis.created_at >= cutoff,
                )
            )
            .order_by(Analysis.created_at.desc())
            .limit(limit)
        )
        return list(result.unique().scalars().all())

    async def get_topic_distribution(self, days: int = 7) -> Dict[str, int]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Analysis.topic, func.count(Analysis.id).label("count"))
            .where(Analysis.created_at >= cutoff)
            .group_by(Analysis.topic)
            .order_by(func.count(Analysis.id).desc())
        )
        return {row.topic: row.count for row in result.all()}

    async def get_sentiment_distribution(self, days: int = 7) -> Dict[str, int]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Analysis.sentiment, func.count(Analysis.id).label("count"))
            .where(Analysis.created_at >= cutoff)
            .group_by(Analysis.sentiment)
        )
        return {row.sentiment: row.count for row in result.all()}

    async def get_recent_with_articles(
        self,
        days: int = 2,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Analysis]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(Analysis)
            .options(joinedload(Analysis.article), joinedload(Analysis.industry_impacts))
            .where(Analysis.created_at >= cutoff)
            .order_by(Analysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.unique().scalars().all())

    async def mark_embedding_stored(self, analysis_id: int):
        analysis = await self.get_by_id(analysis_id)
        if analysis:
            analysis.embedding_stored = True
            await self.session.flush()

    async def count_total(self, days: Optional[int] = None) -> int:
        conditions = []
        if days:
            cutoff = datetime.utcnow() - timedelta(days=days)
            conditions.append(Analysis.created_at >= cutoff)
        result = await self.session.execute(
            select(func.count(Analysis.id)).where(and_(*conditions))
        )
        return result.scalar_one()