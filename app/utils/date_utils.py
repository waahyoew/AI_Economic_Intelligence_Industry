"""
date_utils.py — parsing tanggal dari berbagai format yang ditemui di scraping.

Media Indonesia menggunakan format tanggal yang sangat beragam:
- ISO 8601: "2024-01-15T10:30:00+07:00"
- RFC 2822 (RSS): "Mon, 15 Jan 2024 10:30:00 +0700"
- Bahasa Indonesia: "15 Januari 2024", "Senin, 15 Januari 2024 10:30 WIB"
- Relatif: "2 jam lalu", "kemarin"
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

# Zona waktu WIB (UTC+7) — default untuk media Indonesia
WIB = timezone(timedelta(hours=7))

# Nama bulan Bahasa Indonesia → angka
_BULAN_ID = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4,
    "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
    # Singkatan
    "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "mei": 5, "jun": 6, "jul": 7, "agt": 8, "agst": 8,
    "sep": 9, "sept": 9, "okt": 10, "nov": 11, "des": 12,
}

# Format strptime standar untuk dicoba secara berurutan
_STRPTIME_FORMATS = [
    "%Y-%m-%dT%H:%M:%S%z",          # ISO 8601 dengan timezone
    "%Y-%m-%dT%H:%M:%S",            # ISO 8601 tanpa timezone
    "%Y-%m-%d %H:%M:%S",            # MySQL datetime
    "%Y-%m-%d",                      # ISO date saja
    "%a, %d %b %Y %H:%M:%S %z",     # RFC 2822 (RSS)
    "%a, %d %b %Y %H:%M:%S GMT",    # RFC 2822 GMT
    "%d/%m/%Y %H:%M",               # DD/MM/YYYY HH:MM
    "%d/%m/%Y",                      # DD/MM/YYYY
    "%d-%m-%Y",                      # DD-MM-YYYY
    "%B %d, %Y",                     # English long: January 15, 2024
    "%b %d, %Y",                     # English short: Jan 15, 2024
]

# Regex untuk format tanggal Bahasa Indonesia
# Contoh: "15 Januari 2024", "Senin, 15 Januari 2024", "15 Jan 2024 10:30 WIB"
_RE_ID_DATE = re.compile(
    r"(\d{1,2})\s+([a-zA-Z]+)\s+(\d{4})"
    r"(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?",
    re.IGNORECASE,
)

# Regex untuk waktu relatif Indonesia
_RE_RELATIVE = re.compile(
    r"(\d+)\s*(menit|jam|hari|minggu|bulan)\s*(lalu|yang lalu)?",
    re.IGNORECASE,
)


def parse_date(date_str: str) -> Optional[datetime]:
    """
    Parse string tanggal dari berbagai format ke datetime UTC-aware.

    Urutan percobaan:
    1. Format strptime standar (ISO, RFC 2822, dll)
    2. Format tanggal Bahasa Indonesia ("15 Januari 2024")
    3. Waktu relatif ("2 jam lalu")
    4. Return None jika semua gagal
    """
    if not date_str or not isinstance(date_str, str):
        return None

    date_str = date_str.strip()
    if not date_str:
        return None

    # ── 1. Coba format strptime standar ──────────────────────────────────────
    for fmt in _STRPTIME_FORMATS:
        try:
            dt = datetime.strptime(date_str, fmt)
            return _ensure_utc(dt)
        except ValueError:
            continue

    # ── 2. Format Bahasa Indonesia ────────────────────────────────────────────
    parsed_id = _parse_indonesian_date(date_str)
    if parsed_id:
        return parsed_id

    # ── 3. Waktu relatif ──────────────────────────────────────────────────────
    parsed_rel = _parse_relative(date_str)
    if parsed_rel:
        return parsed_rel

    return None


def _parse_indonesian_date(date_str: str) -> Optional[datetime]:
    """Parse tanggal format Bahasa Indonesia."""
    match = _RE_ID_DATE.search(date_str)
    if not match:
        return None

    day_str, month_str, year_str, hour_str, min_str, sec_str = match.groups()

    month_num = _BULAN_ID.get(month_str.lower())
    if not month_num:
        return None

    try:
        hour = int(hour_str) if hour_str else 0
        minute = int(min_str) if min_str else 0
        second = int(sec_str) if sec_str else 0

        dt = datetime(
            year=int(year_str),
            month=month_num,
            day=int(day_str),
            hour=hour,
            minute=minute,
            second=second,
            tzinfo=WIB,
        )
        return _ensure_utc(dt)
    except (ValueError, OverflowError):
        return None


def _parse_relative(date_str: str) -> Optional[datetime]:
    """Parse waktu relatif: '2 jam lalu', '3 hari lalu', dll."""
    match = _RE_RELATIVE.search(date_str.lower())
    if not match:
        return None

    amount = int(match.group(1))
    unit = match.group(2).lower()
    now = datetime.now(tz=timezone.utc)

    delta_map = {
        "menit": timedelta(minutes=amount),
        "jam": timedelta(hours=amount),
        "hari": timedelta(days=amount),
        "minggu": timedelta(weeks=amount),
        "bulan": timedelta(days=amount * 30),
    }
    delta = delta_map.get(unit)
    return (now - delta) if delta else None


def _ensure_utc(dt: datetime) -> datetime:
    """Pastikan datetime adalah UTC-aware. Naive datetime diasumsikan WIB."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=WIB)
    return dt.astimezone(timezone.utc)


def format_wib(dt: datetime) -> str:
    """Format datetime ke string WIB yang mudah dibaca."""
    if dt.tzinfo:
        dt_wib = dt.astimezone(WIB)
    else:
        dt_wib = dt
    return dt_wib.strftime("%d %B %Y, %H:%M WIB")


def days_ago(n: int) -> datetime:
    """Return datetime N hari yang lalu dalam UTC."""
    return datetime.now(tz=timezone.utc) - timedelta(days=n)


def is_recent(dt: Optional[datetime], days: int = 2) -> bool:
    """Cek apakah datetime masih dalam rentang N hari terakhir."""
    if not dt:
        return False
    cutoff = days_ago(days)
    dt_utc = _ensure_utc(dt) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return dt_utc >= cutoff