"""Download PURE, a public set of 79 requirements documents, into evals/data/.

Run from any folder:  python3 evals/download_pure.py
"""

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://zenodo.org/records/1414117/files/requirements.zip?download=1"
MD5 = "bc319fe28619f6290badff328ca159dd"  # published on the Zenodo page
DATA = Path(__file__).parent / "data"


def main() -> None:
    DATA.mkdir(exist_ok=True)
    archive = DATA / "requirements.zip"
    if not archive.exists():
        print("Downloading 34 MB...")
        partial = archive.with_suffix(".part")
        urllib.request.urlretrieve(URL, partial)
        partial.rename(archive)

    # MD5 is what Zenodo publishes. It catches a broken download.
    if hashlib.md5(archive.read_bytes()).hexdigest() != MD5:
        sys.exit(f"{archive} is damaged. Delete it and run this again.")

    with zipfile.ZipFile(archive) as files:
        files.extractall(DATA / "pure")
    print(f"Ready in {DATA / 'pure'}")


if __name__ == "__main__":
    main()
