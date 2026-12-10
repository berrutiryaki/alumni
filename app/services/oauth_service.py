"""
OAuth 2.0 Service — GitHub & Google social authentication via Authlib.

Environment variables (.env):
  - GITHUB_CLIENT_ID
  - GITHUB_CLIENT_SECRET
  - GOOGLE_CLIENT_ID
  - GOOGLE_CLIENT_SECRET

Callback URLs:
  - GitHub: /auth/github/callback
  - Google: /auth/google/callback
"""

import os
from authlib.integrations.flask_client import OAuth
from flask import Flask, current_app

from app.models.user import User
from app.services.mail_service import get_mail_service

oauth = OAuth()


def init_oauth(app: Flask) -> OAuth:
    """Bind Authlib OAuth to the Flask app and register GitHub and Google clients."""
    app.config["GITHUB_CLIENT_ID"] = os.environ.get("GITHUB_CLIENT_ID", "").strip()
    app.config["GITHUB_CLIENT_SECRET"] = os.environ.get("GITHUB_CLIENT_SECRET", "").strip()
    app.config["GOOGLE_CLIENT_ID"] = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    app.config["GOOGLE_CLIENT_SECRET"] = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()

    oauth.init_app(app)

    oauth.register(
        name="github",
        access_token_url="https://github.com/login/oauth/access_token",
        authorize_url="https://github.com/login/oauth/authorize",
        api_base_url="https://api.github.com/",
        client_kwargs={"scope": "read:user user:email"},
    )

    oauth.register(
        name="google",
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )

    return oauth


def is_oauth_configured(provider: str) -> bool:
    """Return True if both client_id and client_secret are configured for the provider."""
    prefix = provider.strip().upper()
    client_id = (
        os.environ.get(f"{prefix}_CLIENT_ID")
        or current_app.config.get(f"{prefix}_CLIENT_ID")
        or ""
    ).strip()
    client_secret = (
        os.environ.get(f"{prefix}_CLIENT_SECRET")
        or current_app.config.get(f"{prefix}_CLIENT_SECRET")
        or ""
    ).strip()
    return bool(client_id and client_secret)


def fetch_github_identity(token: dict) -> tuple[str | None, str | None]:
    """
    Fetch (email, name) for the authenticated GitHub user.
    Falls back to GET /user/emails when the public profile email is hidden/null.
    """
    profile_resp = oauth.github.get("user", token=token)
    profile = profile_resp.json() if profile_resp is not None else {}

    name = (profile.get("name") or profile.get("login") or "").strip() or None
    email = (profile.get("email") or "").strip().lower() or None

    if not email:
        emails_resp = oauth.github.get("user/emails", token=token)
        emails_list = emails_resp.json() if emails_resp is not None else []
        if isinstance(emails_list, list):
            primary_verified = next(
                (e.get("email") for e in emails_list if e.get("primary") and e.get("verified") and e.get("email")),
                None,
            )
            any_verified = next(
                (e.get("email") for e in emails_list if e.get("verified") and e.get("email")),
                None,
            )
            any_email = next(
                (e.get("email") for e in emails_list if e.get("email")),
                None,
            )
            chosen = primary_verified or any_verified or any_email
            if chosen:
                email = chosen.strip().lower()

    return email, name


def fetch_google_identity(token: dict) -> tuple[str | None, str | None]:
    """Extract (email, name) from the Google OpenID Connect token/userinfo response."""
    userinfo = token.get("userinfo") if isinstance(token, dict) else None
    if not userinfo:
        userinfo = oauth.google.userinfo(token=token)
    if not isinstance(userinfo, dict):
        return None, None

    email = (userinfo.get("email") or "").strip().lower() or None
    name = (userinfo.get("name") or userinfo.get("given_name") or "").strip() or None
    return email, name


def find_or_create_oauth_user(email: str, name: str | None = None) -> tuple[User, bool]:
    """
    Look up a user by normalized email.
    - If found: return (existing_user, False) without altering role or profile.
    - If not found: assign 'admin' only if email is in ADMIN_EMAILS, else 'alumni', and return (new_user, True).
    """
    normalized_email = (email or "").strip().lower()
    existing = User.query.filter_by(email=normalized_email).first()
    if existing is not None:
        return existing, False

    admin_emails = [e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]
    role = "admin" if normalized_email in admin_emails else "alumni"

    display_name = (name or "").strip() or normalized_email.split("@")[0]
    new_user = User.create({
        "name": display_name,
        "email": normalized_email,
        "role": role,
        "status": role,
        "password_hash": None,
    })

    mail_service = get_mail_service()
    if mail_service.is_ready():
        mail_service.send_welcome_email(
            to_email=new_user.email,
            name=new_user.name,
            role=new_user.role,
        )

    return new_user, True
