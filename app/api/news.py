from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.database.connection import get_db
from app.repositories.article_repository import ArticleRepository
from app.repositories.analysis_repository import AnalysisRepository
from app.schemas.base import ResponseModel
from app.schemas.domain import ArticleResponse

router = APIRouter()

async def get_article_repo(session: AsyncSession = Depends(get_db)):
    return ArticleRepository(session)

async def get_analysis_repo(session: AsyncSession = Depends(get_db)):
    return AnalysisRepository(session)

@router.get("", response_model=ResponseModel[List[ArticleResponse]])
async def get_recent_news(
    limit: int = Query(20, ge=1, le=100),
    days: int = Query(7, ge=1),
    repo: ArticleRepository = Depends(get_article_repo),
    analysis_repo: AnalysisRepository = Depends(get_analysis_repo)
):
    articles = await repo.get_recent(days=days, limit=limit)
    total = await repo.count_total(days=days)
    
    # Attach sentiment if available
    results = []
    for article in articles:
        art_dict = {
            "id": article.id,
            "title": article.title,
            "source": article.source,
            "url": article.url,
            "published_date": article.published_date,
            "is_processed": article.is_processed,
            "sentiment": None
        }
        if article.is_processed:
            analysis = await analysis_repo.get_by_article_id(article.id)
            if analysis:
                art_dict["sentiment"] = analysis.sentiment
        results.append(ArticleResponse(**art_dict))
        
    return ResponseModel(data=results, total=total)

@router.get("/search", response_model=ResponseModel[List[ArticleResponse]])
async def search_news(
    query: str = Query(..., min_length=2),
    limit: int = Query(20, ge=1, le=100),
    repo: ArticleRepository = Depends(get_article_repo),
    analysis_repo: AnalysisRepository = Depends(get_analysis_repo)
):
    articles = await repo.search(query=query, limit=limit)
    
    results = []
    for article in articles:
        art_dict = {
            "id": article.id,
            "title": article.title,
            "source": article.source,
            "url": article.url,
            "published_date": article.published_date,
            "is_processed": article.is_processed,
            "sentiment": None
        }
        if article.is_processed:
            analysis = await analysis_repo.get_by_article_id(article.id)
            if analysis:
                art_dict["sentiment"] = analysis.sentiment
        results.append(ArticleResponse(**art_dict))
        
    return ResponseModel(data=results, total=len(results))

@router.get("/{article_id}", response_model=ResponseModel[ArticleResponse])
async def get_news_detail(
    article_id: int,
    repo: ArticleRepository = Depends(get_article_repo)
):
    article = await repo.get_by_id(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    
    art_dict = {
        "id": article.id,
        "title": article.title,
        "source": article.source,
        "url": article.url,
        "published_date": article.published_date,
        "is_processed": article.is_processed,
    }
    return ResponseModel(data=ArticleResponse(**art_dict))
