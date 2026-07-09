"""
SQLAlchemy ORM Models — semua tabel database.
articles → analysis → industry_impact → chat_history
"""

import json
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float, ForeignKey,
    Index, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Article(Base):
    """Tabel utama: metadata + konten artikel berita."""

    __tablename__ = "articles"
    __table_args__ = (
        Index("ix_articles_published_date", "published_date"),
        Index("ix_articles_source", "source"),
        Index("ix_articles_url_hash", "url_hash"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text(65535), nullable=False)
    content_clean: Mapped[Optional[str]] = mapped_column(Text(65535), nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    url_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    author: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="id")
    credibility_score: Mapped[float] = mapped_column(Float, default=0.7)
    published_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    analysis: Mapped[Optional["Analysis"]] = relationship(
        "Analysis", back_populates="article", uselist=False, lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Article id={self.id} source={self.source} title={self.title[:50]}>"


class Analysis(Base):
    """Hasil NLP per artikel: topik, sentimen, ringkasan, keywords."""

    __tablename__ = "analysis"
    __table_args__ = (
        Index("ix_analysis_topic", "topic"),
        Index("ix_analysis_sentiment", "sentiment"),
        Index("ix_analysis_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    topic: Mapped[str] = mapped_column(String(50), nullable=False, default="unknown")
    topic_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    topic_method: Mapped[str] = mapped_column(String(20), default="zero_shot")
    sentiment: Mapped[str] = mapped_column(String(20), nullable=False, default="neutral")
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    summary: Mapped[Optional[str]] = mapped_column(Text(5000), nullable=True)
    keywords_json: Mapped[Optional[str]] = mapped_column(Text(2000), nullable=True)
    embedding_stored: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    article: Mapped["Article"] = relationship("Article", back_populates="analysis")
    industry_impacts: Mapped[List["IndustryImpact"]] = relationship(
        "IndustryImpact", back_populates="analysis", lazy="select"
    )

    @property
    def keywords(self) -> List[str]:
        if self.keywords_json:
            return json.loads(self.keywords_json)
        return []

    @keywords.setter
    def keywords(self, value: List[str]):
        self.keywords_json = json.dumps(value, ensure_ascii=False)

    def __repr__(self) -> str:
        return f"<Analysis id={self.id} topic={self.topic} sentiment={self.sentiment}>"


class IndustryImpact(Base):
    """Dampak ekonomi per industri: risiko, peluang, rekomendasi."""

    __tablename__ = "industry_impact"
    __table_args__ = (
        Index("ix_industry_impact_industry", "industry"),
        Index("ix_industry_impact_impact_level", "impact_level"),
        Index("ix_industry_impact_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analysis.id", ondelete="CASCADE"), nullable=False
    )
    industry: Mapped[str] = mapped_column(String(100), nullable=False)
    impact_level: Mapped[str] = mapped_column(String(20), default="medium")
    impact_description: Mapped[Optional[str]] = mapped_column(Text(2000), nullable=True)
    risk: Mapped[Optional[str]] = mapped_column(Text(2000), nullable=True)
    opportunity: Mapped[Optional[str]] = mapped_column(Text(2000), nullable=True)
    recommendation: Mapped[Optional[str]] = mapped_column(Text(3000), nullable=True)
    impact_score: Mapped[float] = mapped_column(Float, default=0.5)
    is_llm_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    analysis: Mapped["Analysis"] = relationship("Analysis", back_populates="industry_impacts")

    def __repr__(self) -> str:
        return f"<IndustryImpact id={self.id} industry={self.industry} level={self.impact_level}>"


class ChatHistory(Base):
    """Log percakapan RAG chatbot."""

    __tablename__ = "chat_history"
    __table_args__ = (
        Index("ix_chat_history_session_id", "session_id"),
        Index("ix_chat_history_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    question: Mapped[str] = mapped_column(Text(5000), nullable=False)
    answer: Mapped[str] = mapped_column(Text(10000), nullable=False)
    source_article_ids_json: Mapped[Optional[str]] = mapped_column(Text(500), nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    response_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    @property
    def source_article_ids(self) -> List[int]:
        if self.source_article_ids_json:
            return json.loads(self.source_article_ids_json)
        return []

    @source_article_ids.setter
    def source_article_ids(self, value: List[int]):
        self.source_article_ids_json = json.dumps(value)

    def __repr__(self) -> str:
        return f"<ChatHistory id={self.id} session={self.session_id}>"