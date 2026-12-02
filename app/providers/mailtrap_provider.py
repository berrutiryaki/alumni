"""
Mailtrap Mail Provider — HTTP API adapter for Mailtrap Email Sending & Email Sandbox.

API Reference: https://docs.mailtrap.io/api-docs
  - Sandbox (Testing) endpoint: POST https://sandbox.api.mailtrap.io/api/send/{inbox_id}
  - Live (Sending) endpoint:    POST https://send.api.mailtrap.io/api/send

Environment variables:
  - MAILTRAP_API_TOKEN : Bearer token from Mailtrap dashboard (required)
  - MAILTRAP_MODE      : 'sandbox' (default) or 'live'
  - MAILTRAP_INBOX_ID  : Required when MAILTRAP_MODE='sandbox'
  - MAIL_FROM_EMAIL    : Default sender email (default: 'hello@demomailtrap.co')
  - MAIL_FROM_NAME     : Default sender display name (default: 'Alumni Platform')
  - MAILTRAP_TIMEOUT   : HTTP timeout in seconds (default: 10)
"""

import json
import os
from urllib import error as urllib_error
from urllib import request as urllib_request

from app.providers.mail_provider import MailMessage, MailProvider, MailResult


class MailtrapProvider(MailProvider):
    """Concrete MailProvider backed by the Mailtrap REST API."""

    provider_name = "mailtrap"

    SANDBOX_BASE_URL = "https://sandbox.api.mailtrap.io/api/send"
    LIVE_SEND_URL = "https://send.api.mailtrap.io/api/send"

    def __init__(
        self,
        api_token: str | None = None,
        mode: str | None = None,
        inbox_id: str | None = None,
        default_from_email: str | None = None,
        default_from_name: str | None = None,
        timeout: int | None = None,
    ) -> None:
        self.api_token = (
            api_token if api_token is not None else os.environ.get("MAILTRAP_API_TOKEN", "")
        ).strip()
        raw_mode = (
            mode if mode is not None else os.environ.get("MAILTRAP_MODE", "sandbox")
        ).strip().lower()
        self.mode = "live" if raw_mode in ("live", "production", "prod") else "sandbox"
        self.inbox_id = (
            str(inbox_id) if inbox_id is not None else os.environ.get("MAILTRAP_INBOX_ID", "")
        ).strip()
        self.default_from_email = (
            default_from_email
            if default_from_email is not None
            else os.environ.get("MAIL_FROM_EMAIL", "hello@demomailtrap.co")
        ).strip()
        self.default_from_name = (
            default_from_name
            if default_from_name is not None
            else os.environ.get("MAIL_FROM_NAME", "Alumni Platform")
        ).strip()
        try:
            self.timeout = int(
                timeout if timeout is not None else os.environ.get("MAILTRAP_TIMEOUT", "10")
            )
        except (TypeError, ValueError):
            self.timeout = 10

    def is_configured(self) -> bool:
        """Verify that API token (and inbox_id in sandbox mode) are configured."""
        if not self.api_token:
            return False
        if self.mode == "sandbox" and not self.inbox_id:
            return False
        return True

    def describe(self) -> dict:
        """Return a safe (token-masked) configuration summary for the admin panel."""
        token = self.api_token
        if not token:
            masked = ""
        elif len(token) <= 8:
            masked = "*" * len(token)
        else:
            masked = f"{token[:4]}{'*' * 8}{token[-4:]}"
        missing = []
        if not self.api_token:
            missing.append("MAILTRAP_API_TOKEN")
        if self.mode == "sandbox" and not self.inbox_id:
            missing.append("MAILTRAP_INBOX_ID")
        warnings = []
        if self.mode == "live" and self.default_from_email.lower().endswith("@demomailtrap.co"):
            warnings.append(
                "Live mode with the demomailtrap.co demo sender can only deliver to your own Mailtrap account email. "
                "Verify your own sending domain in Mailtrap and set MAIL_FROM_EMAIL to an address on it to email anyone."
            )
        return {
            "provider": self.provider_name,
            "mode": self.mode,
            "configured": self.is_configured(),
            "missing": missing,
            "warnings": warnings,
            "endpoint": self.get_endpoint_url() if (self.mode == "live" or self.inbox_id) else self.SANDBOX_BASE_URL + "/{inbox_id}",
            "inbox_id": self.inbox_id or None,
            "token_masked": masked,
            "from_email": self.default_from_email,
            "from_name": self.default_from_name,
        }

    def get_endpoint_url(self) -> str:
        """Resolve the Mailtrap REST endpoint URL based on mode ('sandbox' vs 'live')."""
        if self.mode == "live":
            return self.LIVE_SEND_URL
        return f"{self.SANDBOX_BASE_URL}/{self.inbox_id}"

    def build_payload(self, message: MailMessage) -> dict:
        """Build a Mailtrap API-compliant JSON payload from a MailMessage."""
        sender: dict = {"email": (message.from_email or self.default_from_email).strip()}
        sender_name = (message.from_name or self.default_from_name).strip()
        if sender_name:
            sender["name"] = sender_name

        recipient: dict = {"email": message.to_email.strip()}
        if message.to_name and message.to_name.strip():
            recipient["name"] = message.to_name.strip()

        payload: dict = {
            "from": sender,
            "to": [recipient],
            "subject": message.subject,
            "text": message.text,
        }

        if message.html:
            payload["html"] = message.html
        if message.category:
            payload["category"] = message.category
        if message.cc:
            payload["cc"] = [{"email": addr.strip()} for addr in message.cc if addr.strip()]
        if message.bcc:
            payload["bcc"] = [{"email": addr.strip()} for addr in message.bcc if addr.strip()]
        if message.reply_to and message.reply_to.strip():
            payload["headers"] = {"Reply-To": message.reply_to.strip()}

        return payload

    def send(self, message: MailMessage) -> MailResult:
        """Send an email through the Mailtrap HTTP API."""
        if not self.api_token:
            return MailResult(
                success=False,
                provider=self.provider_name,
                error="MAILTRAP_API_TOKEN is not configured.",
            )
        if self.mode == "sandbox" and not self.inbox_id:
            return MailResult(
                success=False,
                provider=self.provider_name,
                error="MAILTRAP_INBOX_ID is required when MAILTRAP_MODE='sandbox'.",
            )
        if not message.to_email or not message.to_email.strip():
            return MailResult(
                success=False,
                provider=self.provider_name,
                error="Recipient email (to_email) is required.",
            )

        url = self.get_endpoint_url()
        payload = self.build_payload(message)
        body = json.dumps(payload).encode("utf-8")

        req = urllib_request.Request(
            url=url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        try:
            with urllib_request.urlopen(req, timeout=self.timeout) as resp:
                status_code = resp.getcode()
                raw_text = resp.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw_text) if raw_text else {}
                return MailResult(
                    success=bool(parsed.get("success", 200 <= status_code < 300)),
                    provider=self.provider_name,
                    status_code=status_code,
                    message_ids=list(parsed.get("message_ids") or []),
                    raw_response=parsed,
                )
        except urllib_error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            try:
                parsed_err = json.loads(err_body)
                errors = parsed_err.get("errors")
                err_msg = "; ".join(errors) if isinstance(errors, list) else str(parsed_err)
            except Exception:
                parsed_err = None
                err_msg = err_body or str(exc)
            return MailResult(
                success=False,
                provider=self.provider_name,
                status_code=exc.code,
                error=f"Mailtrap HTTP {exc.code}: {err_msg}",
                raw_response=parsed_err,
            )
        except urllib_error.URLError as exc:
            return MailResult(
                success=False,
                provider=self.provider_name,
                error=f"Mailtrap connection error: {exc.reason}",
            )
        except Exception as exc:
            return MailResult(
                success=False,
                provider=self.provider_name,
                error=f"Unexpected Mailtrap error: {str(exc)}",
            )
