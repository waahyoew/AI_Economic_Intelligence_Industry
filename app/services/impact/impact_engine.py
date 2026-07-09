"""
impact_engine.py — orchestrator analisis dampak industri.

Alur kerja:
1. Terima input: topic + sentiment + content + keywords
2. Load impact rules dari JSON (di-cache setelah pertama kali)
3. Lookup rules untuk kombinasi (topic, sentiment)
4. Tentukan industri yang terdampak berdasarkan rules + keyword matching
5. Generate impact record per industri via risk/opportunity/recommendation engine
6. Return list ImpactRecord yang siap disimpan ke database

Desain sadar:
- ImpactEngine adalah orchestrator, bukan pengambil keputusan konten.
  Konten (teks risk/opportunity/recommendation) dihasilkan oleh sub-engines.
- Rule-based first: cepat, deterministic, tidak butuh LLM.
- LLM enrichment opsional, dilakukan secara async di layer terpisah.
"""

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional

from app.core.constants import INDUSTRY_DISPLAY_NAMES, ImpactLevel
from app.core.logger import get_logger
from app.services.impact.opportunity_engine import OpportunityEngine
from app.services.impact.recommendation_engine import RecommendationEngine
from app.services.impact.risk_engine import RiskEngine

logger = get_logger(__name__)

# Path ke knowledge base
_KB_DIR = os.path.join(os.path.dirname(__file__), "../../knowledge_base")
_IMPACT_RULES_PATH = os.path.join(_KB_DIR, "impact_rules.json")
_INDUSTRY_MAPPING_PATH = os.path.join(_KB_DIR, "industry_mapping.json")

# Threshold exposure: industri dengan exposure >= ini akan dianalisis
EXPOSURE_THRESHOLD = 0.5

# Jika rules tidak ada untuk kombinasi (topic, sentiment), fallback ke "neutral"
SENTIMENT_FALLBACK_ORDER = ["neutral", "negative", "positive"]


@dataclass
class ImpactRecord:
    """Satu record dampak untuk satu industri."""
    industry: str
    industry_name: str
    impact_level: str
    impact_description: str
    risk: str
    opportunity: str
    recommendation: str
    impact_score: float
    is_llm_generated: bool = False
    source: str = "rules"  # "rules" | "llm"

    def to_dict(self) -> Dict:
        return {
            "industry": self.industry,
            "impact_level": self.impact_level,
            "impact_description": self.impact_description,
            "risk": self.risk,
            "opportunity": self.opportunity,
            "recommendation": self.recommendation,
            "impact_score": self.impact_score,
            "is_llm_generated": self.is_llm_generated,
        }


class ImpactEngine:
    """
    Orchestrator analisis dampak berita ekonomi terhadap industri.

    Penggunaan:
        engine = ImpactEngine()
        impacts = engine.analyze(
            topic="kebijakan_moneter",
            sentiment="negative",
            content="BI menaikkan suku bunga 25 bps...",
            keywords=["bi rate", "suku bunga", "kpr"],
        )
        # → List[ImpactRecord]
    """

    def __init__(self):
        self._risk_engine = RiskEngine()
        self._opportunity_engine = OpportunityEngine()
        self._recommendation_engine = RecommendationEngine()
        # Rules dan industry mapping di-cache via @lru_cache pada _load_* methods
        self._rules = self._load_rules()
        self._industry_mapping = self._load_industry_mapping()

    def analyze(
        self,
        topic: str,
        sentiment: str,
        content: str = "",
        keywords: Optional[List[str]] = None,
        max_industries: int = 8,
    ) -> List[ImpactRecord]:
        """
        Analisis dampak satu artikel terhadap industri yang relevan.

        Args:
            topic: EconomicTopic value (e.g., "kebijakan_moneter")
            sentiment: "positive" | "negative" | "neutral"
            content: Teks artikel (untuk context-aware enrichment)
            keywords: Keywords yang diekstrak dari artikel
            max_industries: Batas jumlah industri yang dianalisis

        Returns:
            List ImpactRecord, diurutkan berdasarkan impact_score DESC
        """
        if not topic or topic == "unknown":
            return []

        keywords = keywords or []
        topic_rules = self._get_topic_rules(topic, sentiment)

        if not topic_rules:
            logger.debug(f"Tidak ada rules untuk topic='{topic}' sentiment='{sentiment}'")
            return []

        # Tentukan industri yang relevan untuk dianalisis
        candidate_industries = self._get_candidate_industries(
            topic=topic,
            topic_rules=topic_rules,
            keywords=keywords,
            max_industries=max_industries,
        )

        if not candidate_industries:
            return []

        # Generate impact record per industri
        impacts: List[ImpactRecord] = []
        for industry_key in candidate_industries:
            record = self._build_impact_record(
                industry_key=industry_key,
                topic=topic,
                sentiment=sentiment,
                topic_rules=topic_rules,
                content=content,
                keywords=keywords,
            )
            if record:
                impacts.append(record)

        # Urutkan berdasarkan impact_score tertinggi
        impacts.sort(key=lambda x: x.impact_score, reverse=True)
        return impacts

    # ── Private helpers ───────────────────────────────────────────────────────

    def _get_topic_rules(self, topic: str, sentiment: str) -> Optional[Dict]:
        """
        Ambil rules untuk kombinasi (topic, sentiment).
        Fallback ke sentimen lain jika tidak ada rules tepat.
        """
        topic_data = self._rules.get(topic, {})
        if not topic_data:
            return None

        # Coba sentimen yang diminta
        if sentiment in topic_data:
            rules = topic_data[sentiment]
            # Hapus field meta seperti "_comment"
            return {k: v for k, v in rules.items() if not k.startswith("_")}

        # Fallback ke sentimen lain
        for fallback in SENTIMENT_FALLBACK_ORDER:
            if fallback in topic_data and fallback != sentiment:
                logger.debug(f"Fallback rules: {topic}/{sentiment} → {topic}/{fallback}")
                rules = topic_data[fallback]
                return {k: v for k, v in rules.items() if not k.startswith("_")}

        return None

    def _get_candidate_industries(
        self,
        topic: str,
        topic_rules: Dict,
        keywords: List[str],
        max_industries: int,
    ) -> List[str]:
        """
        Tentukan industri yang relevan untuk dianalisis.

        Strategi (urutan prioritas):
        1. Industri yang ada di topic_rules (rules eksplisit)
        2. Industri dengan exposure >= threshold terhadap topik ini
        3. Industri yang keyword-nya muncul di artikel
        Gabungkan dan deduplicate.
        """
        candidates: Dict[str, float] = {}  # industry → priority_score

        # 1. Industri dengan rules eksplisit
        for industry in topic_rules:
            rule = topic_rules[industry]
            score = rule.get("impact_score", 0.5)
            candidates[industry] = score

        # 2. Industri berdasarkan exposure dalam industry_mapping
        industries_data = self._industry_mapping.get("industries", {})
        for ind_key, ind_data in industries_data.items():
            if ind_key in candidates:
                continue  # Sudah ada dari rules
            exposure = ind_data.get("topic_exposure", {}).get(topic, 0)
            if exposure >= EXPOSURE_THRESHOLD:
                # Scale exposure ke impact_score awal (lebih rendah dari rules)
                candidates[ind_key] = exposure * 0.6

        # 3. Industri berdasarkan keyword matching
        if keywords:
            keywords_lower = {kw.lower() for kw in keywords}
            for ind_key, ind_data in industries_data.items():
                if ind_key in candidates:
                    continue
                ind_keywords = {k.lower() for k in ind_data.get("keywords", [])}
                if ind_keywords & keywords_lower:  # Ada irisan
                    candidates[ind_key] = 0.4  # Skor dasar untuk keyword match

        # Urutkan berdasarkan score, ambil top-N
        sorted_candidates = sorted(
            candidates.items(), key=lambda x: x[1], reverse=True
        )
        return [ind for ind, _ in sorted_candidates[:max_industries]]

    def _build_impact_record(
        self,
        industry_key: str,
        topic: str,
        sentiment: str,
        topic_rules: Dict,
        content: str,
        keywords: List[str],
    ) -> Optional[ImpactRecord]:
        """Bangun satu ImpactRecord untuk satu industri."""
        industry_name = INDUSTRY_DISPLAY_NAMES.get(industry_key, industry_key)

        # Gunakan rules jika tersedia untuk industri ini
        rule = topic_rules.get(industry_key)

        if rule:
            # Rule-based impact record
            risk_text = self._risk_engine.enrich(
                base_text=rule.get("risk", ""),
                topic=topic,
                sentiment=sentiment,
                industry=industry_key,
                content=content,
            )
            opportunity_text = self._opportunity_engine.enrich(
                base_text=rule.get("opportunity", ""),
                topic=topic,
                sentiment=sentiment,
                industry=industry_key,
            )
            recommendation_text = self._recommendation_engine.enrich(
                base_text=rule.get("recommendation", ""),
                topic=topic,
                sentiment=sentiment,
                industry=industry_key,
                keywords=keywords,
            )

            return ImpactRecord(
                industry=industry_key,
                industry_name=industry_name,
                impact_level=rule.get("impact_level", ImpactLevel.MEDIUM),
                impact_description=rule.get("impact_description", ""),
                risk=risk_text,
                opportunity=opportunity_text,
                recommendation=recommendation_text,
                impact_score=float(rule.get("impact_score", 0.5)),
                is_llm_generated=False,
                source="rules",
            )

        # Tidak ada rule eksplisit — generate dari exposure + context
        exposure = (
            self._industry_mapping
            .get("industries", {})
            .get(industry_key, {})
            .get("topic_exposure", {})
            .get(topic, 0.4)
        )

        return ImpactRecord(
            industry=industry_key,
            industry_name=industry_name,
            impact_level=self._exposure_to_level(exposure),
            impact_description=self._risk_engine.generate_generic_description(
                topic=topic, sentiment=sentiment, industry=industry_name
            ),
            risk=self._risk_engine.generate_generic(
                topic=topic, sentiment=sentiment, industry=industry_name
            ),
            opportunity=self._opportunity_engine.generate_generic(
                topic=topic, sentiment=sentiment, industry=industry_name
            ),
            recommendation=self._recommendation_engine.generate_generic(
                topic=topic, sentiment=sentiment, industry=industry_name
            ),
            impact_score=round(exposure * 0.7, 2),
            is_llm_generated=False,
            source="generic",
        )

    def _exposure_to_level(self, exposure: float) -> str:
        if exposure >= 0.8:
            return ImpactLevel.HIGH
        elif exposure >= 0.5:
            return ImpactLevel.MEDIUM
        return ImpactLevel.LOW

    # ── JSON loaders (di-cache) ───────────────────────────────────────────────

    def _load_rules(self) -> Dict:
        """Load impact_rules.json. Dipanggil sekali saat init."""
        try:
            path = os.path.abspath(_IMPACT_RULES_PATH)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rules = data.get("rules", {})
            logger.info(f"Impact rules loaded: {len(rules)} topik")
            return rules
        except FileNotFoundError:
            logger.error(f"impact_rules.json tidak ditemukan di {_IMPACT_RULES_PATH}")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing impact_rules.json: {e}")
            return {}

    def _load_industry_mapping(self) -> Dict:
        """Load industry_mapping.json. Dipanggil sekali saat init."""
        try:
            path = os.path.abspath(_INDUSTRY_MAPPING_PATH)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.info(f"Industry mapping loaded: {len(data.get('industries', {}))} industri")
            return data
        except FileNotFoundError:
            logger.error(f"industry_mapping.json tidak ditemukan di {_INDUSTRY_MAPPING_PATH}")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing industry_mapping.json: {e}")
            return {}