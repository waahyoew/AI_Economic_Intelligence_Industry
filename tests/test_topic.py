"""
Integration test — Topic Classification (Phase 4).

Ambil 20 artikel dari database, klasifikasi topik, tampilkan:
  title | topic | confidence

Output topic memakai slug API, contoh:
  {"topic": "monetary_policy", "confidence": 0.91}
  {"topic": "currency", "confidence": 0.95}

Jalankan:
  python -m tests.test_topic

Tanpa download model ~1.6 GB (keyword rules saja, cukup untuk integration test):
  set HF_ENABLE_ZERO_SHOT=false
  python -m tests.test_topic
"""

import asyncio
import json
import logging

from sqlalchemy import select

from app.database.connection import engine, get_db_session
from app.database.models import Article
from app.services.nlp.topic_classifier import TopicClassifier
from app.utils.text_utils import combine_title_content

ARTICLE_LIMIT = 20

# Contoh sanity check (sesuai target Phase 4)
_SANITY_SAMPLES = [
    "BI Rate naik",
    "rupiah melemah terhadap dolar",
]


def text_for_classification(article: Article) -> str:
    """
    Klasifikasi memakai teks mentah (title + content), bukan content_clean ter-stem.
    Keyword rules butuh bentuk kata asli, mis. 'rupiah melemah'.
    """
    return combine_title_content(article.title, article.content)


async def main():
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    print("=" * 80)
    print("PHASE 4 — TOPIC CLASSIFICATION TEST")
    print("=" * 80)

    # Integration test: keyword rules saja (tanpa unduh facebook/bart-large-mnli ~1.6 GB)
    classifier = TopicClassifier(enable_zero_shot=False)
    if classifier.is_zero_shot_loaded:
        print("Mode: keyword rules + zero-shot\n")
    else:
        print("Mode: keyword rules saja (zero-shot tidak dimuat)\n")

    print("Sanity check (contoh target):")
    for sample in _SANITY_SAMPLES:
        result = classifier.classify(sample)
        print(f"  {sample!r}")
        print(f"  → {json.dumps(result.to_dict())}  [{result.method}]\n")

    async with get_db_session() as session:
        result = await session.execute(
            select(Article).order_by(Article.id.desc()).limit(ARTICLE_LIMIT)
        )
        articles = list(result.scalars().all())

        if not articles:
            print("Tidak ada artikel di database. Jalankan test_ingestion terlebih dahulu.")
            return

        print(f"{'TITLE':<52} | {'TOPIC':<18} | {'CONF':>6} | METHOD")
        print("-" * 90)

        for article in articles:
            text = text_for_classification(article)
            topic_result = classifier.classify(text)

            title = (article.title or "")[:51]
            print(
                f"{title:<52} | {topic_result.topic:<18} | "
                f"{topic_result.confidence:>6.2f} | {topic_result.method}"
            )

    print("=" * 80)
    print(f"Total: {len(articles)} artikel")
    print("=" * 80)


async def _run():
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
