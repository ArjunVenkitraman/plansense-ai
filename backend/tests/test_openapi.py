import json
from pathlib import Path

from app.main import app


def test_openapi_file_matches_the_api() -> None:
    """The frontend builds its types from this file. To update it, run:

    uv run python -m app.export_openapi
    """
    assert json.loads(Path("openapi.json").read_text()) == app.openapi()
