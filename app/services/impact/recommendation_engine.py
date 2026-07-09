"""
recommendation_engine.py — Menghasilkan atau memperkaya deskripsi rekomendasi 
(recommendation) untuk suatu industri berdasarkan dampak berita ekonomi.
"""

from typing import Optional, List
from app.core.logger import get_logger

logger = get_logger(__name__)

class RecommendationEngine:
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
        Memperkaya teks rekomendasi dari rule dasar.
        """
        if not base_text:
            return self.generate_generic(topic, sentiment, industry)
        
        enriched = base_text.replace("{industry}", industry).replace("{topic}", topic)
        return enriched

    def generate_generic(self, topic: str, sentiment: str, industry: str) -> str:
        """
        Fallback generator jika tidak ada rule eksplisit untuk rekomendasi.
        """
        if sentiment == "negative":
            return f"Perusahaan di sektor {industry} disarankan untuk memperkuat cadangan kas dan meninjau ulang strategi efisiensi biaya merespons tren {topic.replace('_', ' ')}."
        elif sentiment == "positive":
            return f"Pelaku industri {industry} dapat mengkaji peluang ekspansi atau investasi baru untuk memaksimalkan tren positif {topic.replace('_', ' ')}."
        else:
            return f"Pantau terus perkembangan {topic.replace('_', ' ')} dan siapkan skenario mitigasi untuk sektor {industry}."
