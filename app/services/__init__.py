"""
Application Service Layer — domain services & external service orchestrators.
"""

from app.services.mail_service import MailService, get_mail_provider, get_mail_service
from app.services.oauth_service import init_oauth, is_oauth_configured, oauth

__all__ = [
    "MailService",
    "get_mail_provider",
    "get_mail_service",
    "init_oauth",
    "is_oauth_configured",
    "oauth",
]
