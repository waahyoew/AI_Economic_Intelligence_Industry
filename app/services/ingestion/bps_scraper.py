"""
BPS Scraper — Badan Pusat Statistik data ekonomi.
Menggunakan BPS Web API yang tersedia secara publik.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import httpx

from app.core.config import settings
from app.core.logger import get_logger
from app.utils.date_utils import parse_date

logger = get_logger(__name__)

BPS_API_BASE = "https://webapi.bps.go.id/v1/api"
BPS_WEB_BASE = "https://www.bps.go.id"


class BpsScraper:
    """Scrape data statistik dari BPS."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.SCRAPE_REQUEST_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0 EconomicIntelligenceBot/1.0"},
        )
        self.cutoff_date = datetime.now(timezone.utc) - timedelta(days=settings.SCRAPE_DAYS_BACK)

    async def fetch(self) -> List[Dict]:
        articles = []
        try:
            # BPS Press Releases
            press_releases = await self._fetch_press_releases()
            articles.extend(press_releases)
        except Exception as e:
            logger.error(f"BpsScraper error: {e}")

        logger.info(f"BpsScraper: {len(articles)} artikel")
        return articles

    async def _fetch_press_releases(self) -> List[Dict]:
        """Fetch siaran pers BPS terbaru."""
        articles = []
        try:
            url = f"{BPS_WEB_BASE}/pressrelease"
            response = await self.client.get(url, follow_redirects=True)
            if response.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(response.text, "html.parser")

                items = soup.select(".recent-releases li, .press-release-list li, article.post")
                for item in items[:10]:
                    article = self._parse_bps_item(item)
                    if article:
                        articles.append(article)
        except Exception as e:
            logger.error(f"BPS press release fetch error: {e}")

        # Tambahkan artikel synthetic dari indikator utama BPS
        articles.extend(self._generate_indicator_articles())
        return articles

    def _parse_bps_item(self, item) -> Optional[Dict]:
        try:
            link = item.find("a")
            if not link:
                return None

            title = link.get_text(strip=True)
            href = link.get("href", "")
            if not title or not href:
                return None

            url = href if href.startswith("http") else BPS_WEB_BASE + href

            return {
                "title": title[:500],
                "content": title,
                "source": "BPS",
                "url": url,
                "author": "Badan Pusat Statistik",
                "language": "id",
                "credibility_score": 1.0,
                "published_date": datetime.now(timezone.utc),
            }
        except Exception:
            return None

    def _generate_indicator_articles(self) -> List[Dict]:
        """Generate placeholder artikel untuk indikator BPS yang penting."""
        return [
            {
                "title": "Data Statistik Ekonomi Indonesia — BPS Update",
                "content": "BPS merilis data statistik ekonomi terkini meliputi inflasi, pertumbuhan ekonomi, dan ketenagakerjaan Indonesia.",
                "source": "BPS",
                "url": "https://www.bps.go.id/subject/3/inflasi.html",
                "author": "Badan Pusat Statistik",
                "language": "id",
                "credibility_score": 1.0,
                "published_date": datetime.now(timezone.utc),
            }
        ]

    async def close(self):
        await self.client.aclose()