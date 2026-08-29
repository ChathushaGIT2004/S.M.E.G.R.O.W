from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile


PROJECT_ROOT = Path(__file__).resolve().parents[3]
MEDIA_ROOT = PROJECT_ROOT / "storage" / "media"
ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _matches_image_signature(data: bytes, content_type: str) -> bool:
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    return False


def ensure_media_root() -> Path:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    return MEDIA_ROOT


def _safe_part(value: str | int) -> str:
    value = str(value).strip().replace("\\", "_").replace("/", "_")
    return "".join(ch for ch in value if ch.isalnum() or ch in {"-", "_"}) or "item"


async def save_image_upload(
    upload: UploadFile,
    *,
    relative_dir: str,
    stem: str = "image",
) -> str:
    content_type = (upload.content_type or "").lower()
    suffix = ALLOWED_IMAGE_TYPES.get(content_type)
    if suffix is None:
        raise HTTPException(
            status_code=400,
            detail="Only PNG, JPEG and WEBP images are allowed.",
        )

    data = await upload.read(MAX_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be 5 MB or smaller.")
    if not _matches_image_signature(data, content_type):
        raise HTTPException(status_code=400, detail="The uploaded file does not match its image type.")

    folder = ensure_media_root() / relative_dir
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_part(stem)}-{uuid4().hex[:16]}{suffix}"
    path = folder / filename
    path.write_bytes(data)

    relative = path.relative_to(MEDIA_ROOT).as_posix()
    return f"/media/{relative}"


def remove_media_url(url: str | None) -> None:
    if not url or not url.startswith("/media/"):
        return
    relative = url[len("/media/") :]
    path = (MEDIA_ROOT / relative).resolve()
    root = MEDIA_ROOT.resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return
    if path.is_file():
        path.unlink(missing_ok=True)


def media_path_from_url(url: str | None) -> Path | None:
    if not url or not url.startswith("/media/"):
        return None
    path = (MEDIA_ROOT / url[len("/media/") :]).resolve()
    root = MEDIA_ROOT.resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return None
    return path if path.is_file() else None
