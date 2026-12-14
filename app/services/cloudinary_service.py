"""
Cloudinary Upload Service — PDF resume and profile avatar uploads.

Environment variables (.env / hosting dashboard):
  - CLOUDINARY_CLOUD_NAME
  - CLOUDINARY_API_KEY
  - CLOUDINARY_API_SECRET

All helpers are fail-safe: if Cloudinary credentials are missing or an upload
error occurs, they return a structured error dict instead of crashing the app.
"""

import os

try:
    import cloudinary
    import cloudinary.uploader
except ImportError:
    cloudinary = None

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_RESUME_EXTENSIONS = {".pdf"}
ALLOWED_AVATAR_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _get_cloudinary_credentials() -> tuple[str, str, str]:
    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
    api_key = os.environ.get("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.environ.get("CLOUDINARY_API_SECRET", "").strip()
    return cloud_name, api_key, api_secret


def is_cloudinary_configured() -> bool:
    """Return True if the cloudinary SDK is installed and all 3 env vars are set."""
    if cloudinary is None:
        return False
    cloud_name, api_key, api_secret = _get_cloudinary_credentials()
    return bool(cloud_name and api_key and api_secret)


def _configure_cloudinary() -> bool:
    if not is_cloudinary_configured():
        return False
    cloud_name, api_key, api_secret = _get_cloudinary_credentials()
    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )
    return True


def _get_extension(filename: str | None) -> str:
    if not filename:
        return ""
    _, ext = os.path.splitext(filename.strip())
    return ext.lower()


def _get_file_size(file_storage) -> int:
    """Measure uploaded FileStorage byte length and rewind stream to 0."""
    stream = getattr(file_storage, "stream", file_storage)
    current_pos = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(current_pos)
    if current_pos != 0:
        stream.seek(0)
    return size


def upload_resume_pdf(file_storage) -> dict:
    """
    Validate and upload a PDF CV (max 5 MB) to Cloudinary (`alumni/resumes`).
    Returns: {"success": bool, "url": str | None, "error": str | None}
    """
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return {"success": False, "url": None, "error": "No PDF file was selected."}

    ext = _get_extension(file_storage.filename)
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        return {
            "success": False,
            "url": None,
            "error": "Only PDF (.pdf) files are allowed for CV uploads.",
        }

    size = _get_file_size(file_storage)
    if size <= 0:
        return {"success": False, "url": None, "error": "The selected PDF file is empty."}
    if size > MAX_UPLOAD_BYTES:
        return {
            "success": False,
            "url": None,
            "error": "PDF file is too large. Maximum allowed size is 5 MB.",
        }

    if not _configure_cloudinary():
        return {
            "success": False,
            "url": None,
            "error": (
                "File upload service (Cloudinary) is not configured yet. "
                "Please set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET, "
                "or paste a CV link instead."
            ),
        }

    try:
        result = cloudinary.uploader.upload(
            file_storage,
            folder="alumni/resumes",
            resource_type="auto",
        )
        secure_url = result.get("secure_url")
        if not secure_url:
            return {
                "success": False,
                "url": None,
                "error": "Cloudinary did not return a file URL. Please try again.",
            }
        return {"success": True, "url": secure_url, "error": None}
    except Exception as exc:
        return {
            "success": False,
            "url": None,
            "error": f"Failed to upload PDF resume: {str(exc)}",
        }


def upload_avatar_image(file_storage) -> dict:
    """
    Validate and upload a profile photo (jpg/jpeg/png/webp, max 5 MB) to Cloudinary
    (`alumni/avatars`) cropped to 400x400 centered on face.
    Returns: {"success": bool, "url": str | None, "error": str | None}
    """
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return {"success": False, "url": None, "error": "No image file was selected."}

    ext = _get_extension(file_storage.filename)
    if ext not in ALLOWED_AVATAR_EXTENSIONS:
        return {
            "success": False,
            "url": None,
            "error": "Only image files (.jpg, .jpeg, .png, .webp) are allowed for profile photos.",
        }

    size = _get_file_size(file_storage)
    if size <= 0:
        return {"success": False, "url": None, "error": "The selected image file is empty."}
    if size > MAX_UPLOAD_BYTES:
        return {
            "success": False,
            "url": None,
            "error": "Profile photo is too large. Maximum allowed size is 5 MB.",
        }

    if not _configure_cloudinary():
        return {
            "success": False,
            "url": None,
            "error": (
                "Profile photo upload (Cloudinary) is not configured yet. "
                "Please set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
            ),
        }

    try:
        result = cloudinary.uploader.upload(
            file_storage,
            folder="alumni/avatars",
            transformation=[{"width": 400, "height": 400, "crop": "fill", "gravity": "face"}],
        )
        secure_url = result.get("secure_url")
        if not secure_url:
            return {
                "success": False,
                "url": None,
                "error": "Cloudinary did not return an image URL. Please try again.",
            }
        return {"success": True, "url": secure_url, "error": None}
    except Exception as exc:
        return {
            "success": False,
            "url": None,
            "error": f"Failed to upload profile photo: {str(exc)}",
        }
