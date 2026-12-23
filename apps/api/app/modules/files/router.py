"""Serves files from local storage through signed links that expire (B11).

Only used with the local fake storage; S3 links point at the bucket directly.
"""

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.core.errors import not_found
from app.integrations.storage import LocalStorage, get_storage, is_valid_link

router = APIRouter(tags=["files"])


@router.get("/files/{key:path}", response_class=Response)
def read_file(key: str, expires: Annotated[int, Query()], signature: Annotated[str, Query(max_length=64)]) -> Response:
    storage = get_storage()
    if not isinstance(storage, LocalStorage) or not is_valid_link(key, expires, signature):
        raise not_found("file")
    data = storage.get(key)
    if data is None:
        raise not_found("file")
    # Private: browsers may keep it for the link's life, shared caches never.
    media_type = mimetypes.guess_type(key)[0] or "application/octet-stream"
    return Response(data, media_type=media_type, headers={"Cache-Control": "private, max-age=600"})
