import asyncio

from app.database.connection import AsyncSessionLocal
from app.repositories.article_repository import ArticleRepository
from app.services.ingestion.google_news_scraper import GoogleNewsScraper


async def main():
    print("=" * 80)
    print("STARTING INGESTION TEST")
    print("=" * 80)

    # Step 1: Fetch news from Google RSS
    async with GoogleNewsScraper() as scraper:
        articles = await scraper.fetch()

    print(f"Fetched {len(articles)} articles")

    if not articles:
        print("No articles found")
        return

    # Step 2: Save articles to database
    async with AsyncSessionLocal() as session:
        repo = ArticleRepository(session)

        inserted = 0
        skipped = 0
        failed = 0

        for article in articles:

            try:
                # Skip duplicate URL
                if await repo.exists_by_url(article["url"]):
                    skipped += 1
                    continue

                await repo.create(article)

                inserted += 1

                if inserted % 10 == 0:
                    print(f"Inserted: {inserted}")

            except Exception as e:
                failed += 1
                print(
                    f"[ERROR] {article.get('title', 'Unknown Title')}"
                )
                print(e)

        await session.commit()

    print("=" * 80)
    print("INGESTION SUMMARY")
    print("=" * 80)
    print(f"Fetched  : {len(articles)}")
    print(f"Inserted : {inserted}")
    print(f"Skipped  : {skipped}")
    print(f"Failed   : {failed}")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())