from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("CYBERNEXUS_DATA_DIR", str(BASE_DIR / "data")))
EVIDENCE_DIR = DATA_DIR / "evidence"
EXPORTS_DIR = DATA_DIR / "exports"
SAMPLE_DIR = BASE_DIR.parent / "sample_data"

for folder in (DATA_DIR, EVIDENCE_DIR, EXPORTS_DIR, SAMPLE_DIR):
    folder.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("CYBERNEXUS_SQLITE_PATH", str(DATA_DIR / "cybernexus.db")))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")
NEO4J_URI = os.getenv("NEO4J_URI", "")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

DEFAULT_OFFLINE_MODE = os.getenv("CYBERNEXUS_OFFLINE_MODE", "true").lower() in ("1", "true", "yes")
APP_VERSION = "2.0.0"
APP_TITLE = "CYBERNEXUS X"
