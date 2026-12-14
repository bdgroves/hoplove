"""One-off (Dec 2026): bring back beers that dropped off a brewery's list
before tools/ingest/beers.py learned to keep them. Walks each
data/beers/<brewery>.yml through git history and adds every beer that was
there once but isn't now, marked retired with the last day it was seen.

    python3 tools/ingest/backfill_retired.py
"""
import subprocess, sys
from pathlib import Path
from ruamel.yaml import YAML

sys.path.insert(0, str(Path(__file__).parent))
import beers as B  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
safe = YAML(typ="safe")


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


total = 0
for path in sorted((ROOT / "data/beers").glob("*.yml")):
    if path.name == "overrides.yml":
        continue
    rel = path.relative_to(ROOT).as_posix()
    cur = safe.load(path.read_text(encoding="utf-8")) or {}
    have = {b["slug"] for b in cur.get("beers") or []}
    found = {}
    for sha in git("log", "--format=%h", "--", rel).split():   # newest first
        try:
            old = safe.load(git("show", f"{sha}:{rel}")) or {}
        except subprocess.CalledProcessError:
            continue
        for b in old.get("beers") or []:
            s = b.get("slug")
            if s and s not in have and s not in found:
                b = dict(b); b["retired"] = True; b["last_seen"] = str(old.get("retrieved") or "")
                found[s] = b
    if not found:
        continue
    B.write(cur["brewery"], (cur.get("beers") or []) + list(found.values()))
    # keep the file's own retrieved date, not today's
    text = path.read_text(encoding="utf-8")
    import re
    text = re.sub(r"^retrieved: .*$", f"retrieved: '{cur.get('retrieved')}'", text, count=1, flags=re.M)
    path.write_text(text, encoding="utf-8")
    total += len(found)
    print(f"{path.stem}: {len(found)} retired beer(s) back")
print("total", total)
