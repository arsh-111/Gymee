"""B11: uploaded photos are checked by content, resized and stripped of hidden data
(including GPS location) before they are stored."""

import io

from PIL import Image, UnidentifiedImageError

from app.core.errors import AppError

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
PHOTO_SIZE = 480  # Enough for the entrance screen; the device list keeps a smaller copy.


def clean_photo(data: bytes, size: int = PHOTO_SIZE) -> bytes:
    """Return a re-encoded JPEG with no metadata, or raise 422 if it is not a picture."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError("file_too_large", "Choose a picture under 8 MB.", 422, "photo")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            picture = image.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise AppError("not_a_picture", "That file is not a picture.", 422, "photo") from exc
    picture.thumbnail((size, size))
    out = io.BytesIO()
    # Saving a new image without passing exif= drops every metadata block.
    picture.save(out, format="JPEG", quality=82, optimize=True)
    return out.getvalue()
