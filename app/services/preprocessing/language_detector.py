"""
language_detector.py — deteksi bahasa artikel.

Strategi berlapis:
1. Heuristik cepat: cek kata fungsi Indonesia (O(n) waktu, tanpa library)
2. langdetect: library statistik, akurat untuk teks > 20 kata
3. Fallback: "id" (default karena platform fokus berita Indonesia)

Menggunakan singleton pattern — langdetect diinisialisasi sekali.
"""

from typing import Optional

from app.core.logger import get_logger
from app.utils.text_utils import is_mostly_indonesian

logger = get_logger(__name__)

# Kode bahasa yang didukung platform
SUPPORTED_LANGUAGES = {"id", "en"}
DEFAULT_LANGUAGE = "id"

# Kata fungsi khas Bahasa Indonesia untuk heuristik cepat
_ID_STRONG_MARKERS = {
    "yang", "dan", "di", "dengan", "untuk", "pada", "adalah", "dalam",
    "tidak", "akan", "ini", "itu", "dari", "ke", "oleh", "juga", "telah",
    "sudah", "atau", "tersebut", "serta", "bahwa", "karena", "namun",
    "tetapi", "seperti", "dapat", "bagi", "saat", "agar", "maka",
    "persen", "rupiah", "miliar", "triliun",
}

# Confidence threshold: di bawah ini, fallback ke heuristik
_MIN_TEXT_LENGTH_FOR_LANGDETECT = 40  # karakter


class LanguageDetector:
    """
    Deteksi bahasa artikel dengan strategi berlapis.

    Penggunaan:
        detector = LanguageDetector()
        lang = detector.detect("Bank Indonesia menaikkan BI Rate...")
        # → "id"
    """

    def __init__(self):
        self._langdetect_available = self._check_langdetect()

    def detect(self, text: str) -> str:
        """
        Deteksi bahasa dari teks. Return kode ISO 639-1 ('id', 'en', dll).
        Selalu return string, tidak pernah raise exception.
        """
        if not text or not isinstance(text, str):
            return DEFAULT_LANGUAGE

        text_clean = text.strip()
        if len(text_clean) < 10:
            return DEFAULT_LANGUAGE

        # ── Tahap 1: Heuristik cepat ──────────────────────────────────────────
        if self._heuristic_is_indonesian(text_clean):
            return "id"

        # ── Tahap 2: langdetect (jika tersedia dan teks cukup panjang) ────────
        if self._langdetect_available and len(text_clean) >= _MIN_TEXT_LENGTH_FOR_LANGDETECT:
            detected = self._run_langdetect(text_clean)
            if detected:
                return detected

        # ── Tahap 3: Fallback ─────────────────────────────────────────────────
        return DEFAULT_LANGUAGE

    def detect_with_confidence(self, text: str) -> dict:
        """
        Deteksi bahasa beserta confidence score.
        Return: {"language": "id", "confidence": 0.95, "method": "langdetect"}
        """
        if not text or len(text.strip()) < 10:
            return {"language": DEFAULT_LANGUAGE, "confidence": 0.5, "method": "fallback"}

        text_clean = text.strip()

        # Heuristik
        if self._heuristic_is_indonesian(text_clean):
            return {"language": "id", "confidence": 0.85, "method": "heuristic"}

        # langdetect
        if self._langdetect_available and len(text_clean) >= _MIN_TEXT_LENGTH_FOR_LANGDETECT:
            result = self._run_langdetect_with_prob(text_clean)
            if result:
                return result

        return {"language": DEFAULT_LANGUAGE, "confidence": 0.5, "method": "fallback"}

    # ── Private ───────────────────────────────────────────────────────────────

    def _heuristic_is_indonesian(self, text: str) -> bool:
        """
        Heuristik berbasis kata fungsi.
        Cepat (O(n)), tidak butuh library tambahan.
        """
        words = text.lower().split()
        if len(words) < 5:
            return False

        # Hitung berapa kata yang ada di daftar penanda kuat Indonesia
        id_count = sum(1 for w in words if w.rstrip(".,!?;:") in _ID_STRONG_MARKERS)
        ratio = id_count / len(words)

        # > 8% kata adalah penanda Indonesia → kemungkinan besar ID
        return ratio >= 0.08

    def _run_langdetect(self, text: str) -> Optional[str]:
        """Jalankan langdetect, return kode bahasa atau None jika gagal."""
        try:
            from langdetect import detect, LangDetectException
            lang = detect(text)
            # Map beberapa kode yang mungkin salah deteksi
            return self._normalize_lang_code(lang)
        except Exception:
            return None

    def _run_langdetect_with_prob(self, text: str) -> Optional[dict]:
        """Jalankan langdetect dengan probability distribution."""
        try:
            from langdetect import detect_langs, LangDetectException
            langs = detect_langs(text)
            if not langs:
                return None
            top = langs[0]
            return {
                "language": self._normalize_lang_code(top.lang),
                "confidence": round(top.prob, 3),
                "method": "langdetect",
            }
        except Exception:
            return None

    def _normalize_lang_code(self, code: str) -> str:
        """Normalisasi kode bahasa ke format yang kita gunakan."""
        # langdetect kadang return 'ms' (Melayu) untuk teks Indonesia
        if code in ("ms", "id"):
            return "id"
        if code in SUPPORTED_LANGUAGES:
            return code
        return DEFAULT_LANGUAGE

    def _check_langdetect(self) -> bool:
        """Cek apakah langdetect tersedia."""
        try:
            import langdetect  # noqa: F401
            return True
        except ImportError:
            logger.warning(
                "langdetect tidak terinstal. "
                "Deteksi bahasa menggunakan heuristik saja. "
                "Install dengan: pip install langdetect"
            )
            return False