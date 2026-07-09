"""
stemmer.py — stemming Bahasa Indonesia menggunakan PySastrawi.

PySastrawi mengimplementasikan algoritma Enhanced Confix Stripping (ECS)
yang dirancang khusus untuk morfologi Bahasa Indonesia.

Optimasi performa:
- Singleton pattern: Sastrawi factory hanya dibuat sekali
- LRU cache: kata yang sama tidak di-stem ulang
- Batch processing: proses list sekaligus lebih efisien

Fallback: jika PySastrawi tidak tersedia, stemmer menjadi no-op
(return kata apa adanya) sehingga pipeline tidak crash.
"""

from functools import lru_cache
from typing import List, Optional

from app.core.logger import get_logger

logger = get_logger(__name__)

# Kata-kata ekonomi penting yang TIDAK boleh di-stem
# karena Sastrawi kadang membuat hasil yang salah untuk istilah teknis
PROTECTED_TERMS = {
    # Institusi & instrumen
    "inflasi", "deflasi", "stagflasi", "resesi", "ekspansi",
    "likuiditas", "solvabilitas", "profitabilitas",
    "obligasi", "saham", "derivatif", "reksa dana",
    "kredit", "debit", "neraca", "laba", "rugi",
    # Singkatan
    "bi", "bps", "ojk", "apbn", "apbd", "ihsg", "gdp", "pdb",
    "cpo", "kpr", "fdi", "umkm", "bumn",
    # Istilah keuangan Inggris yang lazim
    "rate", "spread", "yield", "default", "leverage",
}


class Stemmer:
    """
    Stemmer Bahasa Indonesia berbasis PySastrawi.

    Penggunaan:
        stemmer = Stemmer()
        result = stemmer.stem("menaikkan")   # → "naik"
        tokens = stemmer.stem_tokens(["menaikkan", "perekonomian"])
        # → ["naik", "ekonomi"]
    """

    def __init__(self):
        self._factory = None
        self._stemmer = None
        self._available = self._init_sastrawi()

    def stem(self, word: str) -> str:
        """
        Stem satu kata. Return kata asli jika stemmer tidak tersedia
        atau kata ada di daftar protected.
        """
        if not word or not isinstance(word, str):
            return word

        word_lower = word.lower().strip()

        # Protected terms: jangan di-stem
        if word_lower in PROTECTED_TERMS:
            return word_lower

        # Kata pendek (≤ 3 huruf): tidak perlu di-stem
        if len(word_lower) <= 3:
            return word_lower

        if not self._available or not self._stemmer:
            return word_lower

        return self._cached_stem(word_lower)

    def stem_tokens(self, tokens: List[str]) -> List[str]:
        """Stem list token sekaligus. Lebih efisien karena memanfaatkan cache."""
        return [self.stem(token) for token in tokens]

    def stem_text(self, text: str) -> str:
        """
        Stem semua kata dalam teks.
        Input: string teks
        Output: string teks yang sudah di-stem

        Catatan: gunakan ini hanya jika Anda butuh teks ter-stem sebagai string.
        Untuk pipeline, lebih baik stem setelah tokenisasi.
        """
        if not text:
            return text
        words = text.split()
        stemmed = self.stem_tokens(words)
        return " ".join(stemmed)

    @property
    def is_available(self) -> bool:
        """Cek apakah PySastrawi tersedia."""
        return self._available

    # ── Private ───────────────────────────────────────────────────────────────

    def _init_sastrawi(self) -> bool:
        """Inisialisasi PySastrawi. Return True jika berhasil."""
        try:
            from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
            self._factory = StemmerFactory()
            # PySastrawi: create_stemmer(); versi lama/PHP port: createStemmer()
            if hasattr(self._factory, "create_stemmer"):
                self._stemmer = self._factory.create_stemmer()
            elif hasattr(self._factory, "createStemmer"):
                self._stemmer = self._factory.createStemmer()
            else:
                raise AttributeError("StemmerFactory tidak punya create_stemmer/createStemmer")
            logger.info("PySastrawi stemmer berhasil diinisialisasi")
            return True
        except ImportError:
            logger.warning(
                "PySastrawi tidak terinstal. Stemming dinonaktifkan. "
                "Install: pip install PySastrawi"
            )
            return False
        except Exception as e:
            logger.error(f"Sastrawi init gagal: {e}")
            return False

    @lru_cache(maxsize=10_000)
    def _cached_stem(self, word: str) -> str:
        """
        Stem dengan LRU cache — kata yang sama tidak diproses ulang.
        maxsize=10_000 menghandle vocabulary koran besar sekalipun.
        """
        try:
            return self._stemmer.stem(word)
        except Exception:
            return word