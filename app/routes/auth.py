"""
Authentication & Registration web routes — HTML responses.
Routes:
  - GET  /register              — Render registration form (register.html)
  - POST /register              — Validate inputs, hash password, create user, auto-login & redirect to /
  - GET  /login                 — Render login form (login.html)
  - POST /login                 — Authenticate user, set session['user_id'] & redirect to /
  - POST /logout                — Clear session & redirect to /
  - GET  /forgot-password       — Request password reset link
  - GET  /reset-password/<tok>  — Set new password from signed token
  - GET  /auth/github           — Start GitHub OAuth 2.0 flow (Authlib)
  - GET  /auth/github/callback  — Handle GitHub OAuth callback
  - GET  /auth/google           — Start Google OAuth 2.0 flow (Authlib)
  - GET  /auth/google/callback  — Handle Google OAuth callback
"""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.controllers.user_controller import UserController
from app.middleware.auth_middleware import get_current_user, login_required
from app.models.user import User, ALLOWED_SELF_ROLES
from app.services.mail_service import get_mail_service
from app.services.oauth_service import (
    fetch_github_identity,
    fetch_google_identity,
    find_or_create_oauth_user,
    is_oauth_configured,
    oauth,
)
from app.services.password_reset_service import (
    request_password_reset,
    reset_password,
    verify_reset_token,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET"])
def register_form():
    """Render the user registration page."""
    return render_template("register.html", error=None, form_data={})


@auth_bp.route("/register", methods=["POST"])
def register_submit():
    """Process the registration form submission, clear old session, auto-login, and redirect to homepage."""
    data = request.form.to_dict()
    result = UserController.register(data)

    if not result["success"]:
        return render_template("register.html", error=result["error"], form_data=data), 400

    session.clear()
    session["user_id"] = result["user"]["id"]

    mail_service = get_mail_service()
    if mail_service.is_ready():
        mail_service.send_welcome_email(
            to_email=result["user"]["email"],
            name=result["user"]["name"],
            role=result["user"].get("role", "student"),
        )

    return redirect(url_for("index"))


@auth_bp.route("/login", methods=["GET"])
def login_form():
    """Render the user login page."""
    return render_template("login.html", error=None, form_data={})


@auth_bp.route("/login", methods=["POST"])
def login_submit():
    """Authenticate user credentials, clear old session, start fresh session, and redirect to homepage."""
    data = request.form.to_dict()
    result = UserController.login(data)

    if not result["success"]:
        return render_template("login.html", error=result["error"], form_data=data), 401

    session.clear()
    session["user_id"] = result["user"]["id"]
    return redirect(url_for("index"))


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    """Clear the active user session and redirect to homepage."""
    session.clear()
    return redirect(url_for("index"))


@auth_bp.route("/forgot-password", methods=["GET"])
def forgot_password_form():
    """Render the 'forgot password' request form."""
    return render_template("forgot_password.html", error=None, sent=False, form_data={})


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password_submit():
    """Email a reset link (if the account exists). Always shows the same confirmation."""
    email = (request.form.get("email") or "").strip()
    if not email:
        return render_template("forgot_password.html", error="Please enter your email address.", sent=False, form_data={}), 400

    request_password_reset(email)
    return render_template("forgot_password.html", error=None, sent=True, form_data={"email": email})


@auth_bp.route("/reset-password/<token>", methods=["GET"])
def reset_password_form(token):
    """Render the new-password form for a valid reset token."""
    user, error = verify_reset_token(token)
    if user is None:
        return render_template("reset_password.html", token=token, error=error, invalid=True), 400
    return render_template("reset_password.html", token=token, error=None, invalid=False)


@auth_bp.route("/reset-password/<token>", methods=["POST"])
def reset_password_submit(token):
    """Validate the token, set the new (hashed) password, notify the user, and redirect to /login."""
    result = reset_password(
        token,
        request.form.get("new_password", ""),
        request.form.get("confirm_password", ""),
    )
    if not result["success"]:
        invalid = result["user"] is None
        return render_template("reset_password.html", token=token, error=result["error"], invalid=invalid), 400

    user = result["user"]
    mail_service = get_mail_service()
    if mail_service.is_ready():
        mail_service.send_security_alert_email(
            to_email=user.email,
            name=user.name,
            summary="Your password was reset using a password reset link.",
        )

    session.clear()
    flash("Your password has been reset. You can now log in.", "success")
    return redirect(url_for("auth.login_form"))


# ------------------------------------------------------------------
# OAuth 2.0 — GitHub & Google (Authlib)
# ------------------------------------------------------------------


@auth_bp.route("/auth/github", methods=["GET"])
def github_login():
    """Redirect the user to GitHub OAuth consent screen."""
    if not is_oauth_configured("github"):
        flash("GitHub OAuth is not configured yet. Add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to .env.", "error")
        return redirect(url_for("auth.login_form"))

    redirect_uri = url_for("auth.github_callback", _external=True)
    return oauth.github.authorize_redirect(redirect_uri)


@auth_bp.route("/auth/github/callback", methods=["GET"])
def github_callback():
    """Exchange GitHub OAuth code for token, resolve user by email, and log them in."""
    if not is_oauth_configured("github"):
        flash("GitHub OAuth is not configured.", "error")
        return redirect(url_for("auth.login_form"))

    if request.args.get("error"):
        flash("GitHub authentication was cancelled or denied.", "error")
        return redirect(url_for("auth.login_form"))

    try:
        token = oauth.github.authorize_access_token()
        email, name = fetch_github_identity(token)
    except Exception as exc:
        flash(f"GitHub login failed: {str(exc)}", "error")
        return redirect(url_for("auth.login_form"))

    if not email:
        flash("Could not retrieve a verified email address from your GitHub account.", "error")
        return redirect(url_for("auth.login_form"))

    user, created = find_or_create_oauth_user(email=email, name=name)
    session.clear()
    session["user_id"] = user.id
    if created and (user.role or "").strip().lower() != "admin":
        session["needs_role_selection"] = True
        return redirect(url_for("auth.select_role_form"))
    if created:
        flash(f"Welcome, {user.name}! Your account was created via GitHub.", "success")
    else:
        flash(f"Signed in as {user.name} via GitHub.", "success")
    return redirect(url_for("index"))


@auth_bp.route("/auth/google", methods=["GET"])
def google_login():
    """Redirect the user to Google OAuth consent screen."""
    if not is_oauth_configured("google"):
        flash("Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env.", "error")
        return redirect(url_for("auth.login_form"))

    redirect_uri = url_for("auth.google_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@auth_bp.route("/auth/google/callback", methods=["GET"])
def google_callback():
    """Exchange Google OAuth code for token, resolve user by email, and log them in."""
    if not is_oauth_configured("google"):
        flash("Google OAuth is not configured.", "error")
        return redirect(url_for("auth.login_form"))

    if request.args.get("error"):
        flash("Google authentication was cancelled or denied.", "error")
        return redirect(url_for("auth.login_form"))

    try:
        token = oauth.google.authorize_access_token()
        email, name = fetch_google_identity(token)
    except Exception as exc:
        flash(f"Google login failed: {str(exc)}", "error")
        return redirect(url_for("auth.login_form"))

    if not email:
        flash("Could not retrieve an email address from your Google account.", "error")
        return redirect(url_for("auth.login_form"))

    user, created = find_or_create_oauth_user(email=email, name=name)
    session.clear()
    session["user_id"] = user.id
    if created and (user.role or "").strip().lower() != "admin":
        session["needs_role_selection"] = True
        return redirect(url_for("auth.select_role_form"))
    if created:
        flash(f"Welcome, {user.name}! Your account was created via Google.", "success")
    else:
        flash(f"Signed in as {user.name} via Google.", "success")
    return redirect(url_for("index"))


# ------------------------------------------------------------------
# First-Time OAuth Role Selection (/select-role)
# ------------------------------------------------------------------


@auth_bp.route("/select-role", methods=["GET"])
@login_required
def select_role_form():
    """Render the role selection card screen for newly onboarded OAuth users."""
    user = get_current_user()
    if user is not None and user.is_admin:
        session.pop("needs_role_selection", None)
        return redirect(url_for("index"))
    return render_template(
        "select_role.html",
        allowed_roles=ALLOWED_SELF_ROLES,
        error=None,
    )


@auth_bp.route("/select-role", methods=["POST"])
@login_required
def select_role_submit():
    """Validate and apply the user's chosen role from ALLOWED_SELF_ROLES."""
    user = get_current_user()
    if user is None:
        return redirect(url_for("auth.login_form"))
    if user.is_admin:
        session.pop("needs_role_selection", None)
        return redirect(url_for("index"))

    selected_role = (request.form.get("role") or "").strip().lower()
    if selected_role not in ALLOWED_SELF_ROLES:
        return (
            render_template(
                "select_role.html",
                allowed_roles=ALLOWED_SELF_ROLES,
                error="Please select a valid role (Student, Alumni, or Academician).",
            ),
            400,
        )

    update_payload = {"role": selected_role, "status": selected_role}
    grad_raw = (request.form.get("graduation_year") or "").strip()
    if selected_role == "alumni" and grad_raw:
        try:
            grad_year = int(grad_raw)
            if grad_year < 1900 or grad_year > 2100:
                raise ValueError()
            update_payload["graduation_year"] = grad_year
        except ValueError:
            return (
                render_template(
                    "select_role.html",
                    allowed_roles=ALLOWED_SELF_ROLES,
                    error="Graduation year must be a valid 4-digit year between 1900 and 2100.",
                ),
                400,
            )

    User.partial_update(user.id, update_payload)
    session.pop("needs_role_selection", None)
    flash(f"Welcome, {user.name}! Your account role is set to {selected_role.capitalize()}.", "success")
    return redirect(url_for("index"))
