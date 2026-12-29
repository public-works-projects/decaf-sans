#!/usr/bin/env python3
"""Download the pinned source fonts into sources/cache and verify their hashes."""
import hashlib, io, pathlib, sys, tarfile, tomllib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

for name, s in tomllib.loads((ROOT / "recipe.toml").read_text(encoding="utf-8"))["sources"].items():
    path = CACHE / s["file"]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != s["sha256"]:
        with urllib.request.urlopen(s["url"]) as r:
            data = r.read()
        if "member" in s:
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                data = tar.extractfile(s["member"]).read()
        if hashlib.sha256(data).hexdigest() != s["sha256"]:
            sys.exit(f"{name}: hash does not match recipe.toml, refusing to use it")
        path.write_bytes(data)
    print(f"ok  {name}")
