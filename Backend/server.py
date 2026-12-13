"""Compatibility entrypoint for the FastAPI backend.

Run from the repository root with ``python Backend\\server.py``.
"""

from pathlib import Path
import sys

import uvicorn

if __package__:
    from .app.main import app
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from Backend.app.main import app


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
