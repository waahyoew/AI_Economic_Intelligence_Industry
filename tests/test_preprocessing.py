"""
Integration test — Preprocessing Pipeline (Phase 3).

Flow:
  10 artikel dari database
  → cleaner → language_detector → tokenizer → stemmer
  → update content_clean (+ language)

Jalankan:
  python -m tests.test_preprocessing
"""

import asyncio
import logging

from sqlalchemy import select

from app.database.connection import engine, get_db_session
from app.database.models import Article
from app.services.preprocessing.cleaner import TextCleaner
from app.services.preprocessing.language_detector import LanguageDetector
from app.services.preprocessing.stemmer import Stemmer
from app.services.preprocessing.tokenizer import Tokenizer
from app.utils.text_utils import combine_title_content

ARTICLE_LIMIT = 10


def run_preprocessing_pipeline(
    raw_text: str,
    cleaner: TextCleaner,
    lang_detector: LanguageDetector,
    tokenizer: Tokenizer,
    stemmer: Stemmer,
) -> tuple[str, str]:
    """Jalankan cleaner → language → tokenize → stem. Return (language, content_clean)."""
    cleaned = cleaner.clean_for_nlp(raw_text)
    language = lang_detector.detect(cleaned)
    tokens = tokenizer.tokenize(cleaned, remove_stopwords=True, lowercase=True)
    stemmed = stemmer.stem_tokens(tokens)
    content_clean = " ".join(stemmed)
    return language, content_clean


async def main():
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    print("=" * 80)
    print("PHASE 3 — PREPROCESSING PIPELINE TEST")
    print("=" * 80)

    cleaner = TextCleaner()
    lang_detector = LanguageDetector()
    tokenizer = Tokenizer()
    stemmer = Stemmer()

    async with get_db_session() as session:
        result = await session.execute(
            select(Article).order_by(Article.id.desc()).limit(ARTICLE_LIMIT)
        )
        articles = list(result.scalars().all())

        if not articles:
            print("Tidak ada artikel di database. Jalankan test_ingestion terlebih dahulu.")
            return

        print(f"Memproses {len(articles)} artikel...\n")

        updated = 0
        for article in articles:
            raw_text = combine_title_content(article.title, article.content)
            language, content_clean = run_preprocessing_pipeline(
                raw_text, cleaner, lang_detector, tokenizer, stemmer
            )

            article.language = language
            article.content_clean = content_clean
            updated += 1
            preview = content_clean[:120] + ("..." if len(content_clean) > 120 else "")
            print(f"[{article.id}] {article.title[:60]}")
            print(f"     lang={language} | tokens≈{len(content_clean.split())} | preview: {preview}\n")

    print("=" * 80)
    print("PREPROCESSING SUMMARY")
    print("=" * 80)
    print(f"Updated content_clean : {updated}/{len(articles)}")
    print("=" * 80)


async def _run():
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
