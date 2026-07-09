"""
cleaner.py — pembersih teks utama untuk pipeline NLP.

Bertanggung jawab mengubah raw article content menjadi teks bersih
yang siap diproses oleh tokenizer, stemmer, dan model NLP.

Dua mode output:
- clean_for_nlp()  : teks bersih untuk model (lowercase, no noise)
- clean_for_display(): teks rapi untuk tampilan user (preserve case)
"""

import re
from dataclasses import dataclass
from typing import Optional

from app.core.logger import get_logger
from app.utils.text_utils import (
    clean_html,
    normalize_unicode,
    normalize_punctuation,
    normalize_whitespace,
    remove_emails,
    remove_html_entities,
    remove_media_noise,
    remove_non_printable,
    remove_phone_numbers,
    remove_urls,
)

logger = get_logger(__name__)

# Pola angka dengan satuan ekonomi — pertahankan tapi normalisasi
_RE_CURRENCY = re.compile(r"(Rp\.?\s*|USD\s*|IDR\s*)(\d[\d.,]*)", re.IGNORECASE)
_RE_PERCENT = re.compile(r"(\d[\d.,]*)\s*(%|persen)", re.IGNORECASE)

# Karakter yang bukan huruf, angka, spasi, atau tanda baca dasar
_RE_SPECIAL_CHARS = re.compile(r"[^\w\s.,!?;:()\-\"'/\n]", re.UNICODE)

# Singkatan umum ekonomi Indonesia yang harus dipertahankan
ECONOMIC_ABBREVIATIONS = {
    "bi rate", "ppn", "pph", "bumn", "umkm", "ihsg", "gdp", "pdb",
    "apbn", "apbd", "fdi", "cpo", "kpr", "ojk", "lps", "bi", "bps",
    "kur", "skk migas", "bkpm",
}


@dataclass
class CleanedText:
    """Hasil cleaning dengan metadata."""
    original_length: int
    cleaned_length: int
    for_nlp: str        # lowercase, minimal tanda baca — untuk model
    for_display: str    # preserve case, tetap terbaca — untuk UI


class TextCleaner:
    """
    Pipeline pembersih teks artikel berita ekonomi Indonesia.

    Penggunaan:
        cleaner = TextCleaner()
        result = cleaner.clean(raw_text)
        nlp_input  = result.for_nlp
        display    = result.for_display
    """

    def clean(self, raw_text: str) -> CleanedText:
        """Jalankan pipeline cleaning lengkap."""
        if not raw_text or not isinstance(raw_text, str):
            return CleanedText(0, 0, "", "")

        original_length = len(raw_text)

        # Tahap 1: Normalisasi encoding dan karakter
        text = normalize_unicode(raw_text)
        text = remove_non_printable(text)
        text = remove_html_entities(text)

        # Tahap 2: Strip HTML jika masih ada
        if "<" in text and ">" in text:
            text = clean_html(text)

        # Tahap 3: Hapus noise konten media
        text = remove_media_noise(text)
        text = remove_urls(text)
        text = remove_emails(text)
        text = remove_phone_numbers(text)

        # Tahap 4: Normalisasi tipografi
        text = normalize_punctuation(text)
        text = normalize_whitespace(text)

        # Simpan versi display (preserve case, terbaca)
        for_display = text

        # Tahap 5: Versi NLP (lowercase, hapus karakter khusus)
        for_nlp = self._prepare_for_nlp(text)

        return CleanedText(
            original_length=original_length,
            cleaned_length=len(for_display),
            for_nlp=for_nlp,
            for_display=for_display,
        )

    def clean_for_nlp(self, raw_text: str) -> str:
        """Shortcut: return hanya versi NLP."""
        return self.clean(raw_text).for_nlp

    def clean_for_display(self, raw_text: str) -> str:
        """Shortcut: return hanya versi display."""
        return self.clean(raw_text).for_display

    # ── Private ───────────────────────────────────────────────────────────────

    def _prepare_for_nlp(self, text: str) -> str:
        """Konversi ke lowercase dan bersihkan untuk model NLP."""
        text = text.lower()

        # Normalisasi angka mata uang (pertahankan tapi standarisasi)
        text = _RE_CURRENCY.sub(lambda m: f"{m.group(1).strip()} {m.group(2)}", text)
        text = _RE_PERCENT.sub(lambda m: f"{m.group(1)} persen", text)

        # Hapus karakter khusus yang tidak relevan
        text = _RE_SPECIAL_CHARS.sub(" ", text)
        text = normalize_whitespace(text)

        return text

    def extract_lead_paragraph(self, text: str, max_chars: int = 500) -> str:
        """
        Ekstrak paragraf pertama sebagai lead/intro artikel.
        Berguna untuk preview dan summary cepat.
        """
        cleaned = self.clean_for_display(text)
        paragraphs = [p.strip() for p in cleaned.split("\n") if len(p.strip()) > 50]
        if not paragraphs:
            return cleaned[:max_chars]

        lead = paragraphs[0]
        if len(lead) <= max_chars:
            return lead

        # Potong di batas kalimat
        truncated = lead[:max_chars]
        last_period = truncated.rfind(".")
        if last_period > max_chars // 2:
            return truncated[: last_period + 1]
        return truncated + "..."