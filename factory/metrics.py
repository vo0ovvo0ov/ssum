"""Pull page views per site and append to metrics/history.json.
Source: GoatCounter (free). Needs config.goatcounter_code and an API token saved as a network
secret for <code>.goatcounter.com (the proxy injects it; the script sends a dummy bearer).
Without it, records nothing and says so: evaluate.py then keeps every site alive.
Usage: python3 factory/metrics.py
"""
import datetime as dt
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
HIST = ROOT / "metrics" / "history.json"


def main():
    code = cfg.get("goatcounter_code")
    if not code:
        print("metrics: goatcounter_code not set -> no data (sites are not judged)")
        return
    end = dt.date.today()
    start = end - dt.timedelta(days=7)
    url = (f"https://{code}.goatcounter.com/api/v0/stats/hits?start={start}&end={end}&limit=100")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer dummy", "Content-Type": "application/json"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        print(f"metrics: fetch failed: {e}")
        return
    per_site, per_page = {}, {}
    for h in data.get("hits", []):
        path = h.get("path", "")
        parts = [p for p in path.split("/") if p]
        if "ssum" in parts:
            parts = parts[parts.index("ssum") + 1:]
        if not parts:
            continue
        n = h.get("count", 0)
        per_site[parts[0]] = per_site.get(parts[0], 0) + n
        per_page[path] = n
    hist = json.loads(HIST.read_text()) if HIST.exists() else {}
    hist[end.isoformat()] = {"window_days": 7, "sites": per_site,
                             "top_pages": dict(sorted(per_page.items(), key=lambda x: -x[1])[:30])}
    HIST.parent.mkdir(exist_ok=True)
    HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1))
    print("metrics:", per_site)


if __name__ == "__main__":
    main()
