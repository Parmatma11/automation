"""Profile photo upload service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from config.settings import Settings
from core.exceptions import SignupFailure
from core.request_client import RequestClient


class UploadService:
    """Uploads profile images after account creation."""

    def __init__(self, client: RequestClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def upload_profile_photo(self, photo_path: Path) -> dict[str, Any]:
        step = "signup.upload_photo"
        if not photo_path.exists():
            raise SignupFailure("Profile photo does not exist", step=step, context={"path": str(photo_path)})

        with photo_path.open("rb") as handle:
            files = {"file": (photo_path.name, handle, self._content_type(photo_path))}
            response = self.client.post(
                self.settings.urls.upload_photo,
                step=step,
                files=files,
                expected_statuses=(200, 201, 202, 400, 401, 403, 413, 415, 422),
            )
        payload = self.client.json(response, step=step) if response.text.strip() else {}
        if response.status_code >= 400 or payload.get("error"):
            raise SignupFailure(
                "Profile photo upload failed",
                step=step,
                context={"status_code": response.status_code, "payload": payload},
            )
        return payload

    @staticmethod
    def _content_type(path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix in {".jpg", ".jpeg"}:
            return "image/jpeg"
        if suffix == ".png":
            return "image/png"
        return "application/octet-stream"
