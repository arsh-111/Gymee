"""Private file storage for photos, certificates and invoice PDFs (B3, B11).

Files are opened only through links that expire. The fake keeps files on local disk
and the API serves them at /api/v1/files with a signed, expiring link.
"""

import hashlib
import hmac
import time
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.settings import get_settings

LINK_SECONDS = 600


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes | None: ...
    def link(self, key: str, seconds: int = LINK_SECONDS) -> str: ...
    def delete(self, key: str) -> None: ...


def _signature(key: str, expires: int) -> str:
    secret = get_settings().SESSION_SECRET.encode()
    return hmac.new(secret, f"{key}:{expires}".encode(), hashlib.sha256).hexdigest()


def is_valid_link(key: str, expires: int, signature: str) -> bool:
    return expires >= int(time.time()) and hmac.compare_digest(signature, _signature(key, expires))


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not str(path).startswith(str(self.root.resolve())):
            raise ValueError("storage key escapes the storage folder")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.exists() else None

    def link(self, key: str, seconds: int = LINK_SECONDS) -> str:
        expires = int(time.time()) + seconds
        return f"/api/v1/files/{key}?expires={expires}&signature={_signature(key, expires)}"

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


@lru_cache
def get_storage() -> Storage:
    settings = get_settings()
    if settings.STORAGE_PROVIDER == "s3":
        from app.integrations.storage.s3 import S3Storage

        return S3Storage(settings.S3_ENDPOINT, settings.S3_BUCKET, settings.S3_ACCESS_KEY, settings.S3_SECRET_KEY)
    return LocalStorage(settings.STORAGE_LOCAL_DIR)
