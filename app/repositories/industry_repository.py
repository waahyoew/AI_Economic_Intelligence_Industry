"""
IndustryRepository — operasi database untuk tabel industry_impact.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.logger import get_logger
from app.database.models import Analysis, Article, IndustryImpact

logger = get_logger(__name__)


class IndustryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_impact(self, data: Dict) -> IndustryImpact:
        impact = IndustryImpact(
            analysis_id=data["analysis_id"],
            industry=data["industry"],
            impact_level=data.get("impact_level", "medium"),
            impact_description=data.get("impact_description"),
            risk=data.get("risk"),
            opportunity=data.get("opportunity"),
            recommendation=data.get("recommendation"),
            impact_score=data.get("impact_score", 0.5),
            is_llm_generated=data.get("is_llm_generated", False),
        )
        self.session.add(impact)
        await self.session.flush()
        await self.session.refresh(impact)
        return impact

    async def get_by_industry(
        self,
        industry: str,
        days: int = 7,
        limit: int = 20,
        offset: int = 0,
    ) -> List[IndustryImpact]:
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(IndustryImpact)
            .options(
                joinedload(IndustryImpact.analysis).joinedload(Analysis.article)
            )
            .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
            .where(
                and_(
                    IndustryImpact.industry == industry,
                    IndustryImpact.created_at >= cutoff,
                )
            )
            .order_by(IndustryImpact.impact_score.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.unique().scalars().all())

    async def get_top_impacted_industries(
        self, days: int = 7, limit: int = 10
    ) -> List[Dict]:
        """Industri dengan rata-rata impact score tertinggi."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(
                IndustryImpact.industry,
                func.count(IndustryImpact.id).label("news_count"),
                func.avg(IndustryImpact.impact_score).label("avg_score"),
                func.sum(
                    func.case(
                        (Analysis.sentiment == "negative", 1), else_=0
                    )
                ).label("negative_count"),
                func.sum(
                    func.case(
                        (Analysis.sentiment == "positive", 1), else_=0
                    )
                ).label("positive_count"),
            )
            .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
            .where(IndustryImpact.created_at >= cutoff)
            .group_by(IndustryImpact.industry)
            .order_by(func.avg(IndustryImpact.impact_score).desc())
            .limit(limit)
        )
        return [
            {
                "industry": row.industry,
                "news_count": row.news_count,
                "avg_impact_score": float(row.avg_score or 0),
                "negative_count": row.negative_count or 0,
                "positive_count": row.positive_count or 0,
            }
            for row in result.all()
        ]

    async def get_by_analysis_id(self, analysis_id: int) -> List[IndustryImpact]:
        result = await self.session.execute(
            select(IndustryImpact)
            .where(IndustryImpact.analysis_id == analysis_id)
            .order_by(IndustryImpact.impact_score.desc())
        )
        return list(result.scalars().all())

    async def get_industry_summary(
        self, industry: str, days: int = 30
    ) -> Dict:
        """Ringkasan dampak untuk satu industri dalam periode tertentu."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(
                func.count(IndustryImpact.id).label("total"),
                func.avg(IndustryImpact.impact_score).label("avg_score"),
                func.max(IndustryImpact.impact_score).label("max_score"),
            )
            .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
            .join(Article, Analysis.article_id == Article.id)
            .where(
                and_(
                    IndustryImpact.industry == industry,
                    Article.published_date >= cutoff,
                )
            )
        )
        row = result.one()
        return {
            "industry": industry,
            "total_impacts": row.total or 0,
            "avg_impact_score": float(row.avg_score or 0),
            "max_impact_score": float(row.max_score or 0),
            "period_days": days,
        }

    async def get_recommendations_by_industry(
        self, industry: str, days: int = 7, limit: int = 5
    ) -> List[Dict]:
        """Ambil rekomendasi terbaru untuk satu industri."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(IndustryImpact, Article.title, Article.published_date, Article.url)
            .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
            .join(Article, Analysis.article_id == Article.id)
            .where(
                and_(
                    IndustryImpact.industry == industry,
                    IndustryImpact.created_at >= cutoff,
                    IndustryImpact.recommendation.isnot(None),
                )
            )
            .order_by(IndustryImpact.impact_score.desc())
            .limit(limit)
        )
        rows = result.all()
        return [
            {
                "impact_id": row.IndustryImpact.id,
                "industry": row.IndustryImpact.industry,
                "impact_level": row.IndustryImpact.impact_level,
                "impact_score": row.IndustryImpact.impact_score,
                "risk": row.IndustryImpact.risk,
                "opportunity": row.IndustryImpact.opportunity,
                "recommendation": row.IndustryImpact.recommendation,
                "article_title": row.title,
                "article_date": row.published_date,
                "article_url": row.url,
            }
            for row in rows
        ]