"""
Main pipeline: scrape → enrich → compose → send.
Runs once per invocation; the scheduler calls it daily.
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import select

from src.config import get_settings, load_search_config
from src.db.database import get_session
from src.db.models import Company, Lead, LeadStatus, Outreach, OutreachStatus
from src.enrichers.hunter import HunterEnricher
from src.outreach.composer import EmailComposer
from src.outreach.gmass import GmassSender
from src.scrapers.twogis import TwoGisScraper

logger = logging.getLogger(__name__)


class Pipeline:
    def __init__(self):
        self.settings = get_settings()
        self.scraper = TwoGisScraper()
        self.enricher = HunterEnricher()
        self.composer = EmailComposer()
        self.sender = GmassSender()

    async def run(self) -> dict:
        config = load_search_config()
        searches = config.get("searches", [])
        max_emails_per_day = config.get("max_emails_per_day", 200)
        require_verified = config.get("require_verified_email", True)
        re_contact_days = config.get("re_contact_days", 90)

        stats = {"companies_found": 0, "leads_found": 0, "emails_sent": 0, "errors": 0}
        emails_sent_today = 0

        for search in searches:
            region = search["region"]
            max_per_run = search.get("max_per_run", 50)

            for category in search.get("categories", []):
                if emails_sent_today >= max_emails_per_day:
                    logger.info("Daily email limit reached (%d). Stopping.", max_emails_per_day)
                    return stats

                logger.info("Scraping: region=%s category=%s", region, category)
                scraped = await self.scraper.search(region, category, max_per_run)
                stats["companies_found"] += len(scraped)

                for sc in scraped:
                    try:
                        sent = await self._process_company(
                            sc, require_verified, re_contact_days
                        )
                        if sent:
                            emails_sent_today += 1
                            stats["emails_sent"] += 1
                            if emails_sent_today >= max_emails_per_day:
                                break
                    except Exception as exc:
                        logger.error("Error processing company %s: %s", sc.name, exc)
                        stats["errors"] += 1

        logger.info("Pipeline finished: %s", stats)
        return stats

    async def _process_company(self, sc, require_verified: bool, re_contact_days: int) -> bool:
        """Process a single scraped company. Returns True if email was sent."""
        async with get_session() as session:
            # Check if we already have this company (by external_id + source)
            existing_company = None
            if sc.external_id:
                result = await session.execute(
                    select(Company).where(
                        Company.external_id == sc.external_id,
                        Company.source == sc.source,
                    )
                )
                existing_company = result.scalar_one_or_none()

            if existing_company is None:
                company = Company(
                    name=sc.name,
                    address=sc.address,
                    city=sc.city,
                    region=sc.region,
                    category=sc.category,
                    website=sc.website,
                    phone=sc.phone,
                    description=sc.description,
                    source=sc.source,
                    external_id=sc.external_id,
                )
                session.add(company)
                await session.flush()
            else:
                company = existing_company

            # Skip if we've contacted this company recently
            cutoff = datetime.utcnow() - timedelta(days=re_contact_days)
            recent_outreach = await session.execute(
                select(Outreach)
                .join(Lead)
                .where(
                    Lead.company_id == company.id,
                    Outreach.sent_at >= cutoff,
                )
            )
            if recent_outreach.scalar_one_or_none():
                logger.debug("Skipping %s — contacted recently", company.name)
                return False

            # Need a website to find email
            if not company.website:
                return False

            # Find emails
            hunter_results = await self.enricher.find_emails(company.website, company.name)
            if not hunter_results:
                return False

            # Pick best email (highest confidence)
            best = max(hunter_results, key=lambda r: r.score)

            if require_verified and not best.verified:
                # Try to verify on demand
                best.verified = await self.enricher.verify_email(best.email)
                if not best.verified:
                    lead = Lead(
                        company_id=company.id,
                        email=best.email,
                        email_score=best.score,
                        status=LeadStatus.email_invalid,
                        source="hunter",
                    )
                    session.add(lead)
                    return False

            # Upsert lead
            lead_result = await session.execute(
                select(Lead).where(
                    Lead.company_id == company.id,
                    Lead.email == best.email,
                )
            )
            lead = lead_result.scalar_one_or_none()
            if lead is None:
                lead = Lead(
                    company_id=company.id,
                    email=best.email,
                    email_score=best.score,
                    status=LeadStatus.email_verified if best.verified else LeadStatus.email_found,
                    source="hunter",
                )
                session.add(lead)
                await session.flush()

            # Compose email
            recipient_name = (
                f"{best.first_name or ''} {best.last_name or ''}".strip() or None
            )
            subject, body = await self.composer.compose(company, recipient_name)

            # Send via GMass
            result = await self.sender.send(best.email, subject, body)
            if not result.success:
                return False

            # Save outreach record
            outreach = Outreach(
                lead_id=lead.id,
                subject=subject,
                body=body,
                status=OutreachStatus.sent,
                gmass_campaign_id=result.campaign_id,
                sent_at=datetime.utcnow(),
            )
            session.add(outreach)
            lead.status = LeadStatus.contacted

            logger.info("Sent to %s <%s>", company.name, best.email)
            return True
