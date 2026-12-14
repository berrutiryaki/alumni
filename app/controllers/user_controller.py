"""
UserController — HTML / web-facing controller with database connection.

Handles user-facing routes that return HTML responses (including /register).
Delegates all data operations to the SQLAlchemy User model.
"""

import os
from werkzeug.security import generate_password_hash
from app.database import db
from app.models.user import User, VALID_ROLES, ALLOWED_SELF_ROLES
from app.models.application import Application
from app.models.announcement import Announcement

PUBLIC_REGISTRATION_ROLES = ALLOWED_SELF_ROLES


class UserController:

    # ------------------------------------------------------------------
    # LOGIN — authenticate user credentials (POST /login)
    # ------------------------------------------------------------------

    @staticmethod
    def login(data: dict) -> dict:
        """
        Authenticate user by email and password using werkzeug.security.check_password_hash.
        """
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""

        if not email or not password:
            return {
                "success": False,
                "user": None,
                "error": "Please enter both your email address and password.",
            }

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            return {
                "success": False,
                "user": None,
                "error": "Invalid email or password. Please check your credentials and try again.",
            }

        return {"success": True, "user": user.to_dict(), "error": None}

    # ------------------------------------------------------------------
    # REGISTER — process registration form submission (POST /register)
    # ------------------------------------------------------------------

    @staticmethod
    def register(data: dict) -> dict:
        """
        Validate registration fields per ddd.md rules, hash password with
        werkzeug.security.generate_password_hash, and persist user.
        """
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        confirm_password = data.get("confirm_password") or ""
        requested_role = (data.get("role") or "").strip().lower()
        department = (data.get("department") or "").strip() or None
        graduation_year_raw = (str(data.get("graduation_year") or "")).strip()

        if not name or not email or not password or not confirm_password:
            return {
                "success": False,
                "user": None,
                "error": "Please fill in all required fields (Name, Email, Password, and Confirm Password).",
            }

        # Only emails whitelisted in ADMIN_EMAILS can register with the 'admin' role.
        admin_emails = [e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]
        if email in admin_emails:
            role = "admin"
        elif requested_role in PUBLIC_REGISTRATION_ROLES:
            role = requested_role
        else:
            role = "alumni"

        if password != confirm_password:
            return {
                "success": False,
                "user": None,
                "error": "Passwords do not match. Please enter matching passwords.",
            }

        if len(password) < 6:
            return {
                "success": False,
                "user": None,
                "error": "Password must be at least 6 characters long.",
            }

        graduation_year = None
        if role == "alumni" and graduation_year_raw:
            try:
                graduation_year = int(graduation_year_raw)
                if graduation_year < 1900 or graduation_year > 2100:
                    raise ValueError()
            except ValueError:
                return {
                    "success": False,
                    "user": None,
                    "error": "Graduation year must be a valid 4-digit year between 1900 and 2100.",
                }

        existing = User.query.filter_by(email=email).first()
        if existing:
            return {
                "success": False,
                "user": None,
                "error": f"Email '{email}' is already registered in the database.",
            }

        password_hash = generate_password_hash(password)

        try:
            user = User.create({
                "name": name,
                "email": email,
                "password_hash": password_hash,
                "role": role,
                "status": role,
                "department": department,
                "graduation_year": graduation_year,
            })
            return {"success": True, "user": user.to_dict(), "error": None}
        except Exception as e:
            return {"success": False, "user": None, "error": f"Database error: {str(e)}"}

    # ------------------------------------------------------------------
    # CREATE — process admin/directory form submission
    # ------------------------------------------------------------------

    @staticmethod
    def create(data: dict) -> dict:
        """
        Create a new user from form data with database uniqueness checks.
        """
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        role = (data.get("role") or data.get("status") or "student").strip().lower()
        password = data.get("password") or ""

        if not name or not email:
            return {"success": False, "user": None, "error": "Name and email are required"}

        if role not in VALID_ROLES:
            return {"success": False, "user": None, "error": f"Invalid role '{role}'"}

        existing = User.query.filter_by(email=email).first()
        if existing:
            return {"success": False, "user": None, "error": f"Email '{email}' is already registered in the database"}

        password_hash = generate_password_hash(password) if password else None

        try:
            user = User.create({
                "name": name,
                "email": email,
                "role": role,
                "status": role,
                "department": (data.get("department") or "").strip() or None,
                "graduation_year": data.get("graduation_year"),
                "password_hash": password_hash,
            })
            return {"success": True, "user": user.to_dict(), "error": None}
        except Exception as e:
            return {"success": False, "user": None, "error": f"Database error: {str(e)}"}

    # ------------------------------------------------------------------
    # READ ALL — list page
    # ------------------------------------------------------------------

    @staticmethod
    def index() -> dict:
        """
        Retrieve all users from the database.
        """
        return {"success": True, "users": User.get_all()}

    # ------------------------------------------------------------------
    # READ ONE — detail page
    # ------------------------------------------------------------------

    @staticmethod
    def show(user_id: int) -> dict:
        """
        Retrieve a single user by ID from the database.
        """
        user = User.get_by_id(user_id)
        if user is None:
            return {"success": False, "user": None, "error": f"User {user_id} not found in database"}
        return {"success": True, "user": user.to_dict(), "error": None}

    # ------------------------------------------------------------------
    # UPDATE (full replace)
    # ------------------------------------------------------------------

    @staticmethod
    def update(user_id: int, data: dict) -> dict:
        """
        Fully replace a user's fields in the database with conflict checking.
        """
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        role = (data.get("role") or data.get("status") or "student").strip().lower()

        if not name or not email:
            return {"success": False, "user": None, "error": "Name and email are required"}

        if role not in VALID_ROLES:
            return {"success": False, "user": None, "error": f"Invalid role '{role}'"}

        existing = User.query.filter_by(email=email).first()
        if existing and existing.id != user_id:
            return {"success": False, "user": None, "error": f"Email '{email}' is already in use by another user"}

        try:
            user = User.update(user_id, {
                "name": name,
                "email": email,
                "role": role,
                "status": role,
                "department": (data.get("department") or "").strip() or None,
                "graduation_year": data.get("graduation_year"),
                "password": data.get("password"),
            })
            if user is None:
                return {"success": False, "user": None, "error": f"User {user_id} not found in database"}
            return {"success": True, "user": user.to_dict(), "error": None}
        except Exception as e:
            return {"success": False, "user": None, "error": f"Database error: {str(e)}"}

    # ------------------------------------------------------------------
    # PARTIAL UPDATE
    # ------------------------------------------------------------------

    @staticmethod
    def partial_update(user_id: int, data: dict) -> dict:
        """
        Update only the provided fields of a user in the database.
        """
        email = data.get("email")
        if email:
            email = email.strip().lower()
            existing = User.query.filter_by(email=email).first()
            if existing and existing.id != user_id:
                return {"success": False, "user": None, "error": f"Email '{email}' is already in use by another user"}
            data["email"] = email

        try:
            user = User.partial_update(user_id, data)
            if user is None:
                return {"success": False, "user": None, "error": f"User {user_id} not found in database"}
            return {"success": True, "user": user.to_dict(), "error": None}
        except Exception as e:
            return {"success": False, "user": None, "error": f"Database error: {str(e)}"}

    # ------------------------------------------------------------------
    # SETTINGS — self-service profile, email/password, and account delete
    # ------------------------------------------------------------------

    @staticmethod
    def update_profile_settings(user_id: int, data: dict) -> dict:
        """
        Update personal, career, and (for non-admin users) self-selectable role fields.
        - Admin accounts cannot change their own role here (protects against accidental lockout).
        - Non-admin accounts may only switch to a role in ALLOWED_SELF_ROLES (never 'admin').
        """
        user = User.get_by_id(user_id)
        if user is None:
            return {"success": False, "error": "User not found."}

        name = (data.get("name") or "").strip()
        if not name:
            return {"success": False, "error": "Full Name cannot be empty."}

        current_role = (user.role or "student").strip().lower()
        requested_role = (data.get("role") or "").strip().lower()
        target_role = current_role

        if requested_role and requested_role != current_role:
            if current_role == "admin":
                return {
                    "success": False,
                    "error": "Administrator accounts cannot change their own role from Settings.",
                }
            if requested_role not in ALLOWED_SELF_ROLES:
                return {
                    "success": False,
                    "error": "Invalid role selection. Allowed roles are Student, Alumni, or Academician.",
                }
            target_role = requested_role

        department = (data.get("department") or "").strip() or None
        company = (data.get("company") or "").strip() or None
        job_title = (data.get("job_title") or "").strip() or None
        location = (data.get("location") or "").strip() or None
        linkedin_url = (data.get("linkedin_url") or "").strip() or None
        grad_raw = (str(data.get("graduation_year") or "")).strip()

        graduation_year = None
        if target_role == "alumni" and grad_raw:
            try:
                graduation_year = int(grad_raw)
                if graduation_year < 1900 or graduation_year > 2100:
                    raise ValueError()
            except ValueError:
                return {"success": False, "error": "Graduation year must be a valid year between 1900 and 2100."}

        update_payload = {
            "name": name,
            "department": department,
            "graduation_year": graduation_year,
            "company": company,
            "job_title": job_title,
            "location": location,
            "linkedin_url": linkedin_url,
        }
        if target_role != current_role:
            update_payload["role"] = target_role
            update_payload["status"] = target_role
        if data.get("avatar_url"):
            update_payload["avatar_url"] = data["avatar_url"]
        if data.get("resume_url"):
            update_payload["resume_url"] = data["resume_url"]

        try:
            User.partial_update(user_id, update_payload)
            return {"success": True, "message": "Your profile and career information have been updated."}
        except Exception as e:
            return {"success": False, "error": f"Database error: {str(e)}"}

    @staticmethod
    def update_security_settings(user_id: int, data: dict) -> dict:
        """
        Update email (with uniqueness validation) and/or password
        (verifying current_password with check_password_hash and hashing new_password).
        """
        user = User.get_by_id(user_id)
        if user is None:
            return {"success": False, "error": "User not found."}

        new_email = (data.get("email") or "").strip().lower()
        current_password = data.get("current_password") or ""
        new_password = data.get("new_password") or ""
        confirm_password = data.get("confirm_password") or ""

        if not new_email:
            return {"success": False, "error": "Email address cannot be empty."}

        changes = {}
        messages = []

        # 1. Email uniqueness check
        if new_email != (user.email or "").strip().lower():
            existing = User.query.filter(User.email == new_email, User.id != user_id).first()
            if existing:
                return {
                    "success": False,
                    "error": f"Email address '{new_email}' is already registered to another user.",
                }
            changes["email"] = new_email
            messages.append("Email address updated")

        # 2. Optional password change
        if current_password or new_password or confirm_password:
            if not current_password or not new_password or not confirm_password:
                return {
                    "success": False,
                    "error": "Please fill in current password, new password, and confirm password to change your password.",
                }
            if not user.check_password(current_password):
                return {
                    "success": False,
                    "error": "Current password is incorrect. Please try again.",
                }
            if len(new_password) < 6:
                return {
                    "success": False,
                    "error": "New password must be at least 6 characters long.",
                }
            if new_password != confirm_password:
                return {
                    "success": False,
                    "error": "New password and confirmation do not match.",
                }
            changes["password"] = new_password
            messages.append("Password updated successfully")

        if not changes:
            return {"success": True, "message": "No changes were made."}

        try:
            User.partial_update(user_id, changes)
            return {"success": True, "message": " · ".join(messages) + "."}
        except Exception as e:
            return {"success": False, "error": f"Database error: {str(e)}"}

    @staticmethod
    def delete_own_account(user_id: int) -> dict:
        """
        Permanently delete the authenticated user's account and clean up related foreign keys.
        """
        user = User.get_by_id(user_id)
        if user is None:
            return {"success": False, "error": "User not found."}
        try:
            Application.query.filter_by(user_id=user_id).delete()
            Announcement.query.filter_by(user_id=user_id).update({"user_id": None})
            db.session.delete(user)
            db.session.commit()
            return {"success": True, "message": "Your account has been permanently deleted."}
        except Exception as e:
            db.session.rollback()
            return {"success": False, "error": f"Failed to delete account: {str(e)}"}

    # ------------------------------------------------------------------
    # DELETE
    # ------------------------------------------------------------------

    @staticmethod
    def delete(user_id: int) -> dict:
        """
        Delete a user by ID from the database.
        """
        try:
            deleted = User.delete(user_id)
            if not deleted:
                return {"success": False, "message": f"User {user_id} not found in database"}
            return {"success": True, "message": f"User {user_id} deleted successfully"}
        except Exception as e:
            return {"success": False, "message": f"Database error: {str(e)}"}
