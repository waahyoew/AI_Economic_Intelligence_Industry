"""
keyword_extractor.py — ekstraksi kata kunci dari artikel berita ekonomi Indonesia.

Pendekatan hybrid:
1. YAKE (Yet Another Keyword Extractor): unsupervised, language-agnostic,
   bekerja sangat baik untuk Bahasa Indonesia tanpa training. Prioritas utama.
2. TF-IDF custom: fallback jika YAKE tidak tersedia. Memanfaatkan
   preprocessing pipeline yang sudah ada.

Output: List keyword yang sudah diranking dan di-deduplicate,
format yang konsisten di semua artikel.
"""

import re
from collections import Counter
from math import log
from typing import List, Optional, Tuple

from app.core.logger import get_logger
from app.services.preprocessing.stemmer import Stemmer
from app.services.preprocessing.tokenizer import INDONESIAN_STOPWORDS, Tokenizer

logger = get_logger(__name__)

# Kata kunci ekonomi penting yang harus selalu dipertahankan jika muncul
ECONOMIC_PRIORITY_TERMS = {
    "bi rate", "suku bunga", "inflasi", "deflasi", "rupiah", "dolar",
    "ihsg", "gdp", "pdb", "apbn", "defisit", "surplus", "ekspor", "impor",
    "phk", "pengangguran", "investasi", "fdi", "kpr", "kredit",
    "batu bara", "nikel", "cpo", "emas", "minyak", "komoditas",
    "bank indonesia", "ojk", "bps", "kemenkeu",
    "inflasi naik", "inflasi turun", "rupiah melemah", "rupiah menguat",
    "bi rate naik", "bi rate turun",
}

# Pola untuk n-gram ekonomi (frasa 2-3 kata yang bermakna)
_RE_BIGRAM_SEPARATOR = re.compile(r"\s+")


class KeywordExtractor:
    """
    Ekstraksi kata kunci dari artikel berita ekonomi Indonesia.

    Penggunaan:
        extractor = KeywordExtractor()
        keywords = extractor.extract("BI Rate naik 25 basis poin...")
        # → ["bi rate", "suku bunga", "bank indonesia", "kebijakan moneter"]
    """

    DEFAULT_MAX_KEYWORDS = 10
    MIN_KEYWORD_LENGTH = 3
    MIN_KEYWORD_FREQ = 1

    def __init__(self):
        self._tokenizer = Tokenizer()
        self._stemmer = Stemmer()
        self._yake_available = self._check_yake()

    def extract(
        self,
        text: str,
        max_keywords: int = DEFAULT_MAX_KEYWORDS,
        include_bigrams: bool = True,
    ) -> List[str]:
        """
        Ekstrak keyword dari teks.

        Args:
            text: Teks artikel yang sudah di-clean
            max_keywords: Jumlah keyword maksimum
            include_bigrams: Sertakan frasa 2 kata

        Returns:
            List keyword yang sudah diranking, paling relevan di awal
        """
        if not text or not isinstance(text, str) or len(text.strip()) < 20:
            return []

        # Coba YAKE terlebih dahulu (lebih akurat)
        if self._yake_available:
            yake_keywords = self._extract_yake(text, max_keywords)
            if yake_keywords:
                # Tambahkan priority terms yang muncul di teks tapi mungkin
                # tidak terdeteksi YAKE
                priority = self._find_priority_terms(text)
                merged = self._merge_keywords(yake_keywords, priority, max_keywords)
                return merged

        # Fallback ke TF-IDF custom
        return self._extract_tfidf(text, max_keywords, include_bigrams)

    def extract_for_search(self, text: str) -> List[str]:
        """
        Ekstrak keyword yang dioptimalkan untuk search/retrieval.
        Return kata sudah di-stem (lebih baik untuk matching).
        """
        keywords = self.extract(text, max_keywords=15)
        stemmed = [self._stemmer.stem(kw) for kw in keywords]
        # Deduplicate setelah stemming
        seen = set()
        result = []
        for kw in stemmed:
            if kw not in seen and len(kw) >= self.MIN_KEYWORD_LENGTH:
                seen.add(kw)
                result.append(kw)
        return result

    # ── Private ───────────────────────────────────────────────────────────────

    def _extract_yake(self, text: str, max_keywords: int) -> List[str]:
        """Ekstrak keyword dengan YAKE."""
        try:
            import yake
            # YAKE parameters untuk Bahasa Indonesia
            kw_extractor = yake.KeywordExtractor(
                lan="id",
                n=2,              # max n-gram size (bigram)
                dedupLim=0.7,     # deduplication threshold
                dedupFunc="seqm", # sequence matching
                windowsSize=2,
                top=max_keywords * 2,  # ambil lebih banyak, nanti difilter
            )
            keywords_with_scores = kw_extractor.extract_keywords(text)

            # YAKE: skor LEBIH RENDAH = LEBIH RELEVAN (berbeda dari konvensi biasa)
            keywords = [
                kw.lower().strip()
                for kw, score in sorted(keywords_with_scores, key=lambda x: x[1])
                if self._is_valid_keyword(kw)
            ]
            return keywords[:max_keywords]

        except Exception as e:
            logger.debug(f"YAKE extraction error: {e}")
            return []

    def _extract_tfidf(
        self,
        text: str,
        max_keywords: int,
        include_bigrams: bool,
    ) -> List[str]:
        """Fallback TF-IDF keyword extraction."""
        tokens = self._tokenizer.tokenize(
            text, remove_stopwords=True, lowercase=True, remove_digits=False
        )

        if not tokens:
            return []

        # Unigram frequencies
        freq = Counter(tokens)

        # Bigrams (opsional)
        if include_bigrams:
            bigrams = [
                f"{tokens[i]} {tokens[i+1]}"
                for i in range(len(tokens) - 1)
                if (
                    tokens[i] not in INDONESIAN_STOPWORDS
                    and tokens[i + 1] not in INDONESIAN_STOPWORDS
                    and len(tokens[i]) >= 3
                    and len(tokens[i + 1]) >= 3
                )
            ]
            bigram_freq = Counter(bigrams)
            # Bigram dengan frekuensi > 1 masuk kandidat
            for bg, count in bigram_freq.items():
                if count > 1:
                    freq[bg] = count * 1.5  # bigram sedikit lebih dihargai

        # Filter keyword valid
        candidates = {
            term: score
            for term, score in freq.items()
            if self._is_valid_keyword(term) and freq[term] >= self.MIN_KEYWORD_FREQ
        }

        # Priority terms dapat bonus skor
        priority = self._find_priority_terms(text)
        for pt in priority:
            if pt in candidates:
                candidates[pt] *= 1.5
            elif self._is_valid_keyword(pt):
                candidates[pt] = 2.0  # Tambahkan meski frekuensi rendah

        # Rank dan return top-k
        ranked = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
        return [term for term, _ in ranked[:max_keywords]]

    def _find_priority_terms(self, text: str) -> List[str]:
        """Cari economic priority terms yang muncul di teks."""
        text_lower = text.lower()
        return [term for term in ECONOMIC_PRIORITY_TERMS if term in text_lower]

    def _merge_keywords(
        self,
        primary: List[str],
        secondary: List[str],
        max_total: int,
    ) -> List[str]:
        """Gabungkan dua list keyword tanpa duplikat, primary diutamakan."""
        seen = set()
        result = []

        for kw in primary:
            kw_clean = kw.lower().strip()
            if kw_clean not in seen:
                seen.add(kw_clean)
                result.append(kw_clean)

        for kw in secondary:
            kw_clean = kw.lower().strip()
            if kw_clean not in seen and len(result) < max_total:
                seen.add(kw_clean)
                result.append(kw_clean)

        return result[:max_total]

    def _is_valid_keyword(self, keyword: str) -> bool:
        """Validasi apakah string layak dijadikan keyword."""
        if not keyword or not isinstance(keyword, str):
            return False

        kw = keyword.strip().lower()

        # Panjang minimum
        if len(kw) < self.MIN_KEYWORD_LENGTH:
            return False

        # Jangan hanya angka
        if re.match(r"^\d+$", kw):
            return False

        # Jangan stopword murni (single word stopword)
        if kw in INDONESIAN_STOPWORDS:
            return False

        # Harus mengandung minimal satu huruf
        if not re.search(r"[a-zA-Z]", kw):
            return False

        return True

    def _check_yake(self) -> bool:
        """Cek apakah YAKE tersedia."""
        try:
            import yake  # noqa: F401
            return True
        except ImportError:
            logger.info(
                "yake tidak terinstal. Menggunakan TF-IDF fallback. "
                "Install: pip install yake"
            )
            return False