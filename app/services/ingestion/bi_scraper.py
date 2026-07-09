"""
Bank Indonesia Scraper — ambil siaran pers dan publikasi dari bi.go.id.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.logger import get_logger
from app.utils.text_utils import clean_html
from app.utils.date_utils import parse_date

logger = get_logger(__name__)

BI_PRESS_RELEASE_URL = "https://www.bi.go.id/id/publikasi/siaran-pers/Pages/default.aspx"
BI_KPW_URL = "https://www.bi.go.id/id/publikasi/kebijakan-moneter/Pages/default.aspx"


class BiScraper:
    """Scrape siaran pers Bank Indonesia."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.SCRAPE_REQUEST_TIMEOUT,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "id-ID,id;q=0.9",
            },
            follow_redirects=True,
        )
        self.cutoff_date = datetime.now(timezone.utc) - timedelta(days=settings.SCRAPE_DAYS_BACK)

    async def fetch(self) -> List[Dict]:
        urls = [BI_PRESS_RELEASE_URL, BI_KPW_URL]
        tasks = [self._fetch_page(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_articles = []
        for result in results:
            if not isinstance(result, Exception):
                all_articles.extend(result)

        logger.info(f"BiScraper: {len(all_articles)} artikel")
        return all_articles

    async def _fetch_page(self, url: str) -> List[Dict]:
        articles = []
        try:
            response = await self.client.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # BI uses SharePoint — find article list items
            items = soup.select(".ms-listviewtable tr, .searchResult, article, .content-list li")
            if not items:
                # Fallback: find links in main content
                items = soup.select("div.mainContent a[href*='/siaran-pers/'], div.mainContent a[href*='/kebijakan-']")

            for item in items[:20]:  # max 20 per halaman
                article = self._parse_item(item, url)
                if article:
                    articles.append(article)

        except Exception as e:
            logger.error(f"BiScraper gagal fetch {url}: {e}")

        return articles

    def _parse_item(self, item, base_url: str) -> Optional[Dict]:
        try:
            # Cari link
            link = item if item.name == "a" else item.find("a")
            if not link:
                return None

            href = link.get("href", "")
            if not href:
                return None

            # Buat absolute URL
            if href.startswith("/"):
                url = "https://www.bi.go.id" + href
            elif href.startswith("http"):
                url = href
            else:
                return None

            title = clean_html(link.get_text()).strip()
            if not title or len(title) < 10:
                return None

            # Cari tanggal di sekitar item
            date_text = ""
            parent = item.parent
            if parent:
                date_elem = parent.find(class_=lambda c: c and "date" in c.lower()) if parent else None
                if date_elem:
                    date_text = date_elem.get_text()

            published = parse_date(date_text) if date_text else None

            return {
                "title": title[:500],
                "content": title,  # akan di-enrich saat full fetch
                "source": "Bank Indonesia",
                "url": url,
                "author": "Bank Indonesia",
                "language": "id",
                "credibility_score": 1.0,
                "published_date": published,
            }
        except Exception as e:
            logger.debug(f"BiScraper parse error: {e}")
            return None

    async def close(self):
        await self.client.aclose()