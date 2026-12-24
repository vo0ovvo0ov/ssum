"""Collect new candidate items for every active site into pending/<site>.json.
Usage: python3 factory/fetch.py
"""
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from sources import SOURCES, fetch_body  # noqa: E402

ROOT = pathlib.Path(__file__).parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
STATE = ROOT / "data" / "fetch_state.json"  # last day each source answered, for catch-up


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    cache = {}
    state = load(STATE, {})
    today = dt.date.today()
    caught_up = {}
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
            last_ok = state.get(src)
            missed = (today - dt.date.fromisoformat(last_ok)).days if last_ok else 0
            caught_up[src] = max(1, min(missed, 3))
            try:
                if src == "korea_press" and missed > 1:
                    since = (dt.date.fromisoformat(last_ok) - dt.timedelta(days=1)).isoformat()
                    cache[src] = SOURCES[src](since=since)
                    print(f"source {src}: catch-up since {since}")
                else:
                    cache[src] = SOURCES[src]()
                print(f"source {src}: {len(cache[src])} items")
                state[src] = today.isoformat()
            except Exception as e:
                print(f"[{site['id']}] source {src} failed: {type(e).__name__}: {e}"
                      f" (last success {last_ok or 'unknown'})")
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
            if len(picked) >= cfg["max_new_items_per_site_per_run"] * 2 * caught_up[src]:
                break
        for p in picked:
            try:
                fetch_body(p)
            except Exception as e:
                p["body"] = ""
                print(f"[{site['id']}] body failed {p['id']}: {e}")
        (ROOT / "pending" / f"{site['id']}.json").write_text(json.dumps(picked, ensure_ascii=False, indent=1))
        print(f"[{site['id']}] {len(picked)} candidates -> pending/{site['id']}.json")
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
