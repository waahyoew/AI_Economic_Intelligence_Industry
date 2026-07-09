"""
tokenizer.py — tokenisasi teks Bahasa Indonesia.

Menggunakan NLTK untuk word tokenization dan sentence tokenization.
Menyertakan stopword removal dengan daftar stopword Indonesia yang komprehensif.

NLTK data didownload sekali saat pertama kali dipakai (lazy init).
"""

import re
from functools import cached_property
from typing import List, Optional, Set

from app.core.logger import get_logger

logger = get_logger(__name__)

# ── Stopwords Bahasa Indonesia ────────────────────────────────────────────────
# Daftar komprehensif termasuk kata fungsi, konjungsi, preposisi.
# Sengaja didefinisikan di sini (tidak bergantung file eksternal) agar
# modul tetap self-contained.
INDONESIAN_STOPWORDS: Set[str] = {
    # Kata ganti
    "saya", "aku", "kamu", "anda", "dia", "mereka", "kita", "kami",
    "ini", "itu", "tersebut", "sini", "situ", "sana",
    # Konjungsi
    "dan", "atau", "tetapi", "namun", "tapi", "melainkan", "sedangkan",
    "serta", "bahwa", "agar", "supaya", "sehingga", "karena", "sebab",
    "meski", "meskipun", "walaupun", "jika", "bila", "apabila", "ketika",
    "saat", "setelah", "sebelum", "sejak", "sampai", "hingga",
    # Preposisi
    "di", "ke", "dari", "pada", "dalam", "untuk", "dengan", "oleh",
    "tentang", "mengenai", "terhadap", "antara", "bagi", "kepada",
    "melalui", "berdasarkan", "menurut",
    # Kata kerja bantu
    "adalah", "merupakan", "ialah", "yakni", "yaitu",
    "akan", "sudah", "telah", "sedang", "masih", "belum",
    "dapat", "bisa", "boleh", "harus", "perlu", "wajib",
    "ingin", "mau", "hendak",
    # Kata keterangan
    "tidak", "bukan", "jangan", "belum",
    "sangat", "lebih", "paling", "cukup", "agak",
    "juga", "pun", "lagi", "lalu", "kemudian", "lagi",
    "hampir", "selalu", "sering", "jarang", "kadang",
    # Kata tanya
    "apa", "siapa", "dimana", "mengapa", "kenapa", "bagaimana",
    "kapan", "berapa", "mana",
    # Partikel
    "yang", "pun", "lah", "kah",
    # Kata umum lain
    "hal", "cara", "waktu", "saat", "kali", "tempat", "sebuah",
    "suatu", "beberapa", "semua", "setiap", "masing", "antara",
    "jelas", "nyata", "khusus", "umum", "seperti", "sebagai",
    "misalnya", "contoh", "salah", "satu", "dua", "tiga",
    "pertama", "kedua", "ketiga", "terakhir", "berbagai",
    # Afiks yang sering muncul sendiri setelah tokenisasi salah
    "me", "di", "ke", "pe", "ber", "ter", "se",
}

# Karakter yang bukan konstituen kata valid
_RE_NON_WORD = re.compile(r"[^\w]", re.UNICODE)
_RE_DIGIT_ONLY = re.compile(r"^\d+$")


class Tokenizer:
    """
    Tokenizer Bahasa Indonesia berbasis NLTK.

    Fitur:
    - Word tokenization dengan NLTK punkt
    - Sentence tokenization
    - Stopword removal (opsional)
    - Filter token terlalu pendek atau hanya angka

    Penggunaan:
        tokenizer = Tokenizer()
        tokens = tokenizer.tokenize("Bank Indonesia menaikkan BI Rate")
        # → ["bank", "indonesia", "menaikkan", "bi", "rate"]
    """

    MIN_TOKEN_LENGTH = 2   # Token lebih pendek dari ini akan dibuang
    MAX_TOKEN_LENGTH = 50  # Kata valid jarang > 50 karakter

    def __init__(self):
        self._nltk_ready = False
        self._ensure_nltk()

    def tokenize(
        self,
        text: str,
        remove_stopwords: bool = True,
        lowercase: bool = True,
        remove_digits: bool = False,
    ) -> List[str]:
        """
        Tokenisasi teks menjadi list kata.

        Args:
            text: Teks input (sudah di-clean)
            remove_stopwords: Hapus stopwords Indonesia
            lowercase: Ubah ke lowercase
            remove_digits: Hapus token yang hanya angka

        Returns:
            List token yang sudah difilter
        """
        if not text or not isinstance(text, str):
            return []

        # Lowercase sebelum tokenisasi jika diminta
        working_text = text.lower() if lowercase else text

        # Tokenisasi dengan NLTK atau fallback sederhana
        tokens = self._word_tokenize(working_text)

        # Filter dan bersihkan token
        result = []
        for token in tokens:
            token = token.strip()

            # Panjang minimum/maksimum
            if len(token) < self.MIN_TOKEN_LENGTH:
                continue
            if len(token) > self.MAX_TOKEN_LENGTH:
                continue

            # Hapus token yang hanya angka (opsional)
            if remove_digits and _RE_DIGIT_ONLY.match(token):
                continue

            # Stopword removal
            if remove_stopwords and token in INDONESIAN_STOPWORDS:
                continue

            result.append(token)

        return result

    def tokenize_sentences(self, text: str) -> List[str]:
        """
        Pisah teks menjadi kalimat-kalimat.

        Returns:
            List kalimat, masing-masing sudah di-strip
        """
        if not text or not isinstance(text, str):
            return []

        sentences = self._sent_tokenize(text)
        return [s.strip() for s in sentences if len(s.strip()) > 15]

    def tokenize_for_embedding(self, text: str, max_length: int = 512) -> str:
        """
        Tokenisasi ringan untuk persiapan embedding.
        Return string bersih (bukan list) yang sudah ditruncate.
        Stopwords TIDAK dihapus karena model embedding butuh konteks penuh.
        """
        if not text:
            return ""
        # Hanya normalisasi whitespace dan truncate
        cleaned = " ".join(text.split())
        return cleaned[:max_length]

    @cached_property
    def stopwords(self) -> Set[str]:
        """Akses stopword set."""
        return INDONESIAN_STOPWORDS.copy()

    # ── Private ───────────────────────────────────────────────────────────────

    def _word_tokenize(self, text: str) -> List[str]:
        """Word tokenize dengan NLTK, fallback ke split sederhana."""
        if self._nltk_ready:
            try:
                from nltk.tokenize import word_tokenize
                return word_tokenize(text, language="indonesian", preserve_line=True)
            except Exception:
                pass

        # Fallback: pisah di spasi dan tanda baca
        return re.findall(r"\b\w+\b", text, re.UNICODE)

    def _sent_tokenize(self, text: str) -> List[str]:
        """Sentence tokenize dengan NLTK, fallback ke split sederhana."""
        if self._nltk_ready:
            try:
                from nltk.tokenize import sent_tokenize
                return sent_tokenize(text, language="indonesian")
            except Exception:
                pass

        # Fallback: pisah di titik/tanda tanya/seru diikuti spasi
        return re.split(r"(?<=[.!?])\s+", text)

    def _ensure_nltk(self):
        """Download NLTK data yang diperlukan jika belum ada."""
        try:
            import nltk
            required_packages = [
                ("tokenizers/punkt", "punkt"),
                ("tokenizers/punkt_tab", "punkt_tab"),
            ]
            for resource_path, package_name in required_packages:
                try:
                    nltk.data.find(resource_path)
                except LookupError:
                    logger.info(f"Download NLTK data: {package_name}")
                    nltk.download(package_name, quiet=True)

            self._nltk_ready = True

        except ImportError:
            logger.warning(
                "NLTK tidak terinstal. Menggunakan tokenizer sederhana. "
                "Install: pip install nltk"
            )
        except Exception as e:
            logger.warning(f"NLTK setup gagal: {e}. Menggunakan fallback.")