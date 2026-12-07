"""Private local storage for uploaded files: random names, owner-only permissions.

Objects are addressed only by a random key held in the job row; nothing is served from
this directory directly. Swap for a private object store in hosted environments.
"""

import os
import secrets
import time
from pathlib import Path


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root) / "objects"
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.root, 0o700)

    def _path(self, key: str) -> Path:
        if len(key) != 32 or not all(c in "0123456789abcdef" for c in key):
            raise ValueError("invalid object key")
        return self.root / key

    def put(self, data: bytes) -> str:
        key = secrets.token_hex(16)
        fd = os.open(self._path(key), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        """Idempotent: deleting a missing object is not an error."""
        self._path(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def keys_older_than(self, seconds: float) -> list[str]:
        cutoff = time.time() - seconds
        return [p.name for p in self.root.iterdir() if p.is_file() and p.stat().st_mtime < cutoff]
