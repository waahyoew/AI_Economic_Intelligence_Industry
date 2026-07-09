"""
opportunity_engine.py — Menghasilkan atau memperkaya deskripsi peluang (opportunity)
untuk suatu industri berdasarkan dampak berita ekonomi.
"""

from typing import Optional, List
from app.core.logger import get_logger

logger = get_logger(__name__)

class OpportunityEngine:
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
        Memperkaya teks peluang (opportunity) dari rule dasar.
        Di masa depan, ini bisa memanggil LLM jika diperlukan.
        Saat ini melakukan substitusi template sederhana.
        """
        if not base_text:
            return self.generate_generic(topic, sentiment, industry)
        
        # Simple templating substitution if needed
        enriched = base_text.replace("{industry}", industry).replace("{topic}", topic)
        return enriched

    def generate_generic(self, topic: str, sentiment: str, industry: str) -> str:
        """
        Fallback generator jika tidak ada rule eksplisit untuk opportunity.
        """
        if sentiment == "positive":
            return f"Peluang ekspansi dan peningkatan profitabilitas bagi sektor {industry} berkat sentimen positif dari {topic.replace('_', ' ')}."
        elif sentiment == "negative":
            return f"Peluang konsolidasi dan efisiensi operasional bagi sektor {industry} di tengah tantangan {topic.replace('_', ' ')}."
        else:
            return f"Peluang penyesuaian strategi bisnis bagi sektor {industry} merespons dinamika {topic.replace('_', ' ')}."
