"""Writes the OpenAPI document used to generate TypeScript contracts."""

import json
import sys
from pathlib import Path

from .main import app

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("openapi.json")
out.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
