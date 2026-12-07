"""Collect new candidate items for every active site into pending/<site>.json.
Usage: python3 factory/fetch.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from sources import SOURCES, fetch_body  # noqa: E402

ROOT = pathlib.Path(__file__).parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    cache = {}
    (ROOT / "pending").mkdir(exist_ok=True)
    for site in reg["sites"]:
        if site["status"] != "active":
            continue
        ddir = ROOT / "data" / site["id"]
        ddir.mkdir(parents=True, exist_ok=True)
        items = load(ddir / "items.json", [])
        skipped = set(load(ddir / "skipped.json", []))
        known = {i["id"] for i in items} | skipped
        src = site["source"]
        if src not in cache:
            try:
                cache[src] = SOURCES[src]()
                print(f"source {src}: {len(cache[src])} items")
            except Exception as e:
                print(f"[{site['id']}] source {src} failed: {e}")
                cache[src] = []
        picked = []
        for raw in cache[src]:
            if raw["id"] in known:
                continue
            hay = raw["title"] + " " + raw["teaser"][:200]
            if site["include"] and not any(k in hay for k in site["include"]):
                continue
            if any(k in raw["title"] for k in site["exclude"]):
                continue
            picked.append(dict(raw))
            if len(picked) >= cfg["max_new_items_per_site_per_run"] * 2:
                break
        for p in picked:
            try:
                fetch_body(p)
            except Exception as e:
                p["body"] = ""
                print(f"[{site['id']}] body failed {p['id']}: {e}")
        (ROOT / "pending" / f"{site['id']}.json").write_text(json.dumps(picked, ensure_ascii=False, indent=1))
        print(f"[{site['id']}] {len(picked)} candidates -> pending/{site['id']}.json")


if __name__ == "__main__":
    main()
