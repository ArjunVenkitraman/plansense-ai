"""Write openapi.json, which the frontend turns into TypeScript types."""

import json
from pathlib import Path

from app.main import app

if __name__ == "__main__":
    Path("openapi.json").write_text(json.dumps(app.openapi(), indent=2) + "\n")
