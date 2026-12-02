"""
External Provider Layer — swappable adapters for third-party outbound services.
"""

from app.providers.mail_provider import MailMessage, MailProvider, MailResult
from app.providers.mailtrap_provider import MailtrapProvider

__all__ = [
    "MailMessage",
    "MailProvider",
    "MailResult",
    "MailtrapProvider",
]
