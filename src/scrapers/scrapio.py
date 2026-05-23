"""
Scrap.io scraper — uses Scrap.io's B2B database API as an alternative
data source. Set SCRAPIO_API_KEY in .env to enable.
Docs: https://scrap.io/docs
"""

import logging

import httpx

from src.scrapers.base import BaseScraper, ScrapedCompany

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.scrap.io/v1"


class ScrapioScraper(BaseScraper):
    def __init__(self, api_key: str):
        self.api_key = api_key

    async def search(self, region: str, category: str, max_results: int) -> list[ScrapedCompany]:
        results: list[ScrapedCompany] = []
        page = 1

        async with httpx.AsyncClient(timeout=30) as client:
            while len(results) < max_results:
                batch = await self._fetch_page(client, region, category, page)
                if not batch:
                    break
                results.extend(batch)
                page += 1

        return results[:max_results]

    async def _fetch_page(
        self, client: httpx.AsyncClient, region: str, category: str, page: int
    ) -> list[ScrapedCompany]:
        try:
            resp = await client.get(
                f"{_BASE_URL}/companies",
                params={"country": "RU", "region": region, "industry": category, "page": page},
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Scrap.io request failed (page=%d): %s", page, exc)
            return []

        companies = []
        for item in data.get("data", []):
            companies.append(
                ScrapedCompany(
                    name=item.get("name", ""),
                    source="scrapio",
                    external_id=str(item.get("id", "")),
                    address=item.get("address"),
                    city=item.get("city"),
                    region=region,
                    category=category,
                    website=item.get("website"),
                    phone=item.get("phone"),
                )
            )

        return companies
