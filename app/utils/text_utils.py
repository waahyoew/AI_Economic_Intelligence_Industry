"""
text_utils.py — fungsi utilitas pemrosesan teks.

Dipakai oleh scraper (clean_html) dan preprocessing pipeline (normalize_*).
Semua fungsi murni (pure functions), tidak ada state, mudah di-test.
"""

import re
import unicodedata
from typing import List

from bs4 import BeautifulSoup


# ── Pola regex yang di-compile sekali untuk performa ─────────────────────────

_RE_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_RE_EMAIL = re.compile(r"\S+@\S+\.\S+")
_RE_PHONE = re.compile(r"(\+62|62|0)[\s\-]?\d{2,4}[\s\-]?\d{3,4}[\s\-]?\d{3,4}")
_RE_MULTI_SPACE = re.compile(r" {2,}")
_RE_MULTI_NEWLINE = re.compile(r"\n{3,}")
_RE_PUNCT_REPEAT = re.compile(r"([!?.]){3,}")
_RE_NON_PRINTABLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_RE_HTML_ENTITY = re.compile(r"&[a-zA-Z]+;|&#\d+;|&#x[0-9a-fA-F]+;")

# Karakter khusus media Indonesia yang sering muncul di scraping
_RE_MEDIA_NOISE = re.compile(
    r"(Baca juga|Baca Juga|BACA JUGA|Lihat juga|Foto:|Infografis:|"
    r"Artikel ini telah tayang|Sumber:|Reporter:|Editor:)[^\n]*",
    re.IGNORECASE,
)


def clean_html(raw: str) -> str:
    """
    Strip semua HTML tag dan kembalikan plain text bersih.
    Handles nested tags, scripts, styles, dan HTML entities.
    """
    if not raw or not isinstance(raw, str):
        return ""

    # Parse dengan BeautifulSoup — lebih robust dari regex untuk HTML
    soup = BeautifulSoup(raw, "html.parser")

    # Hapus script, style, nav, footer — tidak punya informasi konten
    for tag in soup(["script", "style", "nav", "footer", "iframe", "noscript", "aside"]):
        tag.decompose()

    text = soup.get_text(separator=" ")
    return normalize_whitespace(text)


def normalize_whitespace(text: str) -> str:
    """Normalisasi whitespace: tab → spasi, multi-spasi → satu spasi, strip."""
    if not text:
        return ""
    text = text.replace("\t", " ").replace("\r", "\n")
    text = _RE_MULTI_SPACE.sub(" ", text)
    text = _RE_MULTI_NEWLINE.sub("\n\n", text)
    return text.strip()


def remove_urls(text: str) -> str:
    """Hapus semua URL dari teks."""
    return _RE_URL.sub(" ", text).strip()


def remove_emails(text: str) -> str:
    """Hapus alamat email dari teks."""
    return _RE_EMAIL.sub(" ", text).strip()


def remove_phone_numbers(text: str) -> str:
    """Hapus nomor telepon format Indonesia dari teks."""
    return _RE_PHONE.sub(" ", text).strip()


def remove_non_printable(text: str) -> str:
    """Hapus karakter non-printable yang sering muncul dari scraping."""
    return _RE_NON_PRINTABLE.sub("", text)


def remove_html_entities(text: str) -> str:
    """Hapus HTML entities yang tidak ter-decode (fallback setelah BeautifulSoup)."""
    return _RE_HTML_ENTITY.sub(" ", text)


def remove_media_noise(text: str) -> str:
    """Hapus noise khas media online Indonesia (Baca juga, Foto:, Reporter:, dll)."""
    return _RE_MEDIA_NOISE.sub("", text)


def normalize_unicode(text: str) -> str:
    """
    Normalisasi karakter Unicode ke bentuk NFC.
    Menangani karakter dari copy-paste Word/PDF yang sering menghasilkan
    karakter berbeda secara visual tapi beda encoding.
    """
    return unicodedata.normalize("NFC", text)


def normalize_punctuation(text: str) -> str:
    """
    Normalisasi tanda baca berulang dan karakter tipografi.
    Contoh: "!!!" → "!", "..." → ".", '"' / '"' → '"'
    """
    # Quotation marks tipografi → ASCII
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    # Dash tipografi → hyphen
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    # Tanda baca berulang
    text = _RE_PUNCT_REPEAT.sub(r"\1", text)
    return text


def truncate_text(text: str, max_chars: int = 512, suffix: str = "...") -> str:
    """Potong teks di batas kata terdekat, tambahkan suffix jika terpotong."""
    if len(text) <= max_chars:
        return text
    truncated = text[: max_chars - len(suffix)]
    last_space = truncated.rfind(" ")
    if last_space > max_chars // 2:
        truncated = truncated[:last_space]
    return truncated + suffix


def split_into_sentences(text: str) -> List[str]:
    """
    Pisah teks menjadi kalimat-kalimat.
    Pakai pendekatan heuristik sederhana yang bekerja baik untuk
    Bahasa Indonesia tanpa butuh model berat.
    """
    # Pisah di titik, tanda tanya, tanda seru diikuti spasi + huruf kapital
    pattern = re.compile(r"(?<=[.!?])\s+(?=[A-Z\u00C0-\u024F])")
    sentences = pattern.split(text)
    # Filter kalimat terlalu pendek (< 10 karakter)
    return [s.strip() for s in sentences if len(s.strip()) >= 10]


def combine_title_content(title: str, content: str) -> str:
    """
    Gabungkan judul + konten tanpa duplikasi.
    Feed RSS/Google News sering mengulang judul di ringkasan/content.
    """
    title = (title or "").strip()
    content = (content or "").strip()
    if not content:
        return title
    if not title:
        return content
    if title.lower() in content.lower():
        return content
    return f"{title} {content}"


def count_words(text: str) -> int:
    """Hitung jumlah kata dalam teks."""
    return len(text.split())


def is_mostly_indonesian(text: str) -> bool:
    """
    Heuristik cepat: cek apakah teks kemungkinan besar Bahasa Indonesia
    berdasarkan kata fungsi yang sangat umum.
    Berguna sebagai pre-filter sebelum langdetect yang lebih berat.
    """
    id_function_words = {
        "dan", "yang", "di", "ke", "dari", "ini", "itu", "dengan",
        "untuk", "pada", "adalah", "dalam", "tidak", "akan", "telah",
        "oleh", "juga", "sudah", "atau", "serta", "bahwa",
    }
    words = text.lower().split()
    if not words:
        return False
    id_count = sum(1 for w in words if w in id_function_words)
    return (id_count / len(words)) > 0.05  # > 5% adalah kata fungsi Indonesia