"""
Google News Scraper — ambil berita ekonomi Indonesia via Google News RSS.
Menggunakan feedparser + newspaper3k untuk full article extraction.
"""

import asyncio
import re
from typing import Dict, List, Optional
from urllib.parse import quote_plus

import feedparser
import httpx

from app.core.config import settings
from app.core.constants import GOOGLE_NEWS_QUERIES, SOURCE_CREDIBILITY
from app.core.logger import get_logger
from app.utils.text_utils import clean_html
from app.utils.date_utils import days_ago, parse_date

logger = get_logger(__name__)

GOOGLE_NEWS_RSS_BASE = "https://news.google.com/rss/search?q={query}&hl=id&gl=ID&ceid=ID:id"


class GoogleNewsScraper:
    """Scrape berita ekonomi Indonesia dari Google News RSS feed."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.SCRAPE_REQUEST_TIMEOUT,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; EconomicIntelligenceBot/1.0; "
                    "+https://github.com/economic-intelligence)"
                )
            },
            follow_redirects=True,
        )
        self.cutoff_date = days_ago(settings.SCRAPE_DAYS_BACK)

    async def fetch(self) -> List[Dict]:
        """Fetch artikel dari semua query Google News."""
        all_articles = []
        seen_urls = set()

        for query in GOOGLE_NEWS_QUERIES:
            try:
                articles = await self._fetch_query(query)
                for article in articles:
                    if article["url"] not in seen_urls:
                        seen_urls.add(article["url"])
                        all_articles.append(article)
                await asyncio.sleep(settings.SCRAPE_DELAY_SECONDS)
            except Exception as e:
                logger.error(f"GoogleNews query '{query}' gagal: {e}")

        logger.info(f"GoogleNewsScraper: {len(all_articles)} artikel unik")
        return all_articles

    async def _fetch_query(self, query: str) -> List[Dict]:
        """Fetch RSS untuk satu query."""
        url = GOOGLE_NEWS_RSS_BASE.format(query=quote_plus(query))
        articles = []

        for attempt in range(settings.SCRAPE_MAX_RETRIES):
            try:
                response = await self.client.get(url)
                response.raise_for_status()

                feed = feedparser.parse(response.text)
                for entry in feed.entries:
                    article = await self._parse_entry(entry, query)
                    if article:
                        articles.append(article)

                return articles

            except Exception as e:
                if attempt == settings.SCRAPE_MAX_RETRIES - 1:
                    raise
                logger.warning(f"Retry {attempt + 1} untuk query '{query}': {e}")
                await asyncio.sleep(2 ** attempt)

        return articles

    async def _parse_entry(self, entry, query: str) -> Optional[Dict]:
        """Parse satu RSS entry."""
        try:
            url = self._extract_real_url(entry.get("link", ""))
            if not url:
                return None

            published = parse_date(entry.get("published", ""))
            if published and published < self.cutoff_date:
                return None

            title = clean_html(entry.get("title", "")).strip()
            if not title or len(title) < 10:
                return None

            # Summary dari RSS (bisa HTML)
            summary = clean_html(entry.get("summary", ""))

            # Coba ambil full content (opsional, bisa lambat)
            content = summary  # fallback ke summary
            # full_content = await self._fetch_full_content(url)  # aktifkan jika perlu

            source = self._extract_source(entry)
            credibility = self._get_credibility(source)

            return {
                "title": title[:500],
                "content": content[:65000],
                "source": source,
                "url": url,
                "author": entry.get("author", ""),
                "language": "id",
                "credibility_score": credibility,
                "published_date": published,
                "query": query,
            }
        except Exception as e:
            logger.debug(f"Gagal parse entry: {e}")
            return None

    def _extract_real_url(self, google_url: str) -> str:
        """Ekstrak URL asli dari redirect Google News."""
        match = re.search(r"url=([^&]+)", google_url)
        if match:
            from urllib.parse import unquote
            return unquote(match.group(1))
        return google_url

    def _extract_source(self, entry) -> str:
        """Ekstrak nama sumber dari RSS entry."""
        if hasattr(entry, "source") and entry.source.get("title"):
            return entry.source["title"]
        link = entry.get("link", "")
        if link:
            from urllib.parse import urlparse
            return urlparse(link).netloc.replace("www.", "")
        return "google_news"

    def _get_credibility(self, source: str) -> float:
        for domain, score in SOURCE_CREDIBILITY.items():
            if domain in source:
                return score
        return SOURCE_CREDIBILITY["default"]

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()

if __name__ == "__main__":
    async def main():
        async with GoogleNewsScraper() as scraper:
            articles = await scraper.fetch()

            print(f"Total: {len(articles)}")

            if articles:
                print(articles[0])

    asyncio.run(main())