"""Cheap, parser-free checks run in the API before anything is stored.

The file type comes from the content signature, never from the name or the declared
Content-Type; a declared type that disagrees with the signature is rejected. PDF page
counts, encryption and malformed structure are checked later inside the sandboxed
extractor, because they need a parser.
"""

import struct
from dataclasses import dataclass

DECLARED_TYPES = {
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpeg",
    "text/plain": "text",
}


class Rejected(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message


@dataclass(frozen=True)
class Checked:
    kind: str
    pixels: int | None = None


def _png_pixels(data: bytes) -> int:
    # Signature (8) + IHDR length (4) + "IHDR" (4) + width (4) + height (4).
    if len(data) < 24 or data[12:16] != b"IHDR":
        raise Rejected("malformed_file", "This image could not be read.")
    width, height = struct.unpack(">II", data[16:24])
    return width * height


_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg_pixels(data: bytes) -> int:
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise Rejected("malformed_file", "This image could not be read.")
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        (length,) = struct.unpack(">H", data[i + 2 : i + 4])
        if length < 2:
            break
        if marker in _SOF and i + 9 <= len(data):
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width * height
        i += 2 + length
    raise Rejected("malformed_file", "This image could not be read.")


def _looks_like_text(data: bytes) -> bool:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    if "\x00" in text:
        return False
    head = text[:2048].lstrip().lower()
    # Markup can carry active content; plain text only.
    return not head.startswith(("<!doctype", "<html", "<svg", "<?xml", "<script"))


def check(data: bytes, declared_type: str, *, max_bytes: int, max_pixels: int) -> Checked:
    if not data:
        raise Rejected("empty_file", "The file is empty.")
    if len(data) > max_bytes:
        raise Rejected("file_too_large", "The file is larger than the limit.")
    declared = DECLARED_TYPES.get(declared_type.split(";")[0].strip().lower())
    if declared is None:
        raise Rejected("unsupported_type", "Only PDF, PNG, JPEG and plain text are accepted.")

    if data.startswith(b"%PDF-"):
        kind, pixels = "pdf", None
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        kind, pixels = "png", _png_pixels(data)
    elif data.startswith(b"\xff\xd8\xff"):
        kind, pixels = "jpeg", _jpeg_pixels(data)
    elif data.startswith((b"PK\x03\x04", b"Rar!", b"7z\xbc\xaf", b"\x1f\x8b", b"MZ")):
        raise Rejected("unsupported_type", "Archives and programs are not accepted.")
    elif _looks_like_text(data):
        kind, pixels = "text", None
    else:
        raise Rejected("unsupported_type", "Only PDF, PNG, JPEG and plain text are accepted.")

    if kind != declared:
        raise Rejected("type_mismatch", "The file's contents do not match its type.")
    if pixels is not None and (pixels <= 0 or pixels > max_pixels):
        raise Rejected("image_too_large", "The image has too many pixels.")
    return Checked(kind, pixels)
