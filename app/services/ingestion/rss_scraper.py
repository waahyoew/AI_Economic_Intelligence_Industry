"""
RSS Scraper — ambil berita dari media ekonomi Indonesia via RSS feed.
Menggunakan feedparser + BeautifulSoup untuk content extraction.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from urllib.parse import urlparse

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.constants import RSS_FEEDS, SOURCE_CREDIBILITY
from app.core.logger import get_logger
from app.utils.text_utils import clean_html
from app.utils.date_utils import parse_date

logger = get_logger(__name__)


class RssScraper:
    """Scrape dari daftar RSS feed media ekonomi Indonesia."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.SCRAPE_REQUEST_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0 EconomicIntelligenceBot/1.0"},
            follow_redirects=True,
        )
        self.cutoff_date = datetime.now(timezone.utc) - timedelta(days=settings.SCRAPE_DAYS_BACK)

    async def fetch(self) -> List[Dict]:
        """Fetch dari semua RSS feed secara concurrent."""
        tasks = [self._fetch_feed(feed) for feed in RSS_FEEDS]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_articles = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"RSS feed {RSS_FEEDS[i]['name']} error: {result}")
            else:
                all_articles.extend(result)

        logger.info(f"RssScraper: {len(all_articles)} artikel dari {len(RSS_FEEDS)} feed")
        return all_articles

    async def _fetch_feed(self, feed_config: Dict) -> List[Dict]:
        """Fetch dan parse satu RSS feed."""
        articles = []
        try:
            response = await self.client.get(feed_config["url"])
            response.raise_for_status()

            feed = feedparser.parse(response.text)
            for entry in feed.entries:
                article = self._parse_entry(entry, feed_config)
                if article:
                    articles.append(article)

            logger.debug(f"{feed_config['name']}: {len(articles)} artikel")
        except Exception as e:
            logger.error(f"Gagal fetch {feed_config['name']}: {e}")

        return articles

    def _parse_entry(self, entry, feed_config: Dict) -> Optional[Dict]:
        try:
            url = entry.get("link", "").strip()
            if not url:
                return None

            published = parse_date(
                entry.get("published", "") or entry.get("updated", "")
            )
            if published and published < self.cutoff_date:
                return None

            title = clean_html(entry.get("title", "")).strip()
            if not title or len(title) < 10:
                return None

            # Ambil konten dari berbagai field RSS
            content = ""
            if hasattr(entry, "content") and entry.content:
                content = clean_html(entry.content[0].get("value", ""))
            elif entry.get("summary"):
                content = clean_html(entry.get("summary", ""))
            elif entry.get("description"):
                content = clean_html(entry.get("description", ""))

            if not content:
                content = title

            source = feed_config["name"]
            domain = urlparse(url).netloc.replace("www.", "")
            credibility = SOURCE_CREDIBILITY.get(domain, SOURCE_CREDIBILITY["default"])

            return {
                "title": title[:500],
                "content": content[:65000],
                "source": source,
                "url": url,
                "author": entry.get("author", feed_config["name"]),
                "language": "id",
                "credibility_score": credibility,
                "published_date": published,
                "category": feed_config.get("category", "ekonomi"),
            }
        except Exception as e:
            logger.debug(f"Gagal parse RSS entry: {e}")
            return None

    async def close(self):
        await self.client.aclose()