#!/usr/bin/env python3
"""Download the pinned source fonts into sources/cache and verify their hashes."""
import hashlib, io, pathlib, sys, tomllib, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

sources = [item for file in ("recipe.toml", "recipe-bold.toml")
           for item in tomllib.loads((ROOT / file).read_text(encoding="utf-8"))["sources"].items()]
for name, s in sources:
    path = CACHE / s["file"]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != s["sha256"]:
        with urllib.request.urlopen(s["url"]) as r:
            data = r.read()
        if "member" in s:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                data = z.read(s["member"])
        if hashlib.sha256(data).hexdigest() != s["sha256"]:
            sys.exit(f"{name}: hash does not match the recipe, refusing to use it")
        path.write_bytes(data)
    print(f"ok  {name}: {s['file']}")
