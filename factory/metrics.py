"""Pull page views per site and append to metrics/history.json.
Source: GoatCounter (free) visitor-counter endpoint, which needs no API token:
  https://<code>.goatcounter.com/counter/<path>.json?start=YYYY-MM-DD
It needs two things set up once by the owner:
  1. config.goatcounter_code, and "Allow adding visitor counts on your website" turned on in
     the GoatCounter site settings (without it every page answers 404 and reads as 0).
  2. <code>.goatcounter.com allowed in the network settings of the environment the daily run uses.
Each run records the last 28 days per site, so evaluate.py reads the newest record only.
Without a code it records nothing and says so: evaluate.py then keeps every site alive.
Usage: python3 factory/metrics.py
"""
import datetime as dt
import json
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
HIST = ROOT / "metrics" / "history.json"
WINDOW = 28


def base_path():
    # base_url like https://vo0ovvo0ov.github.io/ssum -> "/ssum"
    return urllib.parse.urlparse(cfg["base_url"]).path.rstrip("/")


def site_pages(site_id):
    d = REPO / site_id
    for f in sorted(d.rglob("index.html")):
        rel = f.parent.relative_to(REPO).as_posix()
        yield f"{base_path()}/{rel}/"


def count(code, path, start):
    url = (f"https://{code}.goatcounter.com/counter/{urllib.parse.quote(path, safe='')}.json"
           f"?start={start}")
    try:
        data = json.loads(urllib.request.urlopen(url, timeout=30).read())
    except urllib.error.HTTPError as e:
        if e.code == 404:  # page never visited in the window (or counter setting off)
            return 0
        raise
    return int(str(data.get("count", "0")).replace(",", "").replace(" ", "") or 0)


def main():
    code = cfg.get("goatcounter_code")
    if not code:
        print("metrics: goatcounter_code not set -> no data (sites are not judged)")
        return
    today = dt.date.today()
    start = today - dt.timedelta(days=WINDOW)
    per_site, per_page, nonzero = {}, {}, 0
    try:
        for s in reg["sites"]:
            if s["status"] == "killed":
                continue
            total = 0
            for path in site_pages(s["id"]):
                n = count(code, path, start)
                total += n
                if n:
                    per_page[path] = n
                    nonzero += 1
                time.sleep(0.3)  # GoatCounter allows 4 requests per second
            per_site[s["id"]] = total
    except Exception as e:
        print(f"metrics: fetch failed ({e}); nothing recorded today")
        return
    if not nonzero:
        print("metrics: every page read 0. If this lasts more than a few days, check that "
              "'Allow adding visitor counts on your website' is on in GoatCounter.")
    hist = json.loads(HIST.read_text()) if HIST.exists() else {}
    hist[today.isoformat()] = {"window_days": WINDOW, "sites": per_site,
                               "top_pages": dict(sorted(per_page.items(), key=lambda x: -x[1])[:30])}
    HIST.parent.mkdir(exist_ok=True)
    HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1))
    print("metrics:", per_site)


if __name__ == "__main__":
    main()
