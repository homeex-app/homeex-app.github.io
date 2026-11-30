"""Save all public exercises into data/exercises.json so the site loads them from GitHub
instead of reading every exercise from Firestore (saves the free Firestore quota).

The file carries the exercises version (settings/main.exVersion). The site uses the file
only when its version matches the live one; otherwise it falls back to Firestore.
Reads one document (settings/exlist) that the Admin page writes after every change.
Runs every 15 minutes from .github/workflows/export-exercises.yml (does nothing when the
version did not change), or by hand:
    python tools/export_exercises.py
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "exercises.json"
PROJECT = "homeex-b938a"
SITE = "https://homeex-app.github.io/"
UA = "Mozilla/5.0 (HomeEx exercises export)"
BASE = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"
DROP = {"createdAt", "updatedAt"}


def api_key():
    m = re.search(r'apiKey:"([^"]+)"', (ROOT / "index.html").read_text(encoding="utf-8"))
    return m.group(1)


def get_json(url):
    req = urllib.request.Request(url, headers={"Referer": SITE, "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def plain(v):
    """Firestore REST value -> plain JSON value (same shape the web SDK gives)."""
    if "stringValue" in v:
        return v["stringValue"]
    if "integerValue" in v:
        return int(v["integerValue"])
    if "doubleValue" in v:
        return v["doubleValue"]
    if "booleanValue" in v:
        return v["booleanValue"]
    if "nullValue" in v:
        return None
    if "arrayValue" in v:
        return [plain(x) for x in v["arrayValue"].get("values", [])]
    if "mapValue" in v:
        return {k: plain(x) for k, x in v["mapValue"].get("fields", {}).items()}
    if "timestampValue" in v:
        return v["timestampValue"]
    return None


def published(key):
    """The list the Admin page publishes in one document: (items, version)."""
    try:
        f = get_json(f"{BASE}/settings/exlist?key={key}")["fields"]
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return [], 0
        raise
    return json.loads(plain(f["json"])), int(plain(f["v"]))


def main():
    key = api_key()
    settings = get_json(f"{BASE}/settings/main?key={key}&mask.fieldPaths=exVersion")
    version = plain(settings.get("fields", {}).get("exVersion", {"integerValue": "0"})) or 0
    version = int(version)
    old = None
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            old = None
    # GitHub turns off scheduled workflows after 60 days without commits: refresh the file once a month
    stale = not old or time.time() * 1000 - (old.get("at") or 0) > 30 * 864e5
    if old and old.get("v") == version and version and not stale and "--force" not in sys.argv:
        print(f"up to date (version {version})")
        return
    items, v = published(key)
    if not items:
        print("settings/exlist is missing; keeping the old file")
        return
    version = v
    items.sort(key=lambda e: (e.get("number") if isinstance(e.get("number"), (int, float)) else 10**9, e["id"]))
    if old and old.get("v") == version and old.get("list") == items and not stale:
        print(f"no change (version {version})")
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"v": version, "at": int(time.time() * 1000), "list": items},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"saved {len(items)} exercises (version {version}) -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
