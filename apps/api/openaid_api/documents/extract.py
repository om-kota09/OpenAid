"""Run the sandboxed extractor with CPU, memory, file-size and time limits.

Limits applied here: CPU seconds, address space, no file writes (RLIMIT_FSIZE 0), few open
files, an empty environment, and a wall-clock timeout. Not applied here: network isolation
and a separate user or container. Those need the hosting platform (a network-less worker
container) and are listed as launch prerequisites in docs/DECISIONS.md D-025.
"""

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass

try:
    import resource
except ImportError:  # Windows: no rlimits, so extraction refuses rather than run unsandboxed.
    resource = None  # type: ignore[assignment]


@dataclass(frozen=True)
class Extraction:
    ok: bool
    code: str | None = None
    pages: list[dict] | None = None


def _limits(cpu_seconds: int, memory_mb: int):
    def apply() -> None:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        memory = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    return apply


OCR_LANGUAGES = re.compile(r"^[a-z_]{3,8}(\+[a-z_]{3,8}){0,4}$")


def ocr_engine(languages: str | None) -> str | None:
    """Path of the Tesseract binary when OCR is configured and installed, else None."""
    if not languages or not OCR_LANGUAGES.match(languages):
        return None
    return shutil.which("tesseract")


def extract(
    data: bytes,
    kind: str,
    *,
    max_pages: int,
    timeout_seconds: int,
    memory_mb: int,
    ocr_languages: str | None = None,
) -> Extraction:
    argv = [sys.executable, "-I", "-m", "openaid_api.documents.sandbox", kind, str(max_pages)]
    if kind in ("png", "jpeg"):
        engine = ocr_engine(ocr_languages)
        if engine is None:
            # No OCR engine: say so instead of returning an empty explanation.
            return Extraction(False, "ocr_unavailable")
        argv += [engine, str(ocr_languages)]
    if resource is None:
        return Extraction(False, "sandbox_unavailable")
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, input is data on stdin
            argv,
            input=data,
            capture_output=True,
            timeout=timeout_seconds,
            env={},
            preexec_fn=_limits(timeout_seconds, memory_mb),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return Extraction(False, "processing_timeout")
    if proc.returncode != 0:
        # Killed by a resource limit, or crashed: treat as a file we cannot process.
        return Extraction(False, "processing_limit")
    try:
        result = json.loads(proc.stdout)
    except ValueError:
        return Extraction(False, "processing_limit")
    if not result.get("ok"):
        return Extraction(False, str(result.get("code", "malformed_file")))
    return Extraction(True, pages=result["pages"])
