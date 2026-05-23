"""
GMass sender — sends emails via the GMass REST API.
Docs: https://www.gmass.co/blog/gmass-api/
"""

import logging
from dataclasses import dataclass

import httpx

from src.config import get_settings

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.gmass.co/api"


@dataclass
class SendResult:
    success: bool
    campaign_id: str | None = None
    error: str | None = None


class GmassSender:
    def __init__(self):
        settings = get_settings()
        self.api_key = settings.gmass_api_key
        self.from_email = settings.gmass_from_email

    async def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        reply_to: str | None = None,
    ) -> SendResult:
        payload = {
            "to": to_email,
            "subject": subject,
            "body": body,
            "replyTo": reply_to or self.from_email,
            "action": "send",
        }

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{_BASE_URL}/messages",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            logger.error("GMass send failed (%s): %s", to_email, exc.response.text)
            return SendResult(success=False, error=str(exc))
        except Exception as exc:
            logger.error("GMass send failed (%s): %s", to_email, exc)
            return SendResult(success=False, error=str(exc))

        campaign_id = str(data.get("campaignID") or data.get("id") or "")
        logger.info("GMass sent to %s (campaign_id=%s)", to_email, campaign_id)
        return SendResult(success=True, campaign_id=campaign_id or None)

    async def check_replies(self, campaign_id: str) -> list[dict]:
        """Fetch replies for a campaign (webhook-based alternative in production)."""
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    f"{_BASE_URL}/campaigns/{campaign_id}/replies",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                resp.raise_for_status()
                return resp.json().get("replies", [])
        except Exception as exc:
            logger.warning("GMass check_replies failed: %s", exc)
            return []
