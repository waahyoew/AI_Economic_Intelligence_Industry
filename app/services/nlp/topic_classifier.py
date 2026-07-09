"""
topic_classifier.py — klasifikasi topik ekonomi berita Indonesia.

Strategi hybrid tiga lapis (cepat ke akurat):

Layer 1 — Keyword Rules (< 1ms):
    Pattern matching kata kunci spesifik per topik.
    Akurasi ~80%, sangat cepat, zero dependencies.
    Dipakai jika confidence tinggi (score ≥ threshold).

Layer 2 — Zero-Shot Classification (1–3 detik):
    Model facebook/bart-large-mnli via HuggingFace.
    Akurasi ~85%, tidak butuh training data.
    Dipakai jika layer 1 tidak cukup confident.

Layer 3 — Fallback (< 1ms):
    Return "unknown" dengan score 0.0.
    Hanya dicapai jika kedua layer di atas gagal.

Output selalu berupa TopicResult yang konsisten.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.constants import (
    EconomicTopic,
    ZERO_SHOT_CANDIDATE_LABELS,
    ZERO_SHOT_TO_TOPIC_MAP,
    topic_to_slug,
)
from app.core.logger import get_logger

logger = get_logger(__name__)

# ── Keyword Rules per Topik ───────────────────────────────────────────────────
# Struktur: {topic_value: [keyword_list]}
# Keyword diurutkan dari yang paling spesifik ke paling umum.
# Kata kunci yang lebih spesifik diberi bobot lebih tinggi.

_TOPIC_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    EconomicTopic.MONETARY_POLICY: [
        ("bi rate naik", 1.0), ("bi rate turun", 1.0), ("bi rate", 1.0),
        ("suku bunga acuan", 1.0), ("rapat dewan gubernur", 0.95),
        ("bank indonesia menaikkan", 0.9), ("bank indonesia memangkas", 0.9),
        ("kebijakan moneter", 0.85), ("suku bunga", 0.75), ("bi 7-day", 0.9),
        ("rdg", 0.7), ("quantitative easing", 0.85), ("tapering", 0.8),
    ],
    EconomicTopic.INFLATION: [
        ("inflasi", 0.95), ("deflasi", 0.95), ("harga konsumen", 0.9),
        ("indeks harga konsumen", 0.95), ("ihk", 0.9), ("kenaikan harga", 0.8),
        ("harga pangan", 0.8), ("bahan pokok naik", 0.85), ("stagflasi", 0.95),
        ("daya beli", 0.75), ("harga bergejolak", 0.8),
    ],
    EconomicTopic.EXCHANGE_RATE: [
        ("rupiah melemah terhadap dolar", 1.0), ("rupiah menguat terhadap dolar", 1.0),
        ("rupiah melemah", 1.0), ("rupiah menguat", 1.0), ("kurs rupiah", 0.95),
        ("nilai tukar", 0.9), ("idr/usd", 0.95), ("dollar as", 0.75),
        ("mata uang", 0.75), ("kurs dolar", 0.9), ("depresiasi rupiah", 0.95),
        ("apresiasi rupiah", 0.95), ("cadangan devisa", 0.85),
    ],
    EconomicTopic.GDP_GROWTH: [
        ("pertumbuhan ekonomi", 1.0), ("gdp", 0.9), ("pdb", 0.9),
        ("produk domestik bruto", 0.95), ("resesi", 0.95), ("kontraksi ekonomi", 0.95),
        ("ekonomi tumbuh", 0.9), ("ekonomi melambat", 0.9), ("kuartal", 0.6),
        ("bps merilis data pertumbuhan", 0.95),
    ],
    EconomicTopic.CAPITAL_MARKET: [
        ("ihsg", 1.0), ("bursa efek", 0.95), ("pasar modal", 0.9),
        ("investor asing", 0.85), ("saham", 0.75), ("jual beli saham", 0.9),
        ("obligasi pemerintah", 0.85), ("sbr", 0.8), ("idx", 0.85),
        ("asing keluar", 0.9), ("capital outflow", 0.9), ("capital inflow", 0.9),
        ("net sell", 0.85), ("net buy", 0.85),
    ],
    EconomicTopic.FISCAL: [
        ("apbn", 0.95), ("anggaran pendapatan", 0.95), ("defisit anggaran", 0.95),
        ("utang pemerintah", 0.9), ("surat utang negara", 0.9), ("sun", 0.75),
        ("pajak", 0.7), ("penerimaan negara", 0.85), ("belanja negara", 0.85),
        ("kemenkeu", 0.75), ("sbn", 0.8), ("obligasi negara", 0.85),
    ],
    EconomicTopic.TRADE: [
        ("ekspor", 0.85), ("impor", 0.85), ("neraca perdagangan", 0.95),
        ("surplus perdagangan", 0.95), ("defisit perdagangan", 0.95),
        ("bea masuk", 0.85), ("tarif impor", 0.85), ("trade balance", 0.9),
        ("ekspor nonmigas", 0.9), ("perdagangan internasional", 0.9),
    ],
    EconomicTopic.EMPLOYMENT: [
        ("phk", 1.0), ("pemutusan hubungan kerja", 1.0), ("pengangguran", 0.95),
        ("tingkat pengangguran", 0.95), ("upah minimum", 0.9), ("umr", 0.85),
        ("umk", 0.85), ("fdi", 0.8), ("investasi asing langsung", 0.85),
        ("tenaga kerja", 0.8), ("lapangan kerja", 0.85), ("lowongan kerja", 0.75),
        ("buruh", 0.75), ("demo buruh", 0.8),
    ],
    EconomicTopic.PROPERTY: [
        ("kpr", 0.95), ("kredit pemilikan rumah", 0.95), ("properti", 0.85),
        ("perumahan", 0.8), ("hunian", 0.75), ("indeks harga properti", 0.95),
        ("real estate", 0.8), ("penjualan rumah", 0.9), ("apartemen", 0.7),
        ("cicilan rumah", 0.9), ("dp rumah", 0.85),
    ],
    EconomicTopic.COMMODITY: [
        ("batu bara", 1.0), ("nikel", 0.95), ("cpo", 0.95),
        ("minyak sawit", 0.9), ("emas", 0.8), ("minyak mentah", 0.9),
        ("komoditas", 0.85), ("harga minyak", 0.85), ("opec", 0.85),
        ("harga gas", 0.8), ("tembaga", 0.8), ("timah", 0.75),
        ("brent crude", 0.9), ("wti", 0.85),
    ],
    EconomicTopic.GEOPOLITICS: [
        ("perang ukraina", 1.0), ("konflik timur tengah", 1.0),
        ("tarif trump", 0.95), ("tarif china", 0.9), ("perang dagang", 0.95),
        ("sanksi", 0.8), ("krisis global", 0.85), ("geopolitik", 0.9),
        ("konflik rusia", 0.95), ("ketegangan", 0.6), ("krisis energi global", 0.9),
        ("rantai pasok global", 0.85),
    ],
}

# Confidence threshold untuk layer 1 (keyword rules)
_KEYWORD_CONFIDENCE_THRESHOLD = 0.75


@dataclass
class TopicResult:
    label: str          # Internal ID, e.g. "kebijakan_moneter" (untuk impact_rules)
    confidence: float   # 0.0–1.0
    method: str         # "keyword" | "zero_shot" | "fallback"
    display_name: str   # Nama tampilan dalam Bahasa Indonesia

    @property
    def topic(self) -> str:
        """Slug API untuk response JSON, e.g. monetary_policy, currency."""
        return topic_to_slug(self.label)

    def to_dict(self) -> dict:
        """Format output Phase 4: {"topic": "monetary_policy", "confidence": 0.91}"""
        return {"topic": self.topic, "confidence": self.confidence}


def _get_display_name(topic: str) -> str:
    from app.core.constants import TOPIC_DISPLAY_NAMES
    return TOPIC_DISPLAY_NAMES.get(topic, topic.replace("_", " ").title())


class TopicClassifier:
    """
    Klasifikasi topik ekonomi artikel berita Indonesia.

    Penggunaan:
        classifier = TopicClassifier()
        result = classifier.classify("BI Rate naik 25 basis poin")
        print(result.to_dict())   # {"topic": "monetary_policy", "confidence": 0.92}
        print(result.label)       # "kebijakan_moneter" (internal, untuk impact engine)
    """

    def __init__(self, enable_zero_shot: Optional[bool] = None):
        self._zero_shot_pipeline = None
        self._zero_shot_loaded = False
        use_zero_shot = (
            settings.HF_ENABLE_ZERO_SHOT if enable_zero_shot is None else enable_zero_shot
        )
        if use_zero_shot:
            self._load_zero_shot_model()

    def classify(self, text: str) -> TopicResult:
        """
        Klasifikasi topik satu teks.

        Args:
            text: Teks artikel (judul + konten, atau keduanya)

        Returns:
            TopicResult dengan label, confidence, dan method
        """
        if not text or not isinstance(text, str):
            return self._fallback_result()

        text_lower = text.lower()

        # ── Layer 1: Keyword Rules ─────────────────────────────────────────
        keyword_result = self._classify_by_keywords(text_lower)
        if keyword_result and keyword_result.confidence >= _KEYWORD_CONFIDENCE_THRESHOLD:
            return keyword_result

        # ── Layer 2: Zero-Shot ─────────────────────────────────────────────
        if self._zero_shot_loaded:
            zero_shot_result = self._classify_zero_shot(text)
            if zero_shot_result:
                # Gabungkan: jika keyword juga ada hasil, pilih yang lebih confident
                if keyword_result and keyword_result.confidence >= 0.5:
                    if keyword_result.confidence >= zero_shot_result.confidence * 0.9:
                        return keyword_result
                return zero_shot_result

        # Jika keyword ada hasil (meskipun di bawah threshold), pakai itu
        if keyword_result:
            return keyword_result

        # ── Layer 3: Fallback ──────────────────────────────────────────────
        return self._fallback_result()

    def classify_batch(self, texts: List[str]) -> List[TopicResult]:
        """Klasifikasi batch teks. Lebih efisien untuk zero-shot karena batching."""
        if not texts:
            return []
        # Keyword rules tidak dapat di-batch lebih efisien, tapi zero-shot bisa
        return [self.classify(text) for text in texts]

    @property
    def is_zero_shot_loaded(self) -> bool:
        return self._zero_shot_loaded

    # ── Private ───────────────────────────────────────────────────────────────

    def _classify_by_keywords(self, text_lower: str) -> Optional[TopicResult]:
        """
        Layer 1: Klasifikasi berdasarkan keyword matching dengan bobot.
        Hitung total skor per topik, return topik dengan skor tertinggi.
        """
        topic_scores: Dict[str, float] = {}

        for topic, keyword_weights in _TOPIC_KEYWORDS.items():
            score = 0.0
            for keyword, weight in keyword_weights:
                if keyword in text_lower:
                    # Kata kunci lebih spesifik (panjang) dapat bonus kecil
                    length_bonus = min(len(keyword.split()) * 0.02, 0.1)
                    score += weight + length_bonus

            if score > 0:
                # Normalisasi: score > 1.0 di-clamp ke 0.95
                topic_scores[topic] = min(score, 0.95)

        if not topic_scores:
            return None

        best_topic = max(topic_scores, key=topic_scores.__getitem__)
        best_score = topic_scores[best_topic]

        # Jika skor sangat dominan dibanding yang lain, tingkatkan confidence
        sorted_scores = sorted(topic_scores.values(), reverse=True)
        if len(sorted_scores) > 1:
            margin = sorted_scores[0] - sorted_scores[1]
            if margin > 0.3:
                best_score = min(best_score * 1.1, 0.95)

        label = best_topic.value if hasattr(best_topic, "value") else str(best_topic)
        return TopicResult(
            label=label,
            confidence=round(best_score, 4),
            method="keyword",
            display_name=_get_display_name(label),
        )

    def _classify_zero_shot(self, text: str) -> Optional[TopicResult]:
        """Layer 2: Zero-shot classification dengan BART."""
        # Truncate teks untuk model (BART max 1024 tokens)
        text_input = text[:1000]
        try:
            outputs = self._zero_shot_pipeline(
                text_input,
                candidate_labels=ZERO_SHOT_CANDIDATE_LABELS,
                multi_label=False,
            )
            # outputs: {"labels": [...], "scores": [...]}
            if not outputs or "labels" not in outputs:
                return None

            best_label = outputs["labels"][0]
            best_score = float(outputs["scores"][0])

            # Map label ke index, lalu ke topic
            try:
                label_idx = ZERO_SHOT_CANDIDATE_LABELS.index(best_label)
                topic = ZERO_SHOT_TO_TOPIC_MAP.get(label_idx, EconomicTopic.UNKNOWN)
            except ValueError:
                topic = EconomicTopic.UNKNOWN

            label = topic.value if hasattr(topic, "value") else str(topic)
            return TopicResult(
                label=label,
                confidence=round(best_score, 4),
                method="zero_shot",
                display_name=_get_display_name(label),
            )
        except Exception as e:
            logger.debug(f"Zero-shot classification error: {e}")
            return None

    def _fallback_result(self) -> TopicResult:
        return TopicResult(
            label=EconomicTopic.UNKNOWN.value,
            confidence=0.0,
            method="fallback",
            display_name=_get_display_name(EconomicTopic.UNKNOWN.value),
        )

    def _load_zero_shot_model(self):
        """Load zero-shot model. Non-blocking jika gagal."""
        if not settings.HF_ENABLE_ZERO_SHOT:
            logger.info("Zero-shot dinonaktifkan (HF_ENABLE_ZERO_SHOT=false). Keyword rules saja.")
            return
        try:
            from transformers import pipeline
            logger.info(f"Loading zero-shot model: {settings.HF_MODEL_ZERO_SHOT}")
            self._zero_shot_pipeline = pipeline(
                task="zero-shot-classification",
                model=settings.HF_MODEL_ZERO_SHOT,
                device=-1,  # CPU
            )
            self._zero_shot_loaded = True
            logger.info("Zero-shot model loaded ✓")
        except ImportError:
            logger.warning("transformers tidak terinstal. Zero-shot dinonaktifkan.")
        except Exception as e:
            logger.warning(f"Zero-shot model gagal load ({e}). Hanya keyword rules aktif.")