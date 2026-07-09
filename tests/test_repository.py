from app.database.connection import AsyncSessionLocal
from app.repositories.article_repository import ArticleRepository
import asyncio

async def test():
    async with AsyncSessionLocal() as session:
        repo = ArticleRepository(session)

        article = await repo.create({
            "title": "TEST BI Rate",
            "content": "Bank Indonesia menurunkan suku bunga.",
            "source": "TEST",
            "url": "https://test.com"
        })

        await session.commit()

        print(article.id)

asyncio.run(test())