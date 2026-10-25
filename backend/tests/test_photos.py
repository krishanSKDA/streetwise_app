import base64

from streetwise.reports.photos import MAX_PHOTO_BYTES, decoded_size, parse_photo, split_chunks

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 60
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 60


def data_url(content: bytes, declared: str = "image/jpeg") -> str:
    return f"data:{declared};base64,{base64.b64encode(content).decode()}"


def test_accepts_jpg_and_png_and_trusts_the_bytes_not_the_label() -> None:
    assert parse_photo(data_url(JPEG))[0].mime == "image/jpeg"
    assert parse_photo(data_url(PNG, declared="image/jpeg"))[0].mime == "image/png"


def test_refuses_other_file_types_even_when_labelled_as_an_image() -> None:
    gif = b"GIF89a" + b"\x00" * 60
    assert parse_photo(data_url(gif))[1] == "The photo must be a JPG or PNG image"
    assert parse_photo("data:image/gif;base64,R0lGODlh")[1] == "The photo must be a JPG or PNG image"
    assert parse_photo(42)[1] == "The photo must be a JPG or PNG image"


def test_refuses_broken_base64() -> None:
    assert parse_photo("data:image/jpeg;base64,/9j/4AAQ<script>")[0] is None


def test_refuses_photos_over_5_mb_without_decoding_them() -> None:
    too_big = data_url(JPEG + b"\x00" * MAX_PHOTO_BYTES)
    assert parse_photo(too_big)[1] == "The photo must be at most 5 MB"


def test_size_comes_from_the_base64_length() -> None:
    for content in (b"a", b"ab", b"abc", JPEG):
        assert decoded_size(base64.b64encode(content).decode()) == len(content)


def test_splits_into_chunks_that_join_back() -> None:
    chunks = split_chunks("x" * 25, size=10)
    assert [len(c) for c in chunks] == [10, 10, 5]
    assert "".join(chunks) == "x" * 25
