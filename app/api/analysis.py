from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict

from app.database.connection import get_db
from app.repositories.analysis_repository import AnalysisRepository
from app.schemas.base import ResponseModel
from app.schemas.domain import AnalysisResponse

router = APIRouter()

async def get_analysis_repo(session: AsyncSession = Depends(get_db)):
    return AnalysisRepository(session)

@router.get("", response_model=ResponseModel[List[AnalysisResponse]])
async def get_recent_analyses(
    limit: int = Query(10, ge=1, le=50),
    repo: AnalysisRepository = Depends(get_analysis_repo)
):
    # Depending on repository method available, let's implement a safe generic fetch
    # Since AnalysisRepository might not have get_recent, we'll assume it has a generic get or we do a direct query
    # To be robust, let's execute a direct query via the session since we only have view of article repo earlier
    from sqlalchemy import select
    from app.database.models import Analysis
    
    result = await repo.session.execute(
        select(Analysis).order_by(Analysis.created_at.desc()).limit(limit)
    )
    analyses = result.scalars().all()
    
    response_list = []
    for a in analyses:
        response_list.append(AnalysisResponse(
            id=a.id,
            article_id=a.article_id,
            topic=a.topic,
            topic_confidence=a.topic_confidence,
            sentiment=a.sentiment,
            sentiment_score=a.sentiment_score,
            summary=a.summary,
            keywords=a.keywords,  # reads @property → List[str]
        ))
    
    return ResponseModel(data=response_list, total=len(analyses))

@router.get("/stats/sentiment", response_model=ResponseModel[List[Dict]])
async def get_sentiment_stats(
    repo: AnalysisRepository = Depends(get_analysis_repo)
):
    from sqlalchemy import select, func
    from app.database.models import Analysis
    
    result = await repo.session.execute(
        select(Analysis.sentiment, func.count(Analysis.id).label("count"))
        .group_by(Analysis.sentiment)
    )
    stats = [{"label": row.sentiment, "count": row.count} for row in result.all()]
    return ResponseModel(data=stats)

@router.get("/stats/topics", response_model=ResponseModel[List[Dict]])
async def get_topic_stats(
    repo: AnalysisRepository = Depends(get_analysis_repo)
):
    from sqlalchemy import select, func
    from app.database.models import Analysis
    
    result = await repo.session.execute(
        select(Analysis.topic, func.count(Analysis.id).label("count"))
        .group_by(Analysis.topic)
    )
    stats = [{"label": row.topic, "count": row.count} for row in result.all()]
    return ResponseModel(data=stats)
