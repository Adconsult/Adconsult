"""
2GIS scraper — uses the public catalog endpoint that the 2gis.ru website
itself calls, without requiring a paid API key.
Endpoint: https://catalog.api.2gis.com/3.0/items
"""

import asyncio
import logging

import httpx

from src.config import get_settings
from src.scrapers.base import BaseScraper, ScrapedCompany

logger = logging.getLogger(__name__)

# Headers that mimic a real browser visiting 2gis.ru
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Referer": "https://2gis.ru/",
    "Origin": "https://2gis.ru",
}

# The key embedded in the 2gis.ru web app JS (public, same for all users)
_DEFAULT_KEY = "rurbbn3491"


class TwoGisScraper(BaseScraper):
    def __init__(self):
        self.settings = get_settings()
        self.delay = self.settings.scraper_delay_seconds

    async def search(self, region: str, category: str, max_results: int) -> list[ScrapedCompany]:
        results: list[ScrapedCompany] = []
        page = 1
        page_size = min(50, max_results)

        async with httpx.AsyncClient(headers=_HEADERS, timeout=30) as client:
            while len(results) < max_results:
                batch = await self._fetch_page(client, region, category, page, page_size)
                if not batch:
                    break
                results.extend(batch)
                page += 1
                await asyncio.sleep(self.delay)

        return results[:max_results]

    async def _fetch_page(
        self,
        client: httpx.AsyncClient,
        region: str,
        category: str,
        page: int,
        page_size: int,
    ) -> list[ScrapedCompany]:
        params = {
            "q": category,
            "where": region,
            "page": page,
            "page_size": page_size,
            "fields": "items.point,items.address,items.contact_groups,items.rubrics,items.description",
            "key": _DEFAULT_KEY,
            "locale": "ru_RU",
            "type": "branch",
        }

        try:
            resp = await client.get(
                f"{self.settings.twogis_base_url}/3.0/items",
                params=params,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("2GIS request failed (page=%d): %s", page, exc)
            return []

        items = data.get("result", {}).get("items", [])
        if not items:
            return []

        companies = []
        for item in items:
            company = self._parse_item(item, region)
            if company:
                companies.append(company)

        logger.info("2GIS: fetched %d companies (page %d, region=%s, cat=%s)", len(companies), page, region, category)
        return companies

    def _parse_item(self, item: dict, region: str) -> ScrapedCompany | None:
        name = item.get("name", "").strip()
        if not name:
            return None

        address_info = item.get("address", {})
        address = address_info.get("name", "")
        city = ""
        for part in address_info.get("components", []):
            if part.get("type") == "city":
                city = part.get("value", "")
                break

        website = ""
        phone = ""
        for group in item.get("contact_groups", []):
            for contact in group.get("contacts", []):
                if contact.get("type") == "website" and not website:
                    website = contact.get("value", "")
                elif contact.get("type") in ("phone", "fax") and not phone:
                    phone = contact.get("value", "")

        rubrics = item.get("rubrics", [])
        category = rubrics[0].get("name", "") if rubrics else ""

        return ScrapedCompany(
            name=name,
            source="2gis",
            external_id=str(item.get("id", "")),
            address=address,
            city=city,
            region=region,
            category=category,
            website=website or None,
            phone=phone or None,
            description=item.get("description"),
        )
