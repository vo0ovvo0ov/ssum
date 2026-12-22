"""Decide what the daily run should do. Prints a JSON report; the agent acts on it (see PLAYBOOK.md).
Rules are deliberately conservative: nothing is judged before min_days_before_kill, and nothing
is judged at all without traffic data.
Usage: python3 factory/evaluate.py
"""
import datetime as dt
import json
import pathlib
import statistics

ROOT = pathlib.Path(__file__).parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
HIST = ROOT / "metrics" / "history.json"
today = dt.date.today()


def views_last(site_id, days):
    """Views in the newest record that covers at least `days` days (metrics.py records 28-day
    windows, so summing daily records would count the same visit many times)."""
    if not HIST.exists():
        return None
    hist = json.loads(HIST.read_text())
    for d in sorted(hist, reverse=True):
        rec = hist[d]
        if (today - dt.date.fromisoformat(d)).days <= 3 and rec.get("window_days", 0) >= days:
            return rec["sites"].get(site_id, 0)
    return None


def main():
    active = [s for s in reg["sites"] if s["status"] == "active"]
    report = {"date": today.isoformat(), "has_metrics": HIST.exists(), "sites": [], "actions": []}
    v28 = {}
    for s in reg["sites"]:
        if s["status"] == "killed":
            continue
        age = (today - dt.date.fromisoformat(s["launched"])).days
        v = views_last(s["id"], 28)
        v28[s["id"]] = v
        n_items = len(json.loads((ROOT / "data" / s["id"] / "items.json").read_text())) \
            if (ROOT / "data" / s["id"] / "items.json").exists() else 0
        report["sites"].append({"id": s["id"], "status": s["status"], "age_days": age, "views_28d": v, "items": n_items})
    known = [v for v in v28.values() if v is not None]
    med = statistics.median(known) if known else None
    for s in report["sites"]:
        if s["status"] != "active" or s["views_28d"] is None:
            continue
        if s["age_days"] >= cfg["min_days_before_kill"] and s["views_28d"] < 300:
            report["actions"].append({"do": "pause", "site": s["id"], "why": f"{s['age_days']}일 경과, 28일 조회 {s['views_28d']} < 300"})
        elif med and s["views_28d"] >= max(1000, 2 * med):
            report["actions"].append({"do": "analyze_winner", "site": s["id"], "why": f"28일 조회 {s['views_28d']} (중앙값 {med})"})
    last_launch = max(dt.date.fromisoformat(s["launched"]) for s in reg["sites"])
    paused_now = sum(1 for a in report["actions"] if a["do"] == "pause")
    if (today - last_launch).days >= cfg["new_site_interval_days"] and len(active) - paused_now < cfg["max_active_sites"]:
        winners = [a["site"] for a in report["actions"] if a["do"] == "analyze_winner"]
        report["actions"].append({"do": "launch_new_site", "mode": "exploit" if winners else "explore", "based_on": winners})
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
