"""
risk_engine.py — Menghasilkan atau memperkaya deskripsi risiko (risk)
untuk suatu industri berdasarkan dampak berita ekonomi.
"""

from typing import Optional, List
from app.core.logger import get_logger

logger = get_logger(__name__)

class RiskEngine:
    def __init__(self):
        pass

    def enrich(
        self,
        base_text: str,
        topic: str,
        sentiment: str,
        industry: str,
        content: Optional[str] = None,
        keywords: Optional[List[str]] = None,
    ) -> str:
        """
        Memperkaya teks risiko (risk) dari rule dasar.
        """
        if not base_text:
            return self.generate_generic(topic, sentiment, industry)
        
        enriched = base_text.replace("{industry}", industry).replace("{topic}", topic)
        return enriched

    def generate_generic(self, topic: str, sentiment: str, industry: str) -> str:
        """
        Fallback generator untuk spesifik risiko jika tidak ada rule.
        """
        if sentiment == "negative":
            return f"Risiko perlambatan pertumbuhan dan kontraksi margin pada sektor {industry} akibat sentimen negatif {topic.replace('_', ' ')}."
        elif sentiment == "positive":
            return f"Risiko volatilitas pasar jangka pendek pada {industry} meski tren {topic.replace('_', ' ')} positif."
        else:
            return f"Ketidakpastian arah pasar terkait {topic.replace('_', ' ')} dapat memengaruhi perencanaan strategis sektor {industry}."

    def generate_generic_description(self, topic: str, sentiment: str, industry: str) -> str:
        """
        Fallback generator untuk impact_description secara umum.
        """
        return f"Dampak dari {topic.replace('_', ' ')} ({sentiment}) terhadap sektor {industry}."
