"""Compare build inputs to the deployed manifest, including on retries."""

import hashlib
import os
import re
from urllib.error import HTTPError
from urllib.request import urlopen

from .core import ROOT


def fingerprint():
    h = hashlib.sha256()
    for name in (
        "src",
        "public",
        "config/feeds.json",
        "package.json",
        "package-lock.json",
        "vite.config.ts",
        "tsconfig.json",
        "index.html",
    ):
        path = ROOT / name
        for p in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if p.is_file():
                h.update(p.relative_to(ROOT).as_posix().encode() + b"\0")
                h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


if __name__ == "__main__":
    site = os.environ["SITE_URL"].rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[\w.-]+)*", site):
        raise SystemExit("Set SITE_URL to the public Pages base URL")
    current = fingerprint()
    try:
        with urlopen(site + "/revision.txt", timeout=12) as response:
            deployed = response.read(100).decode().strip()
    except HTTPError as exc:
        if exc.code != 404:
            raise
        deployed = None
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print("changed=" + str(deployed != current).lower(), file=out)
        print("revision=" + current, file=out)
