"""
Account Settings routes — self-service profile, career, security, and account deletion.
Routes:
  - GET  /settings        — Render settings.html for current_user (guest -> /login)
  - POST /settings        — Update profile/career or email/password (role is read-only)
  - POST /settings/delete — Permanently delete current_user's account, session.clear(), redirect /
"""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.controllers.user_controller import UserController
from app.middleware.auth_middleware import get_current_user, login_required
from app.models.user import User
from app.services.cloudinary_service import upload_avatar_image, upload_resume_pdf
from app.services.mail_service import get_mail_service

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/settings", methods=["GET"])
@login_required
def settings_page():
    """Render the authenticated user's settings page."""
    return render_template("settings.html")


@settings_bp.route("/settings", methods=["POST"])
@login_required
def settings_update():
    """Handle Profile & Career or Email & Password updates for current_user."""
    user = get_current_user()
    data = request.form.to_dict()
    form_type = (data.get("form_type") or "profile").strip().lower()

    if form_type == "security":
        result = UserController.update_security_settings(user.id, data)
    else:
        avatar_file = request.files.get("avatar_file")
        if avatar_file and avatar_file.filename:
            upload_res = upload_avatar_image(avatar_file)
            if not upload_res["success"]:
                flash(upload_res["error"], "error")
                return redirect(url_for("settings.settings_page"))
            data["avatar_url"] = upload_res["url"]

        resume_file = request.files.get("resume_file")
        if resume_file and resume_file.filename:
            cv_res = upload_resume_pdf(resume_file)
            if not cv_res["success"]:
                flash(cv_res["error"], "error")
                return redirect(url_for("settings.settings_page"))
            data["resume_url"] = cv_res["url"]

        result = UserController.update_profile_settings(user.id, data)

    if result["success"]:
        if form_type == "security" and result["message"] != "No changes were made.":
            refreshed = User.get_by_id(user.id)
            mail_service = get_mail_service()
            if refreshed and mail_service.is_ready():
                mail_service.send_security_alert_email(
                    to_email=refreshed.email,
                    name=refreshed.name,
                    summary=result["message"],
                )
        flash(result["message"], "success")
    else:
        flash(result["error"], "error")

    return redirect(url_for("settings.settings_page"))


@settings_bp.route("/settings/delete", methods=["POST"])
@login_required
def settings_delete_account():
    """Permanently delete the authenticated user's own account and clear session."""
    user = get_current_user()
    result = UserController.delete_own_account(user.id)

    if not result["success"]:
        flash(result["error"], "error")
        return redirect(url_for("settings.settings_page"))

    session.clear()
    flash(result["message"], "success")
    return redirect(url_for("index"))
