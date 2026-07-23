"""
BLANKPET Email Module — Send & manage emails via your pet
=========================================================
Supports SMTP (Gmail, Outlook, etc.) and stores email drafts.
"""

import json
import time
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.integrations.email")


class EmailModule:
    """Email integration — send, draft, and manage emails."""

    def __init__(self, hub):
        self.hub = hub
        self.config = hub.config.get("modules", {}).get("email", {})
        self.storage_path = Path(hub.config.get("storage_path", "storage")) / "emails.json"
        self._drafts: list[dict] = []
        self._sent: list[dict] = []
        self._load()

    def _load(self):
        if self.storage_path.exists():
            try:
                data = json.loads(self.storage_path.read_text(encoding="utf-8"))
                self._drafts = data.get("drafts", [])
                self._sent = data.get("sent", [])
            except Exception:
                pass

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {"drafts": self._drafts[-50:], "sent": self._sent[-100:]}
        self.storage_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def get_status(self) -> dict:
        return {
            "enabled": True,
            "drafts": len(self._drafts),
            "sent": len(self._sent),
            "smtp_configured": bool(self.config.get("smtp_host")),
        }

    async def send_email(self, to: str, subject: str, body: str, cc: str = "", bcc: str = "", draft_id: str = "") -> dict:
        """Send an email via SMTP."""
        smtp_host = self.config.get("smtp_host", "")
        smtp_port = self.config.get("smtp_port", 587)
        smtp_user = self.config.get("smtp_user", "")
        smtp_pass = self.config.get("smtp_password", "")
        from_name = self.config.get("from_name", "BLANKPET")

        msg = MIMEMultipart()
        msg["From"] = f"{from_name} <{smtp_user}>" if smtp_user else from_name
        msg["To"] = to
        msg["Subject"] = subject
        if cc:
            msg["Cc"] = cc
        msg.attach(MIMEText(body, "plain", "utf-8"))

        entry = {
            "id": f"email-{int(time.time()*1000)}",
            "to": to,
            "subject": subject,
            "body": body,
            "cc": cc,
            "timestamp": time.time(),
            "status": "sent",
        }

        if smtp_host and smtp_user and smtp_pass:
            try:
                recipients = [to]
                if cc:
                    recipients.extend([a.strip() for a in cc.split(",")])
                if bcc:
                    recipients.extend([a.strip() for a in bcc.split(",")])

                with smtplib.SMTP(smtp_host, smtp_port) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_pass)
                    server.sendmail(smtp_user, recipients, msg.as_string())

                logger.info(f"Email sent to {to}: {subject}")
                self._sent.append(entry)
                self._save()

                # Remove draft if sent from draft
                if draft_id:
                    self._drafts = [d for d in self._drafts if d.get("id") != draft_id]
                    self._save()

                return {"success": True, "id": entry["id"]}
            except Exception as e:
                logger.error(f"Email send failed: {e}")
                entry["status"] = "failed"
                entry["error"] = str(e)
                return {"success": False, "error": str(e)}
        else:
            # No SMTP configured — save as sent record anyway
            entry["status"] = "queued (no SMTP)"
            self._sent.append(entry)
            self._save()
            return {"success": True, "id": entry["id"], "note": "SMTP not configured, email saved as draft"}

    async def save_draft(self, to: str, subject: str, body: str, cc: str = "") -> dict:
        """Save an email draft."""
        draft = {
            "id": f"draft-{int(time.time()*1000)}",
            "to": to,
            "subject": subject,
            "body": body,
            "cc": cc,
            "timestamp": time.time(),
        }
        self._drafts.append(draft)
        self._save()
        return {"success": True, "id": draft["id"]}

    async def get_drafts(self) -> list[dict]:
        return list(reversed(self._drafts))

    async def get_sent(self, limit: int = 20) -> list[dict]:
        return list(reversed(self._sent[-limit:]))

    async def delete_draft(self, draft_id: str) -> bool:
        before = len(self._drafts)
        self._drafts = [d for d in self._drafts if d.get("id") != draft_id]
        if len(self._drafts) < before:
            self._save()
            return True
        return False

    async def reply_to(self, email_id: str, body: str) -> dict:
        """Reply to a sent email."""
        original = None
        for e in self._sent:
            if e.get("id") == email_id:
                original = e
                break
        if not original:
            return {"success": False, "error": "Email not found"}
        return await self.send_email(
            to=original["to"],
            subject=f"Re: {original['subject']}",
            body=body,
        )
