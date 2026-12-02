"""
Abstract Mail Provider Contract — defines the interface all email providers must implement.

Keeping this contract separate from concrete adapters (e.g. MailtrapProvider) lets
the Service Layer stay provider-agnostic and easily testable via mock providers.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MailMessage:
    """Provider-agnostic outbound email payload."""

    to_email: str
    subject: str
    text: str
    html: str | None = None
    to_name: str | None = None
    from_email: str | None = None
    from_name: str | None = None
    category: str | None = None
    reply_to: str | None = None
    cc: list[str] = field(default_factory=list)
    bcc: list[str] = field(default_factory=list)


@dataclass
class MailResult:
    """Structured delivery outcome returned by every MailProvider."""

    success: bool
    provider: str
    status_code: int | None = None
    message_ids: list[str] = field(default_factory=list)
    error: str | None = None
    raw_response: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "provider": self.provider,
            "status_code": self.status_code,
            "message_ids": self.message_ids,
            "error": self.error,
        }


class MailProvider(ABC):
    """Abstract base class for outbound email providers."""

    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if all required credentials/settings are present."""

    @abstractmethod
    def send(self, message: MailMessage) -> MailResult:
        """Deliver a single MailMessage and return a structured MailResult."""
