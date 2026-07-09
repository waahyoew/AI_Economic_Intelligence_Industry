"""
article_filter.py — Deduplikasi, penilaian kualitas, dan seleksi artikel terbaik.

Alur kerja:
  1. Kelompokkan artikel yang memiliki judul mirip (similarity >= threshold).
  2. Dari setiap kelompok duplikat, ambil hanya SATU artikel terbaik berdasarkan
     skor gabungan (kredibilitas sumber + kelengkapan konten + kebaruan).
  3. Dari artikel unik hasil deduplikasi, pilih top-N dengan keberagaman topik.

Desain sadar:
  - Tidak menggunakan vektor embedding agar tetap ringan (zero extra model).
  - Similarity dihitung via token-based Jaccard pada kata-kata judul.
  - Skor seleksi ditentukan oleh tiga faktor terukur, bukan heuristik acak.
  - Union-Find (disjoint set) digunakan untuk pengelompokan duplikat secara
    efisien: O(n * alpha(n)) vs O(n^2) jika naif.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from app.core.constants import SOURCE_CREDIBILITY, EconomicTopic
from app.core.logger import get_logger
from app.services.nlp.topic_classifier import TopicClassifier, TopicResult

logger = get_logger(__name__)

# Judul dengan similaritas >= nilai ini dianggap duplikat
DUPLICATE_SIMILARITY_THRESHOLD = 0.55

# Minimum panjang konten agar artikel dianggap informatif
MIN_CONTENT_LENGTH = 80

# Jumlah artikel terbaik yang dipilih ke pipeline analisis
DEFAULT_MAX_ARTICLES = 10


@dataclass
class ScoredArticle:
    """Artikel mentah yang sudah diberi skor dan topik praklasifikasi."""
    data: Dict                   # raw dict dari scraper
    quality_score: float = 0.0  # gabungan kredibilitas + konten + kebaruan
    topic: str = "unknown"       # hasil praklasifikasi


class _UnionFind:
    """
    Union-Find sederhana untuk pengelompokan duplikat.
    Efisien O(n·α(n)) untuk n artikel.
    """
    def __init__(self, size: int):
        self._parent = list(range(size))
        self._rank = [0] * size

    def find(self, x: int) -> int:
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]  # path compression
            x = self._parent[x]
        return x

    def union(self, x: int, y: int) -> None:
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return
        if self._rank[rx] < self._rank[ry]:
            rx, ry = ry, rx
        self._parent[ry] = rx
        if self._rank[rx] == self._rank[ry]:
            self._rank[rx] += 1

    def groups(self, size: int) -> Dict[int, List[int]]:
        """Return {root: [indices]} untuk semua kelompok."""
        result: Dict[int, List[int]] = {}
        for i in range(size):
            root = self.find(i)
            result.setdefault(root, []).append(i)
        return result


class ArticleFilter:
    """
    Deduplikasi dan seleksi artikel terbaik dari hasil scraping.

    Penggunaan:
        af = ArticleFilter()
        best = af.filter(raw_articles, max_articles=10)
        # → List[Dict] artikel terpilih, siap masuk pipeline NLP
    """

    def __init__(self):
        # Gunakan TopicClassifier ringan (keyword-only, tanpa zero-shot)
        # untuk praklasifikasi topik guna memastikan keberagaman.
        self._topic_classifier = TopicClassifier(enable_zero_shot=False)

    # ── Public API ─────────────────────────────────────────────────────────────

    def filter(
        self,
        articles: List[Dict],
        max_articles: int = DEFAULT_MAX_ARTICLES,
    ) -> List[Dict]:
        """
        Filter utama: deduplikasi → pilih terbaik → seleksi topik beragam.

        Args:
            articles: Daftar artikel mentah dari seluruh scraper.
            max_articles: Jumlah maksimum artikel yang dikembalikan.

        Returns:
            List artikel terpilih, diurutkan terbaru → terlama.
        """
        if not articles:
            return []

        # 1. Hapus yang terlalu pendek / tidak relevan
        valid = self._prefilter(articles)
        logger.info(f"ArticleFilter: {len(articles)} masuk → {len(valid)} lolos prefilter")

        if not valid:
            return []

        # 2. Beri skor kualitas dan praklasifikasi topik
        scored = self._score_and_classify(valid)

        # 3. Deduplikasi: kelompokkan judul mirip, ambil satu terbaik tiap grup
        unique = self._deduplicate(scored)
        logger.info(f"ArticleFilter: {len(scored)} artikel → {len(unique)} unik setelah deduplikasi")

        # 4. Pilih top-N dengan keberagaman topik
        selected = self._select_diverse(unique, max_articles)
        logger.info(f"ArticleFilter: {len(selected)} artikel terpilih (max={max_articles})")

        # 5. Urutkan terbaru → terlama
        selected.sort(
            key=lambda a: a.data.get("published_date") or datetime.min,
            reverse=True,
        )

        return [a.data for a in selected]

    # ── Private Steps ──────────────────────────────────────────────────────────

    def _prefilter(self, articles: List[Dict]) -> List[Dict]:
        """Buang artikel yang jelas tidak memenuhi syarat minimum."""
        result = []
        for art in articles:
            title = (art.get("title") or "").strip()
            content = (art.get("content") or "").strip()

            if len(title) < 10:
                continue
            if len(content) < MIN_CONTENT_LENGTH and len(title) < 30:
                continue

            result.append(art)
        return result

    def _score_and_classify(self, articles: List[Dict]) -> List[ScoredArticle]:
        """Beri skor kualitas dan klasifikasikan topik tiap artikel."""
        scored = []
        now = datetime.now(timezone.utc)

        for art in articles:
            quality = self._compute_quality_score(art, now)
            topic_result = self._topic_classifier.classify(
                f"{art.get('title', '')} {art.get('content', '')[:500]}"
            )
            scored.append(ScoredArticle(
                data=art,
                quality_score=quality,
                topic=topic_result.label,
            ))

        return scored

    def _compute_quality_score(self, art: Dict, now: datetime) -> float:
        """
        Hitung skor kualitas artikel (0.0–1.0) dari tiga komponen:
        - Kredibilitas sumber  (bobot 0.5)
        - Kelengkapan konten   (bobot 0.3)
        - Kebaruan berita      (bobot 0.2)
        """
        # Komponen 1: Kredibilitas sumber
        source = art.get("source", "")
        credibility = art.get("credibility_score") or self._lookup_credibility(source)

        # Komponen 2: Kelengkapan konten (normalized ke 0-1 dengan max 3000 karakter)
        content_len = len((art.get("content") or "").strip())
        content_score = min(content_len / 3000, 1.0)

        # Komponen 3: Kebaruan (decay eksponensial — 30 hari lalu → ~0.0)
        published = art.get("published_date")
        if published and isinstance(published, datetime):
            age_days = max((now - published).total_seconds() / 86400, 0)
            recency_score = max(1.0 - (age_days / 30), 0.0)
        else:
            recency_score = 0.5  # tidak diketahui, netral

        score = (
            credibility  * 0.5 +
            content_score * 0.3 +
            recency_score * 0.2
        )
        return round(score, 4)

    def _lookup_credibility(self, source: str) -> float:
        """Lookup kredibilitas berdasarkan nama/domain sumber."""
        source_lower = source.lower()
        for domain, score in SOURCE_CREDIBILITY.items():
            if domain in source_lower:
                return score
        return SOURCE_CREDIBILITY.get("default", 0.6)

    def _deduplicate(self, scored: List[ScoredArticle]) -> List[ScoredArticle]:
        """
        Kelompokkan artikel yang judulnya mirip menggunakan Union-Find.
        Dari setiap kelompok, ambil satu artikel dengan quality_score tertinggi.
        """
        n = len(scored)
        if n == 0:
            return []

        tokens_list = [_tokenize_title(a.data.get("title", "")) for a in scored]
        uf = _UnionFind(n)

        for i in range(n):
            for j in range(i + 1, n):
                sim = _jaccard_similarity(tokens_list[i], tokens_list[j])
                if sim >= DUPLICATE_SIMILARITY_THRESHOLD:
                    uf.union(i, j)

        unique: List[ScoredArticle] = []
        for group_indices in uf.groups(n).values():
            # Pilih yang paling tinggi quality_score dari grup ini
            best = max((scored[i] for i in group_indices), key=lambda a: a.quality_score)
            unique.append(best)

        return unique

    def _select_diverse(
        self,
        scored: List[ScoredArticle],
        max_articles: int,
    ) -> List[ScoredArticle]:
        """
        Pilih top-N artikel dengan memastikan keberagaman topik.

        Strategi:
        1. Kelompokkan per topik.
        2. Round-robin: setiap putaran, ambil artikel terbaik dari topik
           yang belum mencapai kuota, dimulai dari topik dengan skor tertinggi.
        3. Hentikan saat total == max_articles.
        """
        if len(scored) <= max_articles:
            return scored

        # Kelompokkan dan urutkan dalam tiap kelompok
        by_topic: Dict[str, List[ScoredArticle]] = {}
        for art in scored:
            by_topic.setdefault(art.topic, []).append(art)

        for topic_articles in by_topic.values():
            topic_articles.sort(key=lambda a: a.quality_score, reverse=True)

        # Urutkan topik berdasarkan skor tertinggi artikel pertamanya (trending first)
        sorted_topics = sorted(
            by_topic.keys(),
            key=lambda t: by_topic[t][0].quality_score,
            reverse=True,
        )

        selected: List[ScoredArticle] = []
        # Indeks pointer per topik
        pointers: Dict[str, int] = {t: 0 for t in sorted_topics}

        while len(selected) < max_articles:
            added_this_round = False
            for topic in sorted_topics:
                if len(selected) >= max_articles:
                    break
                idx = pointers[topic]
                topic_list = by_topic[topic]
                if idx < len(topic_list):
                    selected.append(topic_list[idx])
                    pointers[topic] += 1
                    added_this_round = True
            if not added_this_round:
                break  # Semua topik sudah habis

        return selected


# ── Utility Functions ─────────────────────────────────────────────────────────

def _tokenize_title(title: str) -> Set[str]:
    """
    Tokenisasi judul menjadi set kata-kata alfanumerik kecil.
    Hapus stopword pendek (≤ 2 karakter) untuk mengurangi noise.
    """
    words = re.findall(r"[a-z0-9]+", title.lower())
    return {w for w in words if len(w) > 2}


def _jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    """Hitung Jaccard similarity antara dua set token."""
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union
