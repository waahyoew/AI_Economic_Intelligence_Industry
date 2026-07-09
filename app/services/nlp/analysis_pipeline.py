"""
analysis_pipeline.py — orkestrasi NLP: topic → sentiment → summary → keywords.

Flow:
  Article → TopicClassifier → SentimentAnalyzer → Summarizer → dict siap simpan ke analysis
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

from app.database.models import Article
from app.services.nlp.keyword_extractor import KeywordExtractor
from app.services.nlp.sentiment_analyzer import SentimentAnalyzer
from app.services.nlp.summarizer import Summarizer
from app.services.nlp.topic_classifier import TopicClassifier
from app.utils.text_utils import combine_title_content


@dataclass
class AnalysisOutput:
    article_id: int
    topic: str
    topic_confidence: float
    topic_method: str
    topic_slug: str
    sentiment: str
    sentiment_score: float
    sentiment_method: str
    summary: str
    keywords: List[str]

    def to_repository_dict(self) -> Dict:
        return {
            "article_id": self.article_id,
            "topic": self.topic,
            "topic_confidence": self.topic_confidence,
            "topic_method": self.topic_method,
            "sentiment": self.sentiment,
            "sentiment_score": self.sentiment_score,
            "summary": self.summary,
            "keywords": self.keywords,
        }


class AnalysisPipeline:
    """Pipeline analisis satu artikel atau batch."""

    def __init__(
        self,
        enable_zero_shot: bool = False,
        enable_sentiment_model: bool = False,
    ):
        self.topic_classifier = TopicClassifier(enable_zero_shot=enable_zero_shot)
        self.sentiment_analyzer = SentimentAnalyzer(enable_model=enable_sentiment_model)
        self.summarizer = Summarizer()
        self.keyword_extractor = KeywordExtractor()

    def process_text(self, article_id: int, title: str, content: str) -> AnalysisOutput:
        """Jalankan pipeline pada title + content mentah."""
        text = combine_title_content(title, content)
        display_text = content.strip() or text

        topic_result = self.topic_classifier.classify(text)
        sentiment_result = self.sentiment_analyzer.analyze(text)
        summary = self.summarizer.summarize(display_text)
        keywords = self.keyword_extractor.extract(display_text)

        return AnalysisOutput(
            article_id=article_id,
            topic=topic_result.label,
            topic_confidence=topic_result.confidence,
            topic_method=topic_result.method,
            topic_slug=topic_result.topic,
            sentiment=sentiment_result.label,
            sentiment_score=sentiment_result.score,
            sentiment_method=sentiment_result.method,
            summary=summary,
            keywords=keywords,
        )

    def process_article(self, article: Article) -> AnalysisOutput:
        return self.process_text(article.id, article.title, article.content)
