"""User feedback loop.

1. Pull responses from the Google Form's published CSV (config.feedback_csv_url).
   Column order: timestamp, site, page, type, text.
2. Store them in feedback/all.json (deduplicated).
3. Score clusters (written by the agent in feedback/clusters.json) and print what to patch.

Weighting: a feedback counts more when its site was young when it arrived, so a new site is
fixed on a single report, and an older site only on feedback many people share.
  site age at feedback <= 30 days -> weight 3.0
  site age at feedback <= 90 days -> weight 1.5
  otherwise                       -> weight 1.0
A cluster is patched when its weighted score reaches the site's threshold:
  3.0, and for sites older than 180 days max(3, 2% of that site's feedback in the last 90 days).
"틀린 정보" (wrong facts) is checked against the source every time, whatever the score.

Usage: python3 factory/feedback.py
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
FB = ROOT / "feedback"
ALL, CLUSTERS = FB / "all.json", FB / "clusters.json"
today = dt.date.today()
launched = {s["id"]: dt.date.fromisoformat(s["launched"]) for s in reg["sites"]}


def load(p, d):
    return json.loads(p.read_text()) if p.exists() else d


def parse_ts(s):
    for fmt in ("%Y. %m. %d %p %I:%M:%S", "%Y. %m. %d 오후 %I:%M:%S", "%Y. %m. %d 오전 %I:%M:%S",
                "%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    head = s.strip()[:12].replace(" ", "").rstrip(".")
    try:
        y, m, d = [int(x) for x in head.split(".")[:3]]
        return dt.date(y, m, d)
    except Exception:
        return today


def ingest():
    url = cfg.get("feedback_csv_url")
    allfb = load(ALL, [])
    if not url:
        print("feedback: feedback_csv_url not set -> nothing to pull")
        return allfb
    try:
        raw = urllib.request.urlopen(url, timeout=30).read().decode("utf-8-sig")
    except Exception as e:
        print(f"feedback: pull failed: {e}")
        return allfb
    known = {f["fid"] for f in allfb}
    rows = list(csv.reader(io.StringIO(raw)))[1:]
    added = 0
    for r in rows:
        r = (r + [""] * 5)[:5]
        ts, site, page, ftype, text = [x.strip() for x in r]
        fid = hashlib.sha1("|".join(r).encode()).hexdigest()[:12]
        if fid in known or site not in launched:
            continue
        allfb.append({"fid": fid, "date": parse_ts(ts).isoformat(), "site": site, "page": page,
                      "type": ftype, "text": text[:1000], "status": "new", "cluster": None})
        added += 1
    FB.mkdir(exist_ok=True)
    ALL.write_text(json.dumps(allfb, ensure_ascii=False, indent=1))
    print(f"feedback: {added} new, {len(allfb)} total")
    return allfb


def weight(f):
    age = (dt.date.fromisoformat(f["date"]) - launched[f["site"]]).days
    return 3.0 if age <= 30 else 1.5 if age <= 90 else 1.0


def threshold(site):
    age = (today - launched[site]).days
    if age <= 180:
        return 3.0
    recent = [f for f in load(ALL, []) if f["site"] == site
              and (today - dt.date.fromisoformat(f["date"])).days <= 90 and f["type"] != "도움됐어요"]
    return max(3.0, math.ceil(len(recent) * 0.02))


def report(allfb):
    clusters = load(CLUSTERS, {})
    helpful = {}
    for f in allfb:
        if f["type"] == "도움됐어요" and not f["text"]:
            helpful[f["page"]] = helpful.get(f["page"], 0) + 1
            f["status"] = "counted"
    ALL.write_text(json.dumps(allfb, ensure_ascii=False, indent=1)) if allfb else None
    out = {"date": today.isoformat(), "helpful_votes": helpful,
           "to_cluster": [f for f in allfb if f["status"] == "new"],
           "fact_checks": [f for f in allfb if f["type"] == "틀린 정보가 있어요" and f["status"] in ("new", "clustered")
                           and not clusters.get(f.get("cluster") or "", {}).get("status") in ("patched", "rejected")],
           "ready_to_patch": [], "waiting": []}
    for cid, c in clusters.items():
        if c.get("status") != "open":
            continue
        members = [f for f in allfb if f.get("cluster") == cid]
        score = round(sum(weight(f) for f in members), 2)
        th = threshold(c["site"])
        row = {"cluster": cid, "site": c["site"], "scope": c.get("scope"), "summary": c.get("summary"),
               "count": len(members), "score": score, "threshold": th}
        (out["ready_to_patch"] if score >= th else out["waiting"]).append(row)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    report(ingest())
