"""
Hunter.io enricher — finds and verifies email addresses for a given domain.
Docs: https://hunter.io/api-documentation
"""

import logging
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from src.config import get_settings

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.hunter.io/v2"


@dataclass
class HunterResult:
    email: str
    score: float  # 0-100 confidence
    verified: bool
    first_name: str | None = None
    last_name: str | None = None
    position: str | None = None


class HunterEnricher:
    def __init__(self):
        self.api_key = get_settings().hunter_api_key

    def _extract_domain(self, website: str) -> str | None:
        try:
            parsed = urlparse(website if "://" in website else f"https://{website}")
            domain = parsed.netloc or parsed.path
            return domain.lstrip("www.").split("/")[0] or None
        except Exception:
            return None

    async def find_emails(self, website: str, company_name: str) -> list[HunterResult]:
        """Search all known emails for a domain."""
        domain = self._extract_domain(website)
        if not domain:
            logger.debug("Cannot extract domain from: %s", website)
            return []

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    f"{_BASE_URL}/domain-search",
                    params={
                        "domain": domain,
                        "company": company_name,
                        "api_key": self.api_key,
                        "limit": 10,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("Hunter domain-search failed (%s): %s", domain, exc)
            return []

        emails_data = data.get("data", {}).get("emails", [])
        results = []
        for item in emails_data:
            results.append(
                HunterResult(
                    email=item["value"],
                    score=float(item.get("confidence", 0)),
                    verified=item.get("verification", {}).get("status") == "valid",
                    first_name=item.get("first_name"),
                    last_name=item.get("last_name"),
                    position=item.get("position"),
                )
            )

        logger.info("Hunter found %d email(s) for %s", len(results), domain)
        return results

    async def verify_email(self, email: str) -> bool:
        """Verify a single email address."""
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    f"{_BASE_URL}/email-verifier",
                    params={"email": email, "api_key": self.api_key},
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("Hunter verify failed (%s): %s", email, exc)
            return False

        status = data.get("data", {}).get("status")
        return status == "valid"
