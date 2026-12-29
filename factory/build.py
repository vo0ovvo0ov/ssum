"""Render every site in registry.json from factory/data/<id>/items.json into /<id>/ at the repo root.
Usage: python3 factory/build.py
Paused sites are still rendered (their pages keep earning); killed sites are not rendered.
"""
import datetime as dt
import html
import json
import pathlib
import shutil
import urllib.parse

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
cfg = json.loads((ROOT / "config.json").read_text())
reg = json.loads((ROOT / "registry.json").read_text())
BASE = cfg["base_url"].rstrip("/")
TODAY = dt.date.today().isoformat()
APP_LINK = '<a href="../index.html">씀씀 가계부</a>'

e = html.escape


def verify_meta():
    """Ownership tags for Google Search Console and Naver Search Advisor (config search_verification)."""
    v = cfg.get("search_verification", {})
    tags = []
    if v.get("google"):
        tags.append(f'<meta name="google-site-verification" content="{e(v["google"])}">')
    if v.get("naver"):
        tags.append(f'<meta name="naver-site-verification" content="{e(v["naver"])}">')
    return "".join(tags)


VERIFY_START, VERIFY_END = "<!-- search-verification -->", "<!-- /search-verification -->"


def stamp_root_verification():
    """The consoles check the property's home page (/ssum/index.html, written by hand), so keep the
    tags there too, between markers, without touching the rest of that page."""
    root = REPO / "index.html"
    if not root.exists():
        return
    page = root.read_text()
    block = f"{VERIFY_START}{verify_meta()}{VERIFY_END}"
    if VERIFY_START in page and VERIFY_END in page:
        new = page[:page.index(VERIFY_START)] + block + page[page.index(VERIFY_END) + len(VERIFY_END):]
    elif verify_meta():
        new = page.replace("</head>", f"{block}\n</head>", 1)
    else:
        return
    if new != page:
        root.write_text(new)
        print("index.html: search verification tags updated")

CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.75 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;color:#1d2330;background:#f6f7f9}
a{color:#1f5eff;text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:760px;margin:0 auto;padding:0 18px}
header.site{background:#fff;border-bottom:1px solid #e6e8ee}header.site .wrap{display:flex;align-items:baseline;gap:12px;padding-top:14px;padding-bottom:14px;flex-wrap:wrap}
header.site .brand{font-weight:800;font-size:19px;color:#1d2330}header.site .tag{color:#69707d;font-size:14px}
main{padding:22px 0 40px}h1{font-size:25px;line-height:1.4;margin:6px 0 10px}h2{font-size:19px;margin:28px 0 10px}
.meta{color:#69707d;font-size:14px}.card{background:#fff;border:1px solid #e6e8ee;border-radius:12px;padding:16px 18px;margin:12px 0}
.facts{display:grid;grid-template-columns:110px 1fr;gap:8px 14px;margin:0}.facts dt{color:#69707d;font-size:14px;padding-top:2px}.facts dd{margin:0;font-weight:600}
.list a.item{display:block;color:inherit}.list a.item:hover{text-decoration:none;border-color:#1f5eff}
.list .t{font-weight:700;font-size:17px;line-height:1.45}.list .s{color:#4a5160;font-size:15px;margin-top:4px}
.badge{display:inline-block;font-size:12px;font-weight:700;border-radius:999px;padding:2px 9px;margin-right:6px;background:#eef2ff;color:#1f5eff}
.badge.hot{background:#fff1f0;color:#d4380d}.badge.gray{background:#f0f1f4;color:#5b6270}
.faq dt{font-weight:700;margin-top:12px}.faq dd{margin:4px 0 0}
.ad{margin:18px 0;min-height:90px}
footer{color:#7c8290;font-size:13px;border-top:1px solid #e6e8ee;padding:20px 0 40px;background:#fff}footer p{margin:6px 0}
.chips a{display:inline-block;margin:4px 6px 0 0;font-size:14px;background:#fff;border:1px solid #e6e8ee;border-radius:999px;padding:3px 11px}
"""


def head(title, desc, url, jsonld=None):
    ga = ""
    if cfg.get("goatcounter_code"):
        ga = (f'<script data-goatcounter="https://{cfg["goatcounter_code"]}.goatcounter.com/count" '
              'async src="//gc.zgo.at/count.js"></script>')
    ads = ""
    if cfg.get("adsense_client"):
        ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client='
               f'{cfg["adsense_client"]}" crossorigin="anonymous"></script>')
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article"><meta property="og:url" content="{e(url)}">
<style>{CSS}</style>{verify_meta()}{ga}{ads}{ld}</head><body>"""


def ad_slot():
    if not cfg.get("adsense_client"):
        return ""
    return (f'<div class="ad"><ins class="adsbygoogle" style="display:block" data-ad-client="{cfg["adsense_client"]}" '
            'data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>')


def header(site, depth):
    home = "../" * depth if depth else "./"
    return (f'<header class="site"><div class="wrap"><a class="brand" href="{home}">{e(site["name"])}</a>'
            f'<span class="tag">{e(site["tagline"])}</span></div></header>')


def footer(site, others, depth):
    up = "../" * (depth + 1)
    links = " · ".join(f'<a href="{up}{o["id"]}/">{e(o["name"])}</a>' for o in others)
    app = APP_LINK.replace("../", up)
    return f"""<footer><div class="wrap">
<p>이 사이트는 정부 보도자료의 사실관계를 바탕으로 내용을 새로 정리한 요약입니다. 원문 문장을 옮기지 않았으며, 정확한 조건과 신청 방법은 반드시 각 글의 원문 링크에서 확인하세요.</p>
<p>다른 서비스: {links}{' · ' if links else ''}{app}</p>
<p>마지막 업데이트 {TODAY}</p></div></footer></body></html>"""


FB_CSS = """
.fb{background:#fff;border:1px solid #e6e8ee;border-radius:12px;padding:16px 18px;margin:26px 0}
.fb h2{margin:0 0 8px;font-size:17px}.fb .row{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.fb button{font:inherit;border:1px solid #d5d9e2;background:#fff;border-radius:999px;padding:6px 14px;cursor:pointer}
.fb button.on{background:#1f5eff;color:#fff;border-color:#1f5eff}
.fb textarea{width:100%;min-height:84px;font:inherit;border:1px solid #d5d9e2;border-radius:8px;padding:8px;margin-top:6px}
.fb .send{background:#1d2330;color:#fff;border-color:#1d2330;margin-top:8px}.fb .note{color:#7c8290;font-size:13px}
"""

FB_TYPES = ["도움됐어요", "틀린 정보가 있어요", "이해하기 어려워요", "원하는 정보가 없어요", "사용이 불편해요", "기타"]


def feedback_box(site_id, page_path):
    """Feedback widget posting to a Google Form. Rendered only when the form is configured."""
    action = cfg.get("feedback_form_action")
    ent = cfg.get("feedback_entries", {})
    if not action or not all(ent.get(k) for k in ("site", "page", "type", "text")):
        return ""
    btns = "".join(f'<button type="button" data-t="{e(t)}">{e(t)}</button>' for t in FB_TYPES)
    return f"""<style>{FB_CSS}</style><section class="fb" id="feedback"><h2>이 페이지 어떠셨나요?</h2>
<div class="row">{btns}</div>
<textarea id="fbtext" maxlength="1000" placeholder="고쳤으면 하는 점, 더 알고 싶은 내용을 적어 주세요. 개인정보(이름, 연락처)는 적지 마세요."></textarea>
<button type="button" class="send" id="fbsend">보내기</button> <span class="note" id="fbmsg">보내주신 의견으로 페이지를 고칩니다.</span></section>
<script>(function(){{var t="",b=document.querySelectorAll('.fb .row button');
b.forEach(function(x){{x.onclick=function(){{b.forEach(function(y){{y.classList.remove('on')}});x.classList.add('on');t=x.dataset.t;
if(t==="도움됐어요"){{send()}}}}}});
function send(){{var txt=document.getElementById('fbtext').value.trim();if(!t&&!txt){{return}}
var f=new URLSearchParams();f.append({json.dumps(ent["site"])},{json.dumps(site_id)});f.append({json.dumps(ent["page"])},{json.dumps(page_path)});
f.append({json.dumps(ent["type"])},t||"기타");f.append({json.dumps(ent["text"])},txt);
fetch({json.dumps(action)},{{method:"POST",mode:"no-cors",body:f}}).catch(function(){{}}).finally(function(){{
document.getElementById('fbmsg').textContent="고맙습니다. 의견이 전달됐어요.";document.getElementById('fbtext').value="";}});}}
document.getElementById('fbsend').onclick=send;}})();</script>"""


def dday(date_str):
    try:
        d = (dt.date.fromisoformat(date_str) - dt.date.today()).days
    except Exception:
        return ""
    if d < 0:
        return '<span class="badge gray">마감</span>'
    if d <= 7:
        return f'<span class="badge hot">D-{d}</span>'
    return f'<span class="badge">D-{d}</span>'


def render_item(site, it, items, others):
    tagcount = {}
    for x in items:
        for t in x.get("tags", []):
            tagcount[t] = tagcount.get(t, 0) + 1
    url = f"{BASE}/{site['id']}/{it['slug']}/"
    facts = [("대상", it.get("who")), ("내용", it.get("what")), ("금액·규모", it.get("amount")),
             ("기한", it.get("deadline_text")), ("시행일", it.get("effective_text")), ("신청 방법", it.get("how"))]
    facts_html = "".join(f"<dt>{k}</dt><dd>{e(v)}</dd>" for k, v in facts if v)
    body = "".join(f"<p>{e(p)}</p>" for p in it.get("body", []))
    faq = it.get("faq", [])
    faq_html = ""
    if faq:
        faq_html = "<h2>자주 묻는 질문</h2><dl class=\"faq\">" + "".join(
            f"<dt>{e(f['q'])}</dt><dd>{e(f['a'])}</dd>" for f in faq) + "</dl>"
    related = [x for x in items if x["id"] != it["id"] and set(x.get("tags", [])) & set(it.get("tags", []))][:5]
    if len(related) < 3:
        related += [x for x in items if x["id"] != it["id"] and x not in related][: 3 - len(related)]
    rel_html = "".join(f'<li><a href="../{x["slug"]}/">{e(x["title"])}</a></li>' for x in related)
    jsonld = [{
        "@context": "https://schema.org", "@type": "Article", "headline": it["title"],
        "description": it["summary"], "datePublished": it["date"], "dateModified": it.get("updated", it["date"]),
        "inLanguage": "ko", "mainEntityOfPage": url,
        "isBasedOn": it["source_url"],
    }]
    if faq:
        jsonld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]})
    badges = dday(it.get("deadline", "")) if it.get("deadline") else ""
    out = head(f"{it['title']} | {site['name']}", it["summary"], url, jsonld)
    out += header(site, 2)
    out += f"""<main><div class="wrap">
<div class="meta">{badges}{e(it.get('org', ''))} · 발표 {e(it['date'])}</div>
<h1>{e(it['title'])}</h1>
<p><strong>{e(it['summary'])}</strong></p>
<div class="card"><dl class="facts">{facts_html}</dl></div>
{ad_slot()}
{body}
{faq_html}
<p class="meta">출처: <a href="{e(it['source_url'])}" rel="nofollow noopener" target="_blank">{e(it.get('org', ''))} 보도자료 원문</a></p>
{feedback_box(site["id"], "/" + site["id"] + "/" + it["slug"] + "/")}
<h2>함께 보면 좋은 글</h2><ul>{rel_html}</ul>
<div class="chips">{''.join(f'<a href="../tag/{e(t)}/">#{e(t)}</a>' for t in it.get('tags', []) if tagcount.get(t, 0) >= 2)}</div>
</div></main>"""
    out += footer(site, others, 2)
    return out


def list_html(items):
    rows = []
    for it in items:
        b = dday(it["deadline"]) if it.get("deadline") else ""
        rows.append(f'<a class="item card" href="{{p}}{it["slug"]}/"><div class="meta">{b}{e(it.get("org", ""))} · {e(it["date"])}</div>'
                    f'<div class="t">{e(it["title"])}</div><div class="s">{e(it["summary"])}</div></a>')
    return rows


def render_index(site, items, others):
    url = f"{BASE}/{site['id']}/"
    upcoming = sorted([i for i in items if i.get("deadline") and i["deadline"] >= TODAY], key=lambda i: i["deadline"])
    tags = {}
    for it in items:
        for t in it.get("tags", []):
            tags[t] = tags.get(t, 0) + 1
    out = head(f"{site['name']} | {site['tagline']}", site["tagline"], url,
               {"@context": "https://schema.org", "@type": "WebSite", "name": site["name"], "url": url})
    out += header(site, 0)
    out += f'<main><div class="wrap"><h1>{e(site["tagline"])}</h1>'
    tags = {t: n for t, n in tags.items() if n >= 2}
    if tags:
        out += '<div class="chips">' + "".join(
            f'<a href="tag/{e(t)}/">#{e(t)} {n}</a>' for t, n in sorted(tags.items(), key=lambda x: -x[1])[:20]) + "</div>"
    if upcoming:
        out += "<h2>마감 임박</h2><div class=\"list\">" + "".join(r.replace("{p}", "") for r in list_html(upcoming[:5])) + "</div>"
    out += ad_slot()
    out += "<h2>최신 글</h2><div class=\"list\">" + "".join(r.replace("{p}", "") for r in list_html(items)) + "</div>"
    out += feedback_box(site["id"], "/" + site["id"] + "/")
    out += "</div></main>" + footer(site, others, 0)
    return out


def render_tag(site, tag, items, others):
    url = f"{BASE}/{site['id']}/tag/{tag}/"
    out = head(f"#{tag} 관련 소식 모음 | {site['name']}", f"{tag} 관련 정부 정책·지원 소식을 한곳에 모았습니다.", url)
    out += header(site, 2)
    out += f'<main><div class="wrap"><h1>#{e(tag)} 관련 소식</h1><div class="list">'
    out += "".join(r.replace("{p}", "../../") for r in list_html(items)) + "</div></div></main>"
    out += footer(site, others, 2)
    return out


def main():
    urls = []
    live = [s for s in reg["sites"] if s["status"] in ("active", "paused")]
    for site in live:
        others = [o for o in live if o["id"] != site["id"]]
        items = json.loads((ROOT / "data" / site["id"] / "items.json").read_text()) \
            if (ROOT / "data" / site["id"] / "items.json").exists() else []
        items.sort(key=lambda i: i["date"], reverse=True)
        out = REPO / site["id"]
        if out.exists():
            shutil.rmtree(out)
        out.mkdir()
        (out / "index.html").write_text(render_index(site, items, others))
        urls.append((f"{BASE}/{site['id']}/", TODAY))
        tagmap = {}
        for it in items:
            d = out / it["slug"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(render_item(site, it, items, others))
            urls.append((f"{BASE}/{site['id']}/{it['slug']}/", str(it.get("updated") or it["date"])[:10]))
            for t in it.get("tags", []):
                tagmap.setdefault(t, []).append(it)
        for t, its in tagmap.items():
            if len(its) < 2:
                continue  # one-item tag pages are thin content
            d = out / "tag" / t
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(render_tag(site, t, its, others))
            urls.append((f"{BASE}/{site['id']}/tag/{t}/", TODAY))
        print(f"[{site['id']}] {len(items)} items rendered")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    # item pages carry their own date, so search engines can tell new pages from unchanged ones
    # sitemap addresses must be plain ASCII: percent-encode Korean tag names and spaces
    sm += [f"<url><loc>{html.escape(urllib.parse.quote(u, safe=':/'))}</loc><lastmod>{m}</lastmod></url>"
           for u, m in urls]
    sm.append("</urlset>")
    (REPO / "sitemap.xml").write_text("\n".join(sm))
    print(f"sitemap.xml: {len(urls)} urls")
    stamp_root_verification()


if __name__ == "__main__":
    main()
