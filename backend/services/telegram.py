import os
from datetime import datetime, timezone
from typing import Dict, Optional

import httpx


def send_telegram_message(
    message: str,
    chat_id_override: Optional[str] = None,
    severity: str = "warning",
) -> Dict:
    """Send an alert strictly via Telegram Bot API. Logs clean dry-run when credentials are unset."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = (chat_id_override or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    severity_tag = severity.upper()
    formatted_text = f"[ZeroSpoil {severity_tag}]\n{message}"

    if not token or not chat_id:
        return {
            "status": "logged_dry_run",
            "chat_id": chat_id or "unset",
            "external_message_id": None,
            "error_detail": None,
            "preview": formatted_text,
            "sent_at": datetime.now(timezone.utc),
        }

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"chat_id": chat_id, "text": formatted_text},
            )
            data = resp.json()
            if resp.status_code == 200 and data.get("ok"):
                msg_id = str(data.get("result", {}).get("message_id", ""))
                return {
                    "status": "sent",
                    "chat_id": chat_id,
                    "external_message_id": msg_id,
                    "error_detail": None,
                    "preview": formatted_text,
                    "sent_at": datetime.now(timezone.utc),
                }
            return {
                "status": "failed",
                "chat_id": chat_id,
                "external_message_id": None,
                "error_detail": str(data.get("description") or f"HTTP {resp.status_code}"),
                "preview": formatted_text,
                "sent_at": None,
            }
    except Exception as exc:
        return {
            "status": "failed",
            "chat_id": chat_id,
            "external_message_id": None,
            "error_detail": str(exc),
            "preview": formatted_text,
            "sent_at": None,
        }
