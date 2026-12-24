import io

import pytest
from PIL import Image

from app.core.errors import AppError
from app.integrations.storage.images import clean_photo


def picture_bytes(size: tuple[int, int], mode: str = "RGB", *, with_location: bool = False) -> bytes:
    image = Image.new(mode, size)
    out = io.BytesIO()
    if with_location:
        exif = Image.Exif()
        exif[0x8825] = {1: "N", 2: (18.0, 31.0, 13.0)}  # GPS block: the photo's location
        image.save(out, format="JPEG", exif=exif)
    else:
        image.save(out, format="PNG")
    return out.getvalue()


def test_a_photo_is_resized_and_loses_its_hidden_location() -> None:
    original = picture_bytes((1200, 900), with_location=True)
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825), "the sample does carry a location"
    cleaned = Image.open(io.BytesIO(clean_photo(original)))
    assert max(cleaned.size) == 480
    assert not cleaned.getexif(), "no metadata at all is kept"


def test_a_file_that_is_not_a_picture_is_refused() -> None:
    with pytest.raises(AppError) as refused:
        clean_photo(b"%PDF-1.7 not a picture")
    assert refused.value.code == "not_a_picture"


def test_a_small_file_that_unpacks_into_a_huge_picture_is_refused_before_decoding() -> None:
    bomb = picture_bytes((8_000, 8_000), mode="1")  # 64 megapixels in a few kilobytes
    assert len(bomb) < 100_000
    with pytest.raises(AppError) as refused:
        clean_photo(bomb)
    assert refused.value.code == "file_too_large"
