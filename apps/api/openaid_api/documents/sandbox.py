"""Text extraction, run as a separate process with resource limits (see extract.py).

Reads the document from stdin and writes one JSON object to stdout. It never writes
files and is started with an empty environment. Usage: python -I -m
openaid_api.documents.sandbox <kind> <max_pages> [<tesseract path> <languages>]

Images are read by the Tesseract binary, run from here so it inherits the same limits;
it reads the image from stdin and writes text to stdout, so it writes no files either.
"""

import io
import json
import subprocess
import sys

PAGE_CHARS = 3000
LOW_TEXT = 20


def _pdf(data: bytes, max_pages: int) -> dict:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            return {"ok": False, "code": "encrypted_file"}
        count = len(reader.pages)
        if count == 0:
            return {"ok": False, "code": "malformed_file"}
        if count > max_pages:
            return {"ok": False, "code": "too_many_pages", "pages": count}
        pages = [
            {"page": i + 1, "text": (p.extract_text() or "").strip()}
            for i, p in enumerate(reader.pages)
        ]
    except (PdfReadError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return {"ok": False, "code": "malformed_file"}
    return {"ok": True, "pages": pages}


def _text(data: bytes, max_pages: int) -> dict:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"ok": False, "code": "malformed_file"}
    parts = (
        text.split("\f")
        if "\f" in text
        else [text[i : i + PAGE_CHARS] for i in range(0, max(len(text), 1), PAGE_CHARS)]
    )
    if len(parts) > max_pages:
        return {"ok": False, "code": "too_many_pages", "pages": len(parts)}
    return {"ok": True, "pages": [{"page": i + 1, "text": p.strip()} for i, p in enumerate(parts)]}


def _ocr(data: bytes, tesseract: str, languages: str) -> dict:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv; the path was resolved by the parent
            [tesseract, "stdin", "stdout", "-l", languages],
            input=data,
            capture_output=True,
            # One thread keeps it inside the CPU limit; no other environment is passed.
            env={"OMP_THREAD_LIMIT": "1"},
            check=False,
        )
    except OSError:
        return {"ok": False, "code": "ocr_unavailable"}
    if proc.returncode != 0:
        return {"ok": False, "code": "malformed_file"}
    text = proc.stdout.decode("utf-8", "replace").replace("", "").strip()
    return {"ok": True, "pages": [{"page": 1, "text": text, "ocr": True}]}


def main() -> int:
    kind, max_pages = sys.argv[1], int(sys.argv[2])
    data = sys.stdin.buffer.read()
    if kind in ("png", "jpeg"):
        result = _ocr(data, sys.argv[3], sys.argv[4])
    elif kind == "pdf":
        result = _pdf(data, max_pages)
    else:
        result = _text(data, max_pages)
    if result["ok"]:
        for page in result["pages"]:
            page["low_text"] = len(page["text"]) < LOW_TEXT
    sys.stdout.write(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
