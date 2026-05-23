from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ScrapedCompany:
    name: str
    source: str
    external_id: str | None = None
    address: str | None = None
    city: str | None = None
    region: str | None = None
    category: str | None = None
    website: str | None = None
    phone: str | None = None
    description: str | None = None


class BaseScraper(ABC):
    @abstractmethod
    async def search(self, region: str, category: str, max_results: int) -> list[ScrapedCompany]:
        """Return a list of companies matching the search criteria."""
