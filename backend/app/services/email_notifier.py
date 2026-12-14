import logging

import httpx

from app.config import Settings
from app.schemas.api import LeadCreateRequest

logger = logging.getLogger(__name__)


class LeadEmailNotifier:
    """Optional Resend API lead notification. Never blocks or breaks lead persistence."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def notify(self, lead_id: str, req: LeadCreateRequest) -> bool:
        if not self._settings.resend_api_key:
            logger.info("Lead saved without email alert (RESEND_API_KEY unset): %s", lead_id)
            return False

        safe_name = req.name.replace("\r", " ").replace("\n", " ").strip()[:80]
        subject = f"[obruno.dev] Novo contato ({req.context_type}) — {safe_name}"
        lines = [
            f"Lead ID: {lead_id}",
            f"Nome: {req.name}",
            f"Contato ({req.contact_channel}): {req.contact}",
            f"Contexto: {req.context_type}",
            "",
            "Mensagem:",
            req.message or "(sem mensagem adicional)",
        ]
        if req.context_summary:
            lines.extend(["", "Resumo do agente:", req.context_summary])

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {self._settings.resend_api_key}"},
                    json={
                        "from": self._settings.lead_notify_from,
                        "to": [self._settings.lead_notify_to],
                        "subject": subject,
                        "text": "\n".join(lines),
                    },
                )
            if resp.is_success:
                return True
            logger.warning("Lead email delivery failed with status %s", resp.status_code)
            return False
        except Exception:
            logger.warning("Lead email notification raised an error", exc_info=True)
            return False
