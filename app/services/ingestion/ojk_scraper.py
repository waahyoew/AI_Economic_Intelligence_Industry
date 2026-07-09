"""
Otoritas Jasa Keuangan (OJK) Scraper — ambil siaran pers dan publikasi dari ojk.go.id.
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

OJK_PRESS_RELEASE_URL = "https://www.ojk.go.id/id/berita-dan-kegiatan/siaran-pers/default.aspx"
OJK_INFO_URL = "https://www.ojk.go.id/id/berita-dan-kegiatan/info-terkini/default.aspx"

class OjkScraper:
    """Scrape siaran pers dan info terkini OJK."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.SCRAPE_REQUEST_TIMEOUT,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
                "Accept-Language": "id-ID,id;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            },
            follow_redirects=True,
            verify=False, # OJK sites sometimes have cert issues
        )
        self.cutoff_date = datetime.now(timezone.utc) - timedelta(days=settings.SCRAPE_DAYS_BACK)

    async def fetch(self) -> List[Dict]:
        urls = [OJK_PRESS_RELEASE_URL, OJK_INFO_URL]
        tasks = [self._fetch_page(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_articles = []
        for result in results:
            if not isinstance(result, Exception):
                all_articles.extend(result)
            else:
                logger.error(f"OjkScraper fetch error: {result}")

        logger.info(f"OjkScraper: {len(all_articles)} artikel berhasil didapatkan")
        return all_articles

    async def _fetch_page(self, url: str) -> List[Dict]:
        articles = []
        try:
            response = await self.client.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # OJK uses SharePoint similar to BI
            # Target row table list, article cards, or specific content containers
            items = soup.select(".ms-listviewtable tr, .searchResult, article, .content-list li, .card-item")
            if not items:
                # Fallback: look for generic links within main content blocks
                items = soup.select("div.mainContent a[href*='/siaran-pers/'], div.mainContent a[href*='/info-terkini/']")

            # Limit to the most recent items to avoid parsing whole archives unnecessarily
            for item in items[:20]:
                article = self._parse_item(item, url)
                if article:
                    articles.append(article)

        except httpx.HTTPError as e:
            logger.error(f"OjkScraper gagal HTTP fetch {url}: {e}")
        except Exception as e:
            logger.error(f"OjkScraper gagal fetch {url}: {e}", exc_info=True)

        return articles

    def _parse_item(self, item, base_url: str) -> Optional[Dict]:
        try:
            # Find the primary link within the container
            link = item if item.name == "a" else item.find("a")
            if not link:
                return None

            href = link.get("href", "")
            if not href or href == "#":
                return None

            # Construct absolute URL
            if href.startswith("/"):
                url = "https://www.ojk.go.id" + href
            elif href.startswith("http"):
                url = href
            else:
                return None

            title = clean_html(link.get_text()).strip()
            if not title or len(title) < 10:
                # Sometimes the text is inside a specific span or div
                title_elem = link.find(class_=lambda c: c and "title" in c.lower())
                if title_elem:
                    title = clean_html(title_elem.get_text()).strip()
                if not title or len(title) < 10:
                    return None

            # Locate date text nearby
            date_text = ""
            # OJK date might be in a preceding/succeeding span, or a table cell
            date_elem = item.find(class_=lambda c: c and "date" in c.lower())
            if date_elem:
                date_text = date_elem.get_text()
            else:
                # Fallback checking parent
                parent = item.parent
                if parent:
                    date_elem = parent.find(class_=lambda c: c and "date" in c.lower())
                    if date_elem:
                        date_text = date_elem.get_text()

            published = parse_date(date_text) if date_text else None

            # Skip if older than cutoff and we could parse it
            if published and published < self.cutoff_date:
                 return None

            return {
                "title": title[:500],
                "content": title,  # Typically content requires a separate fetch, defaulting to title snippet
                "source": "Otoritas Jasa Keuangan",
                "url": url,
                "author": "OJK",
                "language": "id",
                "credibility_score": 1.0, # Official institutional source
                "published_date": published,
            }
        except Exception as e:
            logger.debug(f"OjkScraper parse error: {e}")
            return None

    async def close(self):
        await self.client.aclose()
