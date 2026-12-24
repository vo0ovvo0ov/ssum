"""Data sources. Each returns a list of raw items:
{id, title, org, date (YYYY-MM-DD), url, teaser}
Bodies are fetched lazily with fetch_body(item).

License note: korea.kr / mohw.go.kr texts are KOGL type 2 (attribution, NO commercial use).
Raw text is only used as input for summarising. It must never be published as is.
"""
import datetime as dt
import html
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

UA = {"User-Agent": "Mozilla/5.0 (compatible; info-digest-bot/1.0)"}


def _get(url, timeout=30, tries=4):
    last = None
    for n in range(tries):
        time.sleep(1.5 * n + 0.7)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="ignore")
        except Exception as e:
            last = e
    raise last


def _text(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def korea_press(pages=5, since=None, max_pages=30):
    """Press release list, newest first. With `since` (YYYY-MM-DD), keep paging until the list
    reaches releases older than that date (catch-up after missed runs), up to max_pages."""
    items = []
    last = pages if not since else max_pages
    for p in range(1, last + 1):
        url = f"https://www.korea.kr/briefing/pressReleaseList.do?pageIndex={p}"
        if since:
            url += f"&startDate={since}&endDate={dt.date.today().isoformat()}"
        page = _get(url)
        found = 0
        oldest = None
        for m in re.finditer(r'<a href="([^"]*pressReleaseView\.do\?newsId=(\d+)[^"]*)"[^>]*>(.*?)</a>', page, re.S):
            nid = m.group(2)
            block = _text(m.group(3))
            title = block.split("\n")[0].strip()
            d = re.search(r"(\d{4})\.(\d{2})\.(\d{2})", block[-40:])
            date = f"{d.group(1)}-{d.group(2)}-{d.group(3)}" if d else ""
            if date:
                oldest = date if not oldest or date < oldest else oldest
            found += 1
            items.append({
                "id": f"kr{nid}",
                "title": title,
                "org": "",
                "date": date,
                "url": f"https://www.korea.kr/briefing/pressReleaseView.do?newsId={nid}",
                "teaser": block[:1500],
            })
        if not found or (since and oldest and oldest < since):
            break
    seen, out = set(), []
    for it in items:
        if it["id"] not in seen and (not since or not it["date"] or it["date"] >= since):
            seen.add(it["id"])
            out.append(it)
    return out


def mohw_rss():
    xml = _get("https://www.mohw.go.kr/rss/board.es?mid=a10503000000&bid=0027")
    root = ET.fromstring(xml.strip())
    out = []
    for i in root.iter("item"):
        link = i.findtext("link") or ""
        m = re.search(r"list_no=(\d+)", link)
        if not m:
            continue
        try:
            d = parsedate_to_datetime(i.findtext("pubDate")).strftime("%Y-%m-%d")
        except Exception:
            d = ""
        out.append({
            "id": f"mw{m.group(1)}",
            "title": (i.findtext("title") or "").strip(),
            "org": "보건복지부",
            "date": d,
            "url": link,
            "teaser": _text(i.findtext("description") or "")[:400],
        })
    return out


def fetch_body(item):
    page = _get(item["url"])
    if item["id"].startswith("kr"):
        s = page.find('class="article_body"')
        e = page.find('class="article_footer"', s)
        body = _text(page[s:e]) if s > 0 else ""
        if len(body) < 300:  # body lives in a doc-viewer iframe; fall back to the list lead
            body = item.get("teaser", "")
        m = re.search(r'class="info"[^>]*>\s*<span>([\d.]+)</span>\s*<span>([^<]+)</span>', page)
        if not m:
            mt = re.search(r'class="info"[^>]*>(.*?)</div>', page, re.S)
            parts = _text(mt.group(1)).split() if mt else []
            date = next((x for x in parts if re.match(r"\d{4}\.\d{2}\.\d{2}", x)), "")
            org = parts[1] if len(parts) > 1 else ""
        else:
            date, org = m.group(1), m.group(2).strip()
        item["date"] = item["date"] or date.replace(".", "-")
        item["org"] = item["org"] or org
    else:
        s = page.find('class="board_view"')
        if s < 0:
            s = page.find("view_cont")
        body = _text(page[s:s + 60000]) if s > 0 else ""
        cut = body.find("첨부파일")
        if cut > 0:
            body = body[:cut]
    item["body"] = body[:6000]
    return item


SOURCES = {"korea_press": korea_press, "mohw_rss": mohw_rss}
