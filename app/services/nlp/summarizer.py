"""
summarizer.py — ringkasan otomatis artikel berita ekonomi Indonesia.

Pendekatan: Extractive Summarization berbasis TF-IDF sentence scoring.

Mengapa extractive (bukan abstractive)?
- Tidak butuh GPU atau model besar
- Kalimat asli lebih akurat untuk berita (tidak ada hallucination)
- Cukup baik untuk downstream task (RAG, display)
- Jauh lebih cepat: < 50ms per artikel

Algoritma:
1. Pisah teks menjadi kalimat
2. Tokenisasi + remove stopwords
3. Hitung TF-IDF per kalimat
4. Beri bobot ekstra untuk kalimat pertama (posisi) dan kalimat dengan angka ekonomi
5. Pilih top-k kalimat berdasarkan skor
6. Kembalikan dalam urutan asli (bukan urutan skor)
"""

import re
from collections import Counter
from math import log
from typing import List, Optional

from app.core.logger import get_logger
from app.services.preprocessing.tokenizer import Tokenizer
from app.utils.text_utils import split_into_sentences

logger = get_logger(__name__)

# Angka ekonomi yang meningkatkan skor kalimat
_RE_ECONOMIC_NUMBER = re.compile(
    r"\d[\d.,]*\s*(%|persen|basis poin|bps|triliun|miliar|juta|dolar|rupiah)",
    re.IGNORECASE,
)

# Frasa pembuka yang biasanya ada di paragraf penting
_IMPORTANT_PHRASES = [
    "bank indonesia", "bi rate", "pertumbuhan ekonomi", "inflasi",
    "pemerintah", "kementerian keuangan", "ojk", "bps merilis",
    "menteri", "gubernur bi", "presiden", "kebijakan",
]


class Summarizer:
    """
    Ringkasan artikel berita dengan extractive summarization.

    Penggunaan:
        summarizer = Summarizer()
        summary = summarizer.summarize(article_content, num_sentences=3)
    """

    def __init__(self):
        self._tokenizer = Tokenizer()

    def summarize(
        self,
        text: str,
        num_sentences: int = 3,
        max_chars: int = 600,
    ) -> str:
        """
        Buat ringkasan dari teks artikel.

        Args:
            text: Teks artikel (sudah di-clean)
            num_sentences: Jumlah kalimat target untuk ringkasan
            max_chars: Batas karakter maksimum output

        Returns:
            String ringkasan. Return string kosong jika input terlalu pendek.
        """
        if not text or not isinstance(text, str):
            return ""

        text = text.strip()

        # Teks pendek: return langsung tanpa summarize
        if len(text) <= max_chars:
            return text

        sentences = split_into_sentences(text)
        if len(sentences) <= num_sentences:
            # Sudah pendek, cukup join dan return
            return " ".join(sentences)[:max_chars]

        # Hitung skor per kalimat
        scores = self._score_sentences(sentences)

        # Pilih top-k kalimat berdasarkan skor, pertahankan urutan asli
        indexed_scores = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
        top_indices = sorted(idx for idx, _ in indexed_scores[:num_sentences])

        selected = [sentences[i] for i in top_indices]
        summary = " ".join(selected)

        # Potong jika masih terlalu panjang
        if len(summary) > max_chars:
            summary = self._smart_truncate(summary, max_chars)

        return summary

    def summarize_title_first(
        self,
        title: str,
        content: str,
        num_sentences: int = 2,
    ) -> str:
        """
        Ringkasan yang selalu dimulai dari judul.
        Cocok untuk preview card di dashboard.
        """
        if not content:
            return title

        body_summary = self.summarize(content, num_sentences=num_sentences, max_chars=400)
        if not body_summary or body_summary == content:
            return title

        return f"{title}. {body_summary}"

    # ── Private ───────────────────────────────────────────────────────────────

    def _score_sentences(self, sentences: List[str]) -> List[float]:
        """
        Hitung skor kepentingan setiap kalimat.

        Komponen skor:
        1. TF-IDF: kata unik dan informatif mendapat nilai tinggi
        2. Position bonus: kalimat awal artikel lebih penting
        3. Economic number bonus: kalimat dengan angka spesifik lebih penting
        4. Important phrase bonus: kalimat dengan frasa kunci lebih penting
        """
        n = len(sentences)
        if n == 0:
            return []

        # Tokenisasi semua kalimat
        tokenized = [
            self._tokenizer.tokenize(s, remove_stopwords=True, lowercase=True)
            for s in sentences
        ]

        # ── TF (term frequency per kalimat) ───────────────────────────────────
        tf_per_sentence = [Counter(tokens) for tokens in tokenized]

        # ── IDF (inverse document frequency) ─────────────────────────────────
        # "Dokumen" = kalimat dalam artikel ini
        all_terms: set = set()
        for tokens in tokenized:
            all_terms.update(tokens)

        idf: dict = {}
        for term in all_terms:
            df = sum(1 for tokens in tokenized if term in tokens)
            idf[term] = log((n + 1) / (df + 1)) + 1  # smoothed IDF

        # ── Hitung skor TF-IDF per kalimat ────────────────────────────────────
        tfidf_scores = []
        for i, (tokens, tf) in enumerate(zip(tokenized, tf_per_sentence)):
            if not tokens:
                tfidf_scores.append(0.0)
                continue
            score = sum(tf[term] * idf.get(term, 0) for term in tokens) / len(tokens)
            tfidf_scores.append(score)

        if not any(tfidf_scores):
            # Semua skor nol: fallback ke urutan posisi saja
            return [1.0 / (i + 1) for i in range(n)]

        # Normalisasi TF-IDF ke [0, 1]
        max_score = max(tfidf_scores)
        if max_score > 0:
            tfidf_scores = [s / max_score for s in tfidf_scores]

        # ── Bonus faktor ──────────────────────────────────────────────────────
        final_scores = []
        for i, (sentence, base_score) in enumerate(zip(sentences, tfidf_scores)):
            score = base_score

            # Position bonus: kalimat pertama dan kedua biasanya paling penting
            if i == 0:
                score += 0.3
            elif i == 1:
                score += 0.15
            elif i == n - 1:
                score += 0.05  # Kalimat terakhir kadang berisi kesimpulan

            # Economic number bonus
            if _RE_ECONOMIC_NUMBER.search(sentence):
                score += 0.2

            # Important phrase bonus
            sentence_lower = sentence.lower()
            for phrase in _IMPORTANT_PHRASES:
                if phrase in sentence_lower:
                    score += 0.1
                    break  # Hanya satu bonus per kalimat

            final_scores.append(score)

        return final_scores

    def _smart_truncate(self, text: str, max_chars: int) -> str:
        """Potong teks di batas kalimat terdekat."""
        if len(text) <= max_chars:
            return text

        truncated = text[:max_chars]
        # Cari titik terdekat sebelum batas
        last_period = max(
            truncated.rfind("."),
            truncated.rfind("!"),
            truncated.rfind("?"),
        )
        if last_period > max_chars // 2:
            return truncated[: last_period + 1]

        # Fallback: potong di spasi
        last_space = truncated.rfind(" ")
        if last_space > 0:
            return truncated[:last_space] + "..."
        return truncated + "..."