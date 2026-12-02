"""
Mail Service — application-layer email orchestrator.

Uses the configured MailProvider (default: MailtrapProvider) to deliver
branded transactional emails without coupling routes or controllers to any
specific email vendor.

All delivery helpers are fail-safe: if credentials are missing or the
provider is temporarily unreachable, errors are logged cleanly and a
MailResult(success=False, ...) is returned so core HTTP flows never crash.
"""

import html as html_lib
import os

from app.providers.mail_provider import MailMessage, MailProvider, MailResult
from app.providers.mailtrap_provider import MailtrapProvider


def get_mail_provider() -> MailProvider:
    """
    Factory that resolves the active MailProvider from MAIL_PROVIDER env var.
    Defaults to 'mailtrap'.
    """
    provider_key = os.environ.get("MAIL_PROVIDER", "mailtrap").strip().lower()
    if provider_key == "mailtrap":
        return MailtrapProvider()
    raise ValueError(f"Unsupported MAIL_PROVIDER: '{provider_key}'. Supported: 'mailtrap'.")


def _render_branded_html(eyebrow: str, heading: str, body_paragraphs: list[str], badge: str | None = None) -> str:
    """Render a minimal Alumni Platform branded HTML email (Forest #14281D + Rose #F497AE + Cream #FAF8F5)."""
    safe_eyebrow = html_lib.escape(eyebrow)
    safe_heading = html_lib.escape(heading)
    badge_html = (
        f'<div style="display:inline-block;margin-bottom:14px;padding:4px 12px;'
        f'border-radius:999px;background:#FCEEF2;color:#7A2841;font-size:12px;'
        f'font-weight:600;">{html_lib.escape(badge)}</div>'
        if badge
        else ""
    )
    paragraphs_html = "".join(
        f'<p style="margin:0 0 14px;font-size:15px;line-height:1.6;color:#1C1917;">'
        f"{html_lib.escape(p)}</p>"
        for p in body_paragraphs
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:32px 16px;background:#FAF8F5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:560px;margin:0 auto;background:#FFFFFF;border:1px solid #E7E5E4;border-radius:20px;overflow:hidden;">
    <div style="background:#14281D;padding:28px 32px;color:#FFFFFF;">
      <div style="font-size:12px;letter-spacing:0.08em;text-transform:uppercase;color:#F497AE;font-weight:600;">
        {safe_eyebrow}
      </div>
      <h1 style="margin:8px 0 0;font-size:24px;line-height:1.3;color:#FFFFFF;font-weight:700;">
        {safe_heading}
      </h1>
    </div>
    <div style="padding:28px 32px;">
      {badge_html}
      {paragraphs_html}
      <hr style="border:none;border-top:1px solid #E7E5E4;margin:24px 0 16px;">
      <p style="margin:0;font-size:12px;color:#9BA89E;">
        Alumni Platform &middot; Stay close. Grow far.
      </p>
    </div>
  </div>
</body>
</html>"""


class MailService:
    """High-level transactional mail service delegating transport to a MailProvider."""

    def __init__(self, provider: MailProvider | None = None) -> None:
        self.provider: MailProvider = provider or get_mail_provider()

    def is_ready(self) -> bool:
        """Return True if the active provider has valid credentials configured."""
        return self.provider.is_configured()

    def get_status(self) -> dict:
        """Return a safe provider configuration summary (no secrets) for diagnostics."""
        describe = getattr(self.provider, "describe", None)
        if callable(describe):
            return describe()
        return {
            "provider": self.provider.provider_name,
            "configured": self.provider.is_configured(),
            "missing": [],
        }

    def send_email(
        self,
        to_email: str,
        subject: str,
        text: str,
        html: str | None = None,
        to_name: str | None = None,
        category: str | None = None,
        reply_to: str | None = None,
    ) -> MailResult:
        """Send a generic email via the active provider."""
        message = MailMessage(
            to_email=to_email,
            to_name=to_name,
            subject=subject,
            text=text,
            html=html,
            category=category,
            reply_to=reply_to,
        )
        result = self.provider.send(message)
        if result.success:
            print(f"[MailService:{result.provider}] Sent '{category or subject}' to {to_email} (status={result.status_code}, ids={result.message_ids})")
        else:
            print(f"[MailService:{result.provider}] Delivery skipped/failed for {to_email}: {result.error}")
        return result

    # ------------------------------------------------------------------
    # Domain Email Workflows
    # ------------------------------------------------------------------

    def send_welcome_email(self, to_email: str, name: str, role: str = "student") -> MailResult:
        """Send a welcome email after successful account registration."""
        role_label = (role or "student").strip().capitalize()
        subject = "Welcome to Alumni Platform"
        paragraphs = [
            f"Hi {name},",
            f"Your Alumni Platform account is now active with the {role_label} role.",
            "You can explore campus announcements, browse open career opportunities, and manage your profile anytime from Account Settings.",
        ]
        return self.send_email(
            to_email=to_email,
            to_name=name,
            subject=subject,
            text="\n\n".join(paragraphs),
            html=_render_branded_html(
                eyebrow="Alumni Platform",
                heading="Welcome to the network.",
                badge=f"{role_label} Account",
                body_paragraphs=paragraphs,
            ),
            category="Welcome",
        )

    def send_application_submitted_email(
        self,
        to_email: str,
        applicant_name: str,
        job_title: str,
        company: str,
    ) -> MailResult:
        """Notify an applicant that their job application was received (Status: Pending)."""
        subject = f"Application received: {job_title} at {company}"
        paragraphs = [
            f"Hi {applicant_name},",
            f"We received your application for {job_title} at {company}.",
            "Its current status is Pending. You will be notified as soon as the posting owner reviews your application.",
        ]
        return self.send_email(
            to_email=to_email,
            to_name=applicant_name,
            subject=subject,
            text="\n\n".join(paragraphs),
            html=_render_branded_html(
                eyebrow="Job Applications",
                heading="Application submitted.",
                badge="Status: Pending",
                body_paragraphs=paragraphs,
            ),
            category="Application Submitted",
        )

    def send_application_status_email(
        self,
        to_email: str,
        applicant_name: str,
        job_title: str,
        company: str,
        new_status: str,
    ) -> MailResult:
        """Notify an applicant when their application status is updated."""
        status_label = (new_status or "pending").strip().capitalize()
        subject = f"Application update ({status_label}): {job_title} at {company}"
        paragraphs = [
            f"Hi {applicant_name},",
            f"Your application status for {job_title} at {company} has been updated to {status_label}.",
            "Log in to the Alumni Platform and visit the Applications page to view full details.",
        ]
        return self.send_email(
            to_email=to_email,
            to_name=applicant_name,
            subject=subject,
            text="\n\n".join(paragraphs),
            html=_render_branded_html(
                eyebrow="Application Update",
                heading=f"Status changed to {status_label}.",
                badge=f"Status: {status_label}",
                body_paragraphs=paragraphs,
            ),
            category="Application Status",
        )

    def send_password_reset_email(
        self,
        to_email: str,
        name: str,
        reset_url: str,
        expires_minutes: int = 60,
    ) -> MailResult:
        """Send a password reset link (plain text + branded HTML with button)."""
        subject = "Reset your Alumni Platform password"
        paragraphs = [
            f"Hi {name},",
            "We received a request to reset your password.",
            f"Use the link below to choose a new password. It expires in {expires_minutes} minutes and can be used once.",
            "If you did not request this, you can safely ignore this email.",
        ]
        text = "\n\n".join(paragraphs[:3] + [reset_url, paragraphs[3]])
        html = _render_branded_html(
            eyebrow="Account Security",
            heading="Reset your password.",
            badge="Password Reset",
            body_paragraphs=paragraphs,
        )
        safe_url = html_lib.escape(reset_url, quote=True)
        button = (
            f'<p style="margin:0 0 14px;"><a href="{safe_url}" style="display:inline-block;'
            f'padding:12px 24px;border-radius:999px;background:#F497AE;color:#1C1917;'
            f'font-weight:600;text-decoration:none;">Reset password</a></p>'
            f'<p style="margin:0 0 14px;font-size:12px;color:#9BA89E;word-break:break-all;">{safe_url}</p>'
        )
        html = html.replace('<hr style="border:none', button + '<hr style="border:none', 1)
        return self.send_email(
            to_email=to_email,
            to_name=name,
            subject=subject,
            text=text,
            html=html,
            category="Password Reset",
        )

    def send_security_alert_email(self, to_email: str, name: str, summary: str) -> MailResult:
        """Notify a user when their email address or password is changed on /settings."""
        subject = "Security update on your Alumni Platform account"
        paragraphs = [
            f"Hi {name},",
            f"A security update was recently made to your account: {summary}",
            "If you did not make this change, please contact an administrator immediately.",
        ]
        return self.send_email(
            to_email=to_email,
            to_name=name,
            subject=subject,
            text="\n\n".join(paragraphs),
            html=_render_branded_html(
                eyebrow="Account Security",
                heading="Account settings updated.",
                badge="Security Alert",
                body_paragraphs=paragraphs,
            ),
            category="Security Alert",
        )


def get_mail_service() -> MailService:
    """Return a fresh MailService configured from the current environment."""
    return MailService()
