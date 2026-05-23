"""
Uses OpenAI to compose personalized cold outreach emails.
"""

import logging

from openai import AsyncOpenAI

from src.config import get_settings
from src.db.models import Company

logger = logging.getLogger(__name__)


class EmailComposer:
    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.sender_name = settings.company_sender_name
        self.company_name = settings.company_name
        self.product = settings.company_product
        self.website = settings.company_website

    async def compose(self, company: Company, recipient_name: str | None = None) -> tuple[str, str]:
        """Return (subject, body) for a cold outreach email."""
        recipient = recipient_name or "команда"

        prompt = f"""Напиши короткое, дружелюбное холодное письмо (cold outreach) на русском языке.

Отправитель: {self.sender_name} из компании {self.company_name}
Продукт: {self.product}
Сайт: {self.website}

Получатель: {recipient} из компании «{company.name}»
Город: {company.city or company.region or ""}
Категория бизнеса: {company.category or "e-commerce"}

Требования:
- Тема письма: короткая, интригующая, без спам-слов (CAPS, восклицаний)
- Тело: 3-4 предложения максимум
- Не использовать шаблонные фразы типа "Надеюсь, это письмо застало вас в добром здравии"
- Упомянуть конкретную выгоду для их бизнеса
- Завершить конкретным вопросом или призывом к действию (например, предложить 15-минутный звонок)
- Без HTML, только обычный текст

Ответь в формате:
ТЕМА: <тема письма>
---
<тело письма>"""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8,
                max_tokens=400,
            )
            text = response.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("OpenAI compose failed: %s", exc)
            return self._fallback_email(company)

        lines = text.split("---", 1)
        subject_line = lines[0].strip()
        subject = subject_line.replace("ТЕМА:", "").strip()
        body = lines[1].strip() if len(lines) > 1 else text

        return subject, body

    def _fallback_email(self, company: Company) -> tuple[str, str]:
        subject = f"Хотим познакомить вас с {self.company_name}"
        body = (
            f"Добрый день!\n\n"
            f"Меня зовут {self.sender_name}, я представляю {self.company_name}.\n\n"
            f"Мы разработали {self.product}, которая помогает e-commerce компаниям "
            f"увеличивать продажи. Хотел бы рассказать подробнее — "
            f"удобно ли вам уделить 15 минут на короткий звонок?\n\n"
            f"С уважением,\n{self.sender_name}\n{self.website}"
        )
        return subject, body
