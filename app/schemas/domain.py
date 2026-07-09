from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class ArticleResponse(BaseModel):
    id: int
    title: str
    source: str
    url: str
    published_date: Optional[datetime] = None
    is_processed: bool
    sentiment: Optional[str] = None
    
    class Config:
        from_attributes = True

class AnalysisResponse(BaseModel):
    id: int
    article_id: int
    topic: str
    topic_confidence: Optional[float] = None
    sentiment: str
    sentiment_score: Optional[float] = None
    summary: Optional[str] = None
    keywords: Optional[List[str]] = None

    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    question: str

class ChatResponse(BaseModel):
    answer: str
