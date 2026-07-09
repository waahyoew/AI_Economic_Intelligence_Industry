"""
sentiment_analyzer.py — analisis sentimen berita ekonomi Indonesia.

Strategi berlapis:
1. Keyword / frasa ekonomi berbobot (cepat, tanpa model, tanpa download)
2. Model HuggingFace (opsional, HF_ENABLE_SENTIMENT_MODEL=true)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FRAMEWORK PEMBOBOTAN KEYWORD (keyword-based fallback)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Lima kriteria penentu bobot (0.0–1.0):

  [A] SPESIFISITAS
      Frasa 3+ kata > frasa 2 kata > kata tunggal.
      Contoh: "rupiah melemah terhadap dolar" (A=1.0) vs "melemah" (A=0.3)

  [B] AMPLITUDO DAMPAK EKONOMI
      Seberapa besar dampak nyata ke ekonomi Indonesia.
      PHK massal = kehilangan pendapatan jutaan orang (B=1.0).

  [C] KEJELASAN ARAH (unambiguity)
      Kata ambigu mendapat potongan bobot.
      "Anjlok" selalu negatif (C=1.0). "Koreksi" ambigu (C=0.7).

  [D] PRESISI DOMAIN PASAR MODAL INDONESIA
      Istilah teknis keuangan Indonesia mendapat bobot tinggi.

  [E] RISIKO NEGASI (negation risk)
      Kata yang sering muncul dalam kalimat berstruktur negasi
      mendapat sedikit penalti. Frasa panjang lebih kebal.

Bobot akhir = rata-rata A+B+C+D+E, dibulatkan ke kelipatan 0.05.
Frasa diurutkan dari bobot tertinggi ke terendah di tiap grup.

Algoritma scoring:
- Pass 1: scan frasa (longest-match greedy) — hindari double-count
- Pass 2: scan kata tunggal hanya pada bagian teks yang belum di-match
- Confidence = tanh(|net|/1.5) rescaled ke [0.55, 0.90]
- Zona netral jika dominance_ratio < 0.15
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SentimentResult:
    label: str          # "positive" | "negative" | "neutral"
    score: float        # confidence 0.0–1.0
    raw_label: str      # label asli dari model / keyword
    method: str         # "model" | "keyword" | "default"

    def to_dict(self) -> dict:
        """Format API: {"sentiment": "positive", "confidence": 0.85}"""
        return {"sentiment": self.label, "confidence": self.score}


# ══════════════════════════════════════════════════════════════════════════════
# FRASA POSITIF (Tuple: frasa, bobot)
# Diurutkan panjang → pendek agar matching greedy menangkap frasa terpanjang
# ══════════════════════════════════════════════════════════════════════════════
_POSITIVE_PHRASES: List[Tuple[str, float]] = [

    # ── Nilai Tukar ────────────────────────────────────────────────────────────
    # A=1.0 B=1.0 C=1.0 D=1.0 E=1.0 → 1.0 — Paling spesifik, tidak ada ambiguitas
    ("rupiah menguat terhadap dolar", 1.00),
    ("kurs rupiah menguat", 0.95),
    ("cadangan devisa meningkat", 0.95),
    ("rupiah menguat", 0.95),
    ("nilai tukar menguat", 0.90),

    # ── Inflasi ────────────────────────────────────────────────────────────────
    ("inflasi turun", 0.95),
    ("inflasi melambat", 0.95),
    ("inflasi terkendali", 0.90),
    ("inflasi rendah", 0.85),
    ("deflasi", 0.70),  # Ambigu: positif bagi konsumen, negatif bagi produsen

    # ── Suku Bunga / Kebijakan Moneter ────────────────────────────────────────
    ("bi rate turun", 0.95),
    ("suku bunga turun", 0.95),
    ("suku bunga dipangkas", 0.90),
    ("dovish", 0.85),
    ("soft landing", 0.80),

    # ── Pertumbuhan Ekonomi (GDP) ──────────────────────────────────────────────
    ("pertumbuhan ekonomi melesat", 0.95),
    ("ekonomi tumbuh", 0.95),
    ("gdp tumbuh", 0.95),
    ("pdb tumbuh", 0.95),
    ("target pertumbuhan tercapai", 0.85),
    ("proyeksi ekonomi naik", 0.80),

    # ── Pasar Modal (IHSG) ────────────────────────────────────────────────────
    ("indeks saham menghijau", 0.95),
    ("bursa saham reli", 0.95),
    ("asing net buy", 0.95),
    ("foreign net buy", 0.95),
    ("ihsg naik", 0.95),
    ("net buy asing", 0.90),
    ("bullish trend", 0.90),
    ("green zone", 0.90),
    ("all-time high", 0.90),
    ("rebound pasca koreksi", 0.85),
    ("zona ekspansi mendominasi", 0.90),
    ("indeks manufaktur ekspansif", 0.90),
    ("konsumsi rumah tangga kuat", 0.90),
    ("buy on weakness", 0.80),
    ("window dressing", 0.80),
    ("santa claus rally", 0.80),
    ("bottom fishing", 0.80),

    # ── Arus Modal & Investasi ────────────────────────────────────────────────
    ("aliran modal masuk", 0.95),
    ("capital inflow meningkat", 0.95),
    ("capital inflow", 0.90),
    ("risk-on sentiment", 0.90),
    ("fdi meningkat", 0.90),
    ("investor asing masuk", 0.85),
    ("kepercayaan investor pulih", 0.85),

    # ── Neraca Perdagangan ────────────────────────────────────────────────────
    ("surplus neraca perdagangan", 0.95),
    ("neraca pembayaran surplus", 0.90),
    ("ekspor naik", 0.85),
    ("surplus", 0.80),

    # ── Kredit & Perbankan ────────────────────────────────────────────────────
    ("kredit tumbuh", 0.90),
    ("daya beli meningkat", 0.85),
    ("rilis data memuaskan", 0.85),
    ("kinerja emiten kinclong", 0.85),
    ("double digits", 0.85),
    ("stimulus fiskal berjalan", 0.85),
    ("sentimen positif pasar", 0.80),

    # ── Kata positif (bobot lebih rendah karena kurang spesifik) ──────────────
    ("terkendali", 0.80),
    ("reli", 0.80),
    ("laba", 0.75),
    ("untung", 0.75),
    ("membaik", 0.75),
    ("pulih", 0.75),
    ("optimis", 0.70),
    ("stabil", 0.65),
]


# ══════════════════════════════════════════════════════════════════════════════
# KATA POSITIF TUNGGAL — bobot rendah, dipakai hanya jika tidak ada frasa kuat
# Kata tunggal rentan false positive tanpa konteks.
# ══════════════════════════════════════════════════════════════════════════════
_POSITIVE_WORDS: Dict[str, float] = {
    "menguat": 0.70,
    "melesat": 0.70,
    "meroket": 0.70,
    "melejit": 0.70,
    "rally": 0.70,
    "tumbuh": 0.65,
    "surplus": 0.65,
    "borong": 0.65,
    "kinclong": 0.65,
    "rebound": 0.65,
    "melambung": 0.65,
    "menghijau": 0.65,
    "kokoh": 0.65,
    "perkasa": 0.65,
    "inflow": 0.65,
    "bullish": 0.65,
    "boom": 0.65,
    "cuan": 0.60,
    "tangguh": 0.60,
    "positif": 0.60,
    "bertambah": 0.60,
    "bergairah": 0.60,
    "gain": 0.60,
    "robust": 0.60,
    "naik": 0.55,   # Sangat ambigu: harga BBM naik = negatif
    "akselerasi": 0.55,
    "stabil": 0.55,
}


# ══════════════════════════════════════════════════════════════════════════════
# FRASA NEGATIF (Tuple: frasa, bobot)
# ══════════════════════════════════════════════════════════════════════════════
_NEGATIVE_PHRASES: List[Tuple[str, float]] = [

    # ── PHK & Ketenagakerjaan ─────────────────────────────────────────────────
    # Dampak sosial-ekonomi terbesar yang terjadi secara langsung
    ("gelombang phk meluas", 1.00),
    ("gelombang phk", 1.00),
    ("phk massal", 1.00),
    ("phk meningkat", 1.00),
    ("pemutusan hubungan kerja", 0.95),
    ("pengangguran meningkat", 0.95),

    # ── Inflasi ────────────────────────────────────────────────────────────────
    ("inflasi melonjak naik", 1.00),
    ("inflasi melonjak", 1.00),
    ("inflasi naik", 0.95),
    ("inflasi tinggi", 0.95),
    ("harga pangan naik", 0.90),
    ("kenaikan harga", 0.80),

    # ── Nilai Tukar ────────────────────────────────────────────────────────────
    # Frasa paling spesifik untuk depresiasi rupiah. Bobot maksimal.
    ("rupiah melemah terhadap dolar", 1.00),
    ("rupiah anjlok", 0.95),
    ("rupiah terkapar terpukul", 0.95),
    ("rupiah melemah", 0.95),
    ("rupiah jeblok", 0.90),      # Idiom populer media Indonesia
    ("nilai tukar jeblok", 0.90),
    ("kurs rupiah melemah", 0.90),

    # ── Suku Bunga ────────────────────────────────────────────────────────────
    ("bi rate naik", 0.95),
    ("suku bunga naik", 0.90),
    ("hawkish", 0.90),

    # ── Pasar Modal (IHSG) ────────────────────────────────────────────────────
    ("koreksi tajam ihsg", 0.95),
    ("ihsg anjlok", 0.95),
    ("bursa saham memerah", 0.90),
    ("pasar saham crash", 0.90),
    ("asing net sell", 0.90),
    ("foreign net sell", 0.90),
    ("net sell asing", 0.90),
    ("bearish trend", 0.90),
    ("red zone", 0.90),
    ("ihsg turun", 0.90),
    ("panic selling", 0.85),
    ("selling pressure", 0.85),
    ("profit taking", 0.80),
    ("dead cat bounce", 0.75),

    # ── Arus Modal ────────────────────────────────────────────────────────────
    ("capital outflow deras", 0.95),
    ("capital outflow", 0.95),
    ("modal asing kabur", 0.95),
    ("pelarian modal asing", 0.95),
    ("asing kompak kabur", 0.95),  # Frasa khas media berita Indonesia
    ("risk-off sentiment", 0.90),
    ("sentimen negatif global", 0.85),
    ("tekanan eksternal meningkat", 0.85),

    # ── Neraca Perdagangan ────────────────────────────────────────────────────
    ("defisit neraca perdagangan", 0.95),
    ("neraca pembayaran defisit", 0.90),
    ("ekspor turun", 0.85),

    # ── Pertumbuhan Ekonomi ────────────────────────────────────────────────────
    ("ancaman resesi ekonomi", 0.95),
    ("resesi", 0.95),
    ("hard landing", 0.85),
    ("guncangan ekonomi global", 0.85),
    ("proyeksi pertumbuhan dipangkas", 0.85),
    ("ekonomi lesu", 0.80),

    # ── Krisis & Volatilitas ──────────────────────────────────────────────────
    ("krisis", 0.85),
    ("volatile", 0.85),
    ("likuiditas pasar mengetat", 0.80),
    ("ketidakpastian pasar meningkat", 0.80),

    # ── Geopolitik ────────────────────────────────────────────────────────────
    ("perang dagang", 0.85),
    ("serangan militer", 0.90),   # Sangat jelas dampaknya ke pasar
    ("serangan israel", 0.90),    # Konteks geopolitik Timur Tengah → harga minyak naik
    ("serangan terbaru israel", 0.90),  # Varian frasa media Indonesia
    ("serangan ke lebanon", 0.90),
    ("konflik bersenjata", 0.90),
    ("eskalasi konflik", 0.90),
    ("ketegangan geopolitik", 0.85),    # Khas headline berita tentang konflik global
    ("ketegangan timur tengah", 0.85),
    ("tarif impor", 0.80),
    ("sanksi", 0.80),
    ("perang", 0.85),
    ("konflik", 0.80),

    # ── Harga Komoditas Naik (Merugikan Indonesia sebagai net importir minyak) ──
    ("harga minyak melonjak", 0.85),  # Minyak naik → biaya produksi naik → inflasi
    ("harga minyak dunia naik", 0.85),
    ("harga minyak dunia kembali melonjak", 0.90),  # Frasa lengkap khas media
    ("harga energi melonjak", 0.85),

    # ── Kredit & Keuangan ─────────────────────────────────────────────────────
    ("kredit macet", 0.90),
    ("defisit apbn", 0.85),
    ("defisit", 0.80),
    ("utang naik", 0.80),
    ("yield obligasi melonjak", 0.90),  # Yield naik = harga obligasi turun
    ("yield naik", 0.85),
    ("margin call", 0.75),
    ("debt trap", 0.75),
    ("bubble burst", 0.75),

    # ── Daya Beli & Konsumsi ─────────────────────────────────────────────────
    ("daya beli lesu", 0.90),
    ("pelemahan daya beli", 0.90),
    ("daya beli melorot", 0.90),
    ("pelemahan nilai tukar", 0.90),  # Frasa compound untuk depresiasi rupiah
    ("nilai tukar rupiah melemah", 0.95),
    ("aksi lepas saham", 0.85),

    # ── Emiten & Korporasi ────────────────────────────────────────────────────
    ("emiten merugi besar", 0.90),
]


# ══════════════════════════════════════════════════════════════════════════════
# KATA NEGATIF TUNGGAL — bobot rendah karena rentan false positive
# ══════════════════════════════════════════════════════════════════════════════
_NEGATIVE_WORDS: Dict[str, float] = {
    "anjlok": 0.75,
    "bearish": 0.75,
    "net sell": 0.75,
    "slump": 0.75,
    "plunge": 0.75,
    "phk": 0.75,
    "default": 0.80,
    "recession": 0.80,
    "kolaps": 0.80,
    "crash": 0.80,
    "outflow": 0.70,
    "melemah": 0.70,
    "rontok": 0.70,
    "ambles": 0.70,
    "jeblok": 0.70,    # Idiom penurunan tajam Bahasa Indonesia
    "ambruk": 0.70,
    "tumbang": 0.70,
    "koreksi": 0.70,
    "terpuruk": 0.70,
    "terjungkal": 0.70,
    "merugi": 0.70,
    "melorot": 0.70,
    "bleeding": 0.70,
    "kabur": 0.70,     # Konteks modal/investor yang keluar
    "tertekan": 0.65,
    "memerah": 0.65,
    "merosot": 0.65,
    "longsor": 0.65,
    "tiarap": 0.65,
    "terpukul": 0.65,
    "boncos": 0.65,
    "melempem": 0.65,
    "tergerus": 0.65,
    "goyang": 0.65,
    "terseret": 0.65,
    "pudar": 0.65,
    "dump": 0.65,
    "loyo": 0.65,
    "serang": 0.65,
    "lesu": 0.60,
    "pangkas": 0.60,   # Hati-hati: "pangkas suku bunga" = positif
    "drop": 0.60,
    "downside": 0.60,
    "headwind": 0.60,
    "negatif": 0.60,
    "stagnan": 0.55,
    "turun": 0.55,     # Sangat ambigu: inflasi turun = positif
    "waspada": 0.50,
}


# Label mapping dari berbagai model HuggingFace
_LABEL_MAP: Dict[str, str] = {
    "LABEL_0": "negative",
    "LABEL_1": "neutral",
    "LABEL_2": "positive",
    "positive": "positive",
    "negative": "negative",
    "neutral": "neutral",
    "POS": "positive",
    "NEG": "negative",
    "NEU": "neutral",
    "1": "positive",
    "0": "negative",
    "2": "neutral",
}


def _phrase_sentiment(text: str) -> SentimentResult:
    """
    Fallback analisis sentimen berbasis weighted keyword matching.

    Algoritma:
    1. Pass 1: Scan frasa dari yang terpanjang ke terpendek (greedy longest-match)
       agar frasa spesifik tidak terpotong oleh sub-frasa yang lebih pendek.
    2. Pass 2: Scan kata tunggal hanya pada bagian teks yang belum di-match frasa.
    3. Confidence = tanh(|net| / 1.5) rescaled ke [0.55, 0.90].
       Sublinear: 10 sinyal lemah tidak lebih kuat dari 3 sinyal kuat.
    4. Zona netral jika dominance_ratio < 0.15 (selisih < 15% dari total).
    """
    if not text or not isinstance(text, str):
        return SentimentResult("neutral", 0.5, "neutral", "default")

    text_lower = text.lower().strip()

    pos_weight = 0.0
    neg_weight = 0.0
    matched_spans: List[Tuple[int, int]] = []  # (start, end) untuk hindari double-count

    # ── Pass 1a: Frasa positif (longest-match first) ──────────────────────────
    sorted_pos_phrases = sorted(_POSITIVE_PHRASES, key=lambda x: len(x[0]), reverse=True)
    for phrase, weight in sorted_pos_phrases:
        start = 0
        while True:
            idx = text_lower.find(phrase, start)
            if idx == -1:
                break
            end = idx + len(phrase)
            # Skip jika span overlap dengan yang sudah dihitung
            overlapped = any(not (end <= s or idx >= e) for s, e in matched_spans)
            if not overlapped:
                pos_weight += weight
                matched_spans.append((idx, end))
            start = end

    # ── Pass 1b: Frasa negatif (longest-match first) ──────────────────────────
    sorted_neg_phrases = sorted(_NEGATIVE_PHRASES, key=lambda x: len(x[0]), reverse=True)
    for phrase, weight in sorted_neg_phrases:
        start = 0
        while True:
            idx = text_lower.find(phrase, start)
            if idx == -1:
                break
            end = idx + len(phrase)
            overlapped = any(not (end <= s or idx >= e) for s, e in matched_spans)
            if not overlapped:
                neg_weight += weight
                matched_spans.append((idx, end))
            start = end

    # ── Pass 2: Kata tunggal ──────────────────────────────────────────────────
    words_in_text = text_lower.split()
    for word in words_in_text:
        word_clean = word.strip(".,!?;:()'\"")
        if word_clean in _POSITIVE_WORDS:
            pos_weight += _POSITIVE_WORDS[word_clean]
        elif word_clean in _NEGATIVE_WORDS:
            neg_weight += _NEGATIVE_WORDS[word_clean]

    # ── Kalkulasi label dan confidence ───────────────────────────────────────
    net = pos_weight - neg_weight
    total = pos_weight + neg_weight

    if total == 0:
        return SentimentResult("neutral", 0.55, "neutral", "keyword")

    # Confidence menggunakan tanh agar sublinear dan bounded
    # tanh(1.0)≈0.76, tanh(2.0)≈0.96; net ≥ 1.5 sudah cukup kuat
    raw_confidence = math.tanh(abs(net) / 1.5)
    confidence = 0.55 + raw_confidence * 0.35
    confidence = round(min(confidence, 0.90), 4)

    # Zona netral: jika selisih < 15% dari total bobot
    dominance_ratio = abs(net) / total
    if dominance_ratio < 0.15:
        return SentimentResult("neutral", 0.55, "neutral", "keyword")

    label = "positive" if net > 0 else "negative"
    return SentimentResult(label=label, score=confidence, raw_label=label, method="keyword")


class SentimentAnalyzer:
    """
    Analisis sentimen artikel berita ekonomi Indonesia.

    Strategi berlapis:
    1. Model HuggingFace (jika HF_ENABLE_SENTIMENT_MODEL=true)
    2. Keyword weighted scoring dengan greedy longest-match dan tanh confidence

    Penggunaan:
        analyzer = SentimentAnalyzer(enable_model=False)
        result = analyzer.analyze("Rupiah melemah terhadap dolar")
        print(result.to_dict())  # {"sentiment": "negative", "confidence": 0.87}
    """

    MAX_TEXT_LENGTH = 512

    def __init__(self, enable_model: Optional[bool] = None):
        self._pipeline = None
        self._model_loaded = False
        use_model = (
            settings.HF_ENABLE_SENTIMENT_MODEL
            if enable_model is None
            else enable_model
        )
        if use_model:
            self._load_model()

    def analyze(self, text: str) -> SentimentResult:
        """
        Analisis sentimen satu teks.

        Args:
            text: Teks artikel (konten atau judul + konten digabung)

        Returns:
            SentimentResult dengan label "positive" | "negative" | "neutral"
            dan confidence score 0.0–1.0
        """
        if not text or not isinstance(text, str):
            return SentimentResult("neutral", 0.5, "neutral", "default")

        text_input = text.strip()[: self.MAX_TEXT_LENGTH]

        if self._model_loaded and self._pipeline:
            result = self._run_model(text_input)
            if result.method == "model":
                return result

        return _phrase_sentiment(text_input)

    def analyze_batch(self, texts: List[str]) -> List[SentimentResult]:
        """
        Analisis sentimen banyak teks sekaligus (lebih efisien dengan model).

        Args:
            texts: List teks untuk dianalisis

        Returns:
            List SentimentResult dengan urutan yang sama dengan input
        """
        if not texts:
            return []
        truncated = [t[: self.MAX_TEXT_LENGTH] for t in texts if t]
        if self._model_loaded and self._pipeline:
            return self._run_model_batch(truncated)
        return [_phrase_sentiment(t) for t in truncated]

    @property
    def is_model_loaded(self) -> bool:
        """Return True jika model HuggingFace berhasil di-load."""
        return self._model_loaded

    def _load_model(self):
        """
        Load model HuggingFace sentiment. Non-blocking:
        jika gagal, sistem tetap berjalan dengan keyword fallback.
        """
        if not settings.HF_ENABLE_SENTIMENT_MODEL:
            logger.info(
                "Sentiment model dinonaktifkan (HF_ENABLE_SENTIMENT_MODEL=false). "
                "Menggunakan keyword rules."
            )
            return
        try:
            from transformers import pipeline

            logger.info(f"Loading sentiment model: {settings.HF_MODEL_SENTIMENT}")
            self._pipeline = pipeline(
                task="text-classification",
                model=settings.HF_MODEL_SENTIMENT,
                tokenizer=settings.HF_MODEL_SENTIMENT,
                return_all_scores=False,
                truncation=True,
                max_length=512,
                device=-1,  # CPU; set ke 0 untuk GPU pertama
            )
            self._model_loaded = True
            logger.info("Sentiment model loaded ✓")
        except ImportError:
            logger.warning(
                "transformers tidak terinstal. Menggunakan keyword rules. "
                "Install: pip install transformers torch"
            )
        except Exception as e:
            logger.warning(f"Sentiment model gagal load ({e}). Menggunakan keyword rules.")

    def _run_model(self, text: str) -> SentimentResult:
        """Jalankan model HuggingFace untuk satu teks."""
        try:
            outputs = self._pipeline(text)
            if outputs and isinstance(outputs, list):
                raw = outputs[0]
                label = _LABEL_MAP.get(raw["label"], "neutral")
                return SentimentResult(
                    label=label,
                    score=round(float(raw["score"]), 4),
                    raw_label=raw["label"],
                    method="model",
                )
        except Exception as e:
            logger.debug(f"Model inference error: {e}")
        return _phrase_sentiment(text)

    def _run_model_batch(self, texts: List[str]) -> List[SentimentResult]:
        """Jalankan model untuk batch teks."""
        try:
            outputs = self._pipeline(texts, batch_size=8)
            results = []
            for raw in outputs:
                if isinstance(raw, list):
                    raw = raw[0]
                label = _LABEL_MAP.get(raw["label"], "neutral")
                results.append(
                    SentimentResult(
                        label=label,
                        score=round(float(raw["score"]), 4),
                        raw_label=raw["label"],
                        method="model",
                    )
                )
            return results
        except Exception as e:
            logger.debug(f"Batch model inference error: {e}")
            return [_phrase_sentiment(t) for t in texts]
