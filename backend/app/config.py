import truststore

truststore.inject_into_ssl()  # use the OS trust store (corporate TLS inspection)

import os  # noqa: E402
from pathlib import Path  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("MANUALMATE_DATA", BASE_DIR / "data"))
MANUAL_DIR = DATA_DIR / "manuals"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_PDF_BYTES = 150 * 1024 * 1024
FRONTEND_DIR = BASE_DIR.parent / "frontend"
DOCS_DIR = Path(
    os.environ.get("MANUALMATE_DOCS", BASE_DIR.parent)
)  # folder holding README/PROTOTYPE/STATUS .md

DATA_DIR.mkdir(parents=True, exist_ok=True)
MANUAL_DIR.mkdir(parents=True, exist_ok=True)
