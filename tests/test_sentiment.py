"""
Integration test — Sentiment Analysis (Phase 5).

Sanity check + 20 artikel dari database (tanpa simpan DB).

Jalankan:
  python -m tests.test_sentiment
"""

import asyncio
import json
import logging

from sqlalchemy import select

from app.database.connection import engine, get_db_session
from app.database.models import Article
from app.services.nlp.sentiment_analyzer import SentimentAnalyzer
from app.utils.text_utils import combine_title_content

ARTICLE_LIMIT = 20

_SANITY_SAMPLES = [
    ("inflasi turun", "positive"),
    ("Gelombang PHK meningkat", "negative"),
    ("rupiah menguat terhadap dolar", "positive"),
    ("inflasi naik dan harga pangan melonjak", "negative"),
]


async def main():
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    print("=" * 80)
    print("PHASE 5 — SENTIMENT ANALYSIS TEST")
    print("=" * 80)

    analyzer = SentimentAnalyzer(enable_model=False)
    mode = "model HuggingFace" if analyzer.is_model_loaded else "keyword rules (tanpa download model)"
    print(f"Mode: {mode}\n")

    print("Sanity check (contoh target):")
    passed = 0
    for text, expected in _SANITY_SAMPLES:
        result = analyzer.analyze(text)
        ok = result.label == expected
        passed += int(ok)
        status = "OK" if ok else "FAIL"
        print(f"  [{status}] {text!r}")
        print(f"        → {json.dumps(result.to_dict())}  (expected: {expected}) [{result.method}]\n")
    print(f"Sanity: {passed}/{len(_SANITY_SAMPLES)} sesuai harapan\n")

    async with get_db_session() as session:
        result = await session.execute(
            select(Article).order_by(Article.id.desc()).limit(ARTICLE_LIMIT)
        )
        articles = list(result.scalars().all())

        if not articles:
            print("Tidak ada artikel di database. Jalankan test_ingestion terlebih dahulu.")
            return

        print(f"{'TITLE':<52} | {'SENTIMENT':<10} | {'CONF':>6} | METHOD")
        print("-" * 85)

        for article in articles:
            text = combine_title_content(article.title, article.content)
            sent = analyzer.analyze(text)
            title = (article.title or "")[:51]
            print(
                f"{title:<52} | {sent.label:<10} | {sent.score:>6.2f} | {sent.method}"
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
