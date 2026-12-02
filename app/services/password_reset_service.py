"""
Password Reset Service — signed, expiring, single-use reset tokens.

Tokens are produced with itsdangerous (bundled with Flask) and the app SECRET_KEY.
Each token embeds a fingerprint of the user's current password hash, so a token
becomes invalid as soon as the password changes (single-use) or after the TTL.
"""

from flask import current_app, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.models.user import User
from app.services.mail_service import MailService, get_mail_service

RESET_SALT = "alumni-password-reset"
RESET_TOKEN_TTL_SECONDS = 3600  # 1 hour
MIN_PASSWORD_LENGTH = 6


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt=RESET_SALT)


def _fingerprint(user: User) -> str:
    return (user.password_hash or "")[-12:]


def generate_reset_token(user: User) -> str:
    return _serializer().dumps({"uid": user.id, "fp": _fingerprint(user)})


def verify_reset_token(token: str) -> tuple[User | None, str | None]:
    """Return (user, None) for a valid token, else (None, error_message)."""
    try:
        payload = _serializer().loads(token, max_age=RESET_TOKEN_TTL_SECONDS)
    except SignatureExpired:
        return None, "This password reset link has expired. Please request a new one."
    except BadSignature:
        return None, "This password reset link is invalid."

    user = User.get_by_id(int(payload.get("uid", 0)))
    if user is None or payload.get("fp") != _fingerprint(user):
        return None, "This password reset link is invalid or has already been used."
    return user, None


def request_password_reset(email: str, mail_service: MailService | None = None) -> None:
    """
    Send a reset email if the account exists. Never reveals whether the email is
    registered (callers always show the same generic confirmation).
    """
    email = (email or "").strip().lower()
    if not email:
        return
    user = User.query.filter_by(email=email).first()
    if user is None:
        return

    service = mail_service or get_mail_service()
    if not service.is_ready():
        print("[PasswordReset] Mail provider is not configured; reset email was not sent.")
        return

    token = generate_reset_token(user)
    reset_url = url_for("auth.reset_password_form", token=token, _external=True)
    service.send_password_reset_email(
        to_email=user.email,
        name=user.name,
        reset_url=reset_url,
        expires_minutes=RESET_TOKEN_TTL_SECONDS // 60,
    )


def reset_password(token: str, new_password: str, confirm_password: str) -> dict:
    user, error = verify_reset_token(token)
    if user is None:
        return {"success": False, "error": error, "user": None}
    if len(new_password or "") < MIN_PASSWORD_LENGTH:
        return {"success": False, "error": f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.", "user": user}
    if new_password != confirm_password:
        return {"success": False, "error": "Passwords do not match.", "user": user}

    User.partial_update(user.id, {"password": new_password})
    return {"success": True, "error": None, "user": user}
