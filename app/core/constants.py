"""
Konstanta aplikasi: daftar topik ekonomi, industri, label sentimen,
query scraping, dan mapping metadata.
"""

from enum import Enum
from typing import Dict, List


# ── Economic Topics ───────────────────────────────────────────────────────────
class EconomicTopic(str, Enum):
    MONETARY_POLICY = "kebijakan_moneter"
    INFLATION = "inflasi"
    EXCHANGE_RATE = "nilai_tukar"
    GDP_GROWTH = "pertumbuhan_ekonomi"
    CAPITAL_MARKET = "pasar_modal"
    FISCAL = "fiskal"
    TRADE = "perdagangan"
    EMPLOYMENT = "ketenagakerjaan"
    PROPERTY = "properti"
    COMMODITY = "komoditas"
    GEOPOLITICS = "geopolitik"
    UNKNOWN = "unknown"


# ── Industries ────────────────────────────────────────────────────────────────
class Industry(str, Enum):
    BANKING = "banking"
    INSURANCE = "insurance"
    ASSET_MANAGEMENT = "asset_management"
    SECURITIES = "securities"
    FINTECH = "fintech"
    MULTIFINANCE = "multifinance"
    MANUFACTURING = "manufacturing"
    FMCG = "fmcg"
    CONSUMER_GOODS = "consumer_goods"
    TECHNOLOGY = "technology"
    CONSULTING = "consulting"
    ACCOUNTING_AUDIT = "accounting_audit"
    MINING = "mining"
    OIL_GAS_ENERGY = "oil_gas_energy"
    CONSTRUCTION = "construction"
    TELECOMMUNICATIONS = "telecommunications"
    TRANSPORTATION_LOGISTICS = "transportation_logistics"
    AVIATION = "aviation"
    RETAIL_ECOMMERCE = "retail_ecommerce"
    HEALTHCARE = "healthcare"
    PHARMACEUTICAL = "pharmaceutical"
    AGRICULTURE = "agriculture"
    FOOD_BEVERAGE = "food_beverage"
    EDUCATION = "education"
    GOVERNMENT = "government"
    REAL_ESTATE = "real_estate"
    MEDIA_ENTERTAINMENT = "media_entertainment"
    HOSPITALITY_TOURISM = "hospitality_tourism"
    LEGAL_SERVICES = "legal_services"
    HUMAN_RESOURCES = "human_resources"


# ── Sentiment Labels ──────────────────────────────────────────────────────────
class SentimentLabel(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class ImpactLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MIXED = "mixed"


# ── Topic Display Names (Bahasa Indonesia) ────────────────────────────────────
# Slug API / JSON (Phase 4 output) — internal ID tetap dipakai impact_rules & DB
TOPIC_SLUG: Dict[str, str] = {
    "kebijakan_moneter": "monetary_policy",
    "inflasi": "inflation",
    "nilai_tukar": "currency",
    "pertumbuhan_ekonomi": "gdp_growth",
    "pasar_modal": "capital_market",
    "fiskal": "fiscal",
    "perdagangan": "trade",
    "ketenagakerjaan": "employment",
    "properti": "property",
    "komoditas": "commodity",
    "geopolitik": "geopolitics",
    "unknown": "unknown",
}


def topic_to_slug(topic: str) -> str:
    """Map internal topic ID (kebijakan_moneter) ke slug API (monetary_policy)."""
    key = topic.value if hasattr(topic, "value") else str(topic)
    return TOPIC_SLUG.get(key, key)


TOPIC_DISPLAY_NAMES: Dict[str, str] = {
    "kebijakan_moneter": "Kebijakan Moneter",
    "inflasi": "Inflasi",
    "nilai_tukar": "Nilai Tukar Rupiah",
    "pertumbuhan_ekonomi": "Pertumbuhan Ekonomi (GDP)",
    "pasar_modal": "Pasar Modal (IHSG)",
    "fiskal": "Fiskal & APBN",
    "perdagangan": "Perdagangan Ekspor-Impor",
    "ketenagakerjaan": "Ketenagakerjaan & Investasi",
    "properti": "Properti & Kredit",
    "komoditas": "Komoditas",
    "geopolitik": "Geopolitik Global",
    "unknown": "Umum",
}

# ── Industry Display Names ────────────────────────────────────────────────────
INDUSTRY_DISPLAY_NAMES: Dict[str, str] = {
    "banking": "Perbankan",
    "insurance": "Asuransi",
    "asset_management": "Manajemen Aset",
    "securities": "Sekuritas",
    "fintech": "Fintech",
    "multifinance": "Multifinance",
    "manufacturing": "Manufaktur",
    "fmcg": "FMCG",
    "consumer_goods": "Barang Konsumsi",
    "technology": "Teknologi",
    "consulting": "Konsultan",
    "accounting_audit": "Akuntan & Audit",
    "mining": "Pertambangan",
    "oil_gas_energy": "Minyak, Gas & Energi",
    "construction": "Konstruksi & Infrastruktur",
    "telecommunications": "Telekomunikasi",
    "transportation_logistics": "Transportasi & Logistik",
    "aviation": "Penerbangan & Bandara",
    "retail_ecommerce": "Retail & E-Commerce",
    "healthcare": "Layanan Kesehatan",
    "pharmaceutical": "Farmasi",
    "agriculture": "Pertanian & Perkebunan",
    "food_beverage": "Makanan & Minuman",
    "education": "Pendidikan",
    "government": "Pemerintah",
    "real_estate": "Properti & Real Estate",
    "media_entertainment": "Media & Hiburan",
    "hospitality_tourism": "Perhotelan & Pariwisata",
    "legal_services": "Layanan Hukum",
    "human_resources": "Sumber Daya Manusia",
}

# ── Zero-Shot Topic Candidate Labels ─────────────────────────────────────────
ZERO_SHOT_CANDIDATE_LABELS: List[str] = [
    "kebijakan moneter bank sentral suku bunga",
    "inflasi harga pangan kenaikan harga",
    "nilai tukar rupiah dolar kurs mata uang",
    "pertumbuhan ekonomi GDP resesi",
    "pasar modal IHSG saham investasi",
    "fiskal APBN defisit anggaran pajak",
    "perdagangan ekspor impor neraca",
    "ketenagakerjaan PHK pengangguran upah",
    "properti kredit KPR perumahan",
    "komoditas batu bara nikel CPO emas minyak",
    "geopolitik perang konflik tarif global",
]

ZERO_SHOT_TO_TOPIC_MAP: Dict[int, str] = {
    0: "kebijakan_moneter",
    1: "inflasi",
    2: "nilai_tukar",
    3: "pertumbuhan_ekonomi",
    4: "pasar_modal",
    5: "fiskal",
    6: "perdagangan",
    7: "ketenagakerjaan",
    8: "properti",
    9: "komoditas",
    10: "geopolitik",
}

# ── Google News Search Queries ────────────────────────────────────────────────
GOOGLE_NEWS_QUERIES: List[str] = [
    "BI Rate suku bunga Bank Indonesia",
    "inflasi Indonesia harga pangan",
    "rupiah melemah menguat kurs dollar",
    "GDP pertumbuhan ekonomi Indonesia",
    "IHSG saham investor asing",
    "APBN defisit utang pemerintah Indonesia",
    "ekspor impor perdagangan Indonesia",
    "PHK pengangguran upah minimum investasi FDI Indonesia",
    "KPR kredit properti perumahan Indonesia",
    "batu bara nikel CPO emas minyak komoditas Indonesia",
    "geopolitik tarif Amerika China krisis global",
]

# ── RSS Feed URLs ─────────────────────────────────────────────────────────────
RSS_FEEDS: List[Dict[str, str]] = [
    {"name": "Kontan", "url": "https://www.kontan.co.id/rss/ekonomi.rss", "category": "ekonomi"},
    {"name": "Bisnis.com", "url": "https://ekonomi.bisnis.com/feed", "category": "ekonomi"},
    {"name": "CNBC Indonesia", "url": "https://www.cnbcindonesia.com/market/rss", "category": "market"},
    {"name": "Investor Daily", "url": "https://investor.id/feed", "category": "investasi"},
    {"name": "Kompas Ekonomi", "url": "https://money.kompas.com/rss/ekonomi.xml", "category": "ekonomi"},
    {"name": "Tempo Bisnis", "url": "https://bisnis.tempo.co/rss", "category": "bisnis"},
    {"name": "Republika Ekonomi", "url": "https://www.republika.co.id/rss/ekonomi", "category": "ekonomi"},
]

# ── News Source Credibility Score (0-1) ──────────────────────────────────────
SOURCE_CREDIBILITY: Dict[str, float] = {
    "bi.go.id": 1.0,
    "bps.go.id": 1.0,
    "ojk.go.id": 1.0,
    "kemenkeu.go.id": 1.0,
    "kontan.co.id": 0.9,
    "bisnis.com": 0.9,
    "cnbcindonesia.com": 0.85,
    "investor.id": 0.85,
    "kompas.com": 0.85,
    "tempo.co": 0.8,
    "republika.co.id": 0.8,
    "google.com": 0.7,
    "default": 0.6,
}

# ── Pagination ────────────────────────────────────────────────────────────────
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# ── Cache TTL (seconds) ───────────────────────────────────────────────────────
CACHE_TTL_SHORT = 300       # 5 menit
CACHE_TTL_MEDIUM = 1800     # 30 menit
CACHE_TTL_LONG = 86400      # 24 jam