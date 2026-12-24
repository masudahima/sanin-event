#!/usr/bin/env python3
"""山陰イベントカレンダー: index.html の EV データから events/<slug>.html を全件生成し、
sitemap.xml と index.html 内の EVPAGE（詳細画面→個別ページリンク）を更新する。
毎朝パトロールで EV を更新したら、このスクリプトを回してからプッシュすること。
使い方: python3 tools/gen-event-pages.py
"""
import hashlib, html, json, os, re, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://sanin-event.com"
WD = "月火水木金土日"

AREA = {  # 市町村 -> areas/<slug>.html（存在する14ページのみ）
    "益田市": "masuda", "浜田市": "hamada", "津和野町": "tsuwano", "萩市": "hagi",
    "松江市": "matsue", "境港市": "sakaiminato", "鳥取市": "tottori", "出雲市": "izumo",
    "米子市": "yonago", "隠岐の島町": "okinoshima", "大田市": "oda", "倉吉市": "kurayoshi",
    "湯梨浜町": "yurihama", "智頭町": "chizu",
}

def slug(e):
    h = hashlib.sha1(f"{e['t']}|{e['d']}|{e['p']}".encode()).hexdigest()[:10]
    return f"{e['d'].replace('-','')}-{h}"

def esc(s): return html.escape(str(s), quote=True)

def jdate(ds):
    y, m, d = map(int, ds.split("-"))
    return f"{y}年{m}月{d}日（{WD[date(y,m,d).weekday()]}）"

def short_date(ds):
    y, m, d = map(int, ds.split("-"))
    return f"{m}月{d}日（{WD[date(y,m,d).weekday()]}）"

CSS = """
*{box-sizing:border-box}body{margin:0;background:#fff8ee;color:#333;font-family:'Noto Sans JP',sans-serif;line-height:1.7}
a{color:#1780b5}header{background:#fff;border-bottom:3px solid #f2c94c;padding:12px 16px}
header a{color:#d94f30;font-weight:700;text-decoration:none;font-size:17px}
main{max-width:720px;margin:0 auto;padding:16px}
.crumb{font-size:13px;color:#777;margin:4px 0 12px}.crumb a{color:#777}
h1{font-size:24px;line-height:1.4;margin:8px 0}
.badge{display:inline-block;background:#e4572e;color:#fff;border-radius:999px;padding:2px 12px;font-size:13px;font-weight:700}
.badge.free{background:#477a2b}
.ph{margin:14px 0;text-align:center}.ph img{max-width:100%;height:auto;border-radius:12px}
.card{background:#fff;border:1px solid #f0e2c8;border-radius:14px;padding:16px;margin:14px 0}
table{width:100%;border-collapse:collapse}th{text-align:left;width:84px;color:#d94f30;vertical-align:top;padding:6px 8px 6px 0}
td{padding:6px 0;border-bottom:1px solid #f5ecd9}tr:last-child td{border-bottom:none}
.official{display:block;text-align:center;background:#1780b5;color:#fff;font-weight:700;border-radius:999px;padding:12px;text-decoration:none;margin:14px 0}
.rel{list-style:none;padding:0}.rel li{background:#fff;border:1px solid #f0e2c8;border-radius:12px;margin:8px 0;padding:10px 14px}
.rel a{text-decoration:none;color:#333;font-weight:700}.rel .d{color:#d94f30;font-size:13px;font-weight:700}
footer{max-width:720px;margin:0 auto;padding:16px;font-size:13px;color:#777}
.note{font-size:13px;color:#777}
"""

def page(e, ev, slugs):
    s = slugs[id(e)]
    city = e["a"]
    pref = e["chip"].split(" ")[0] if " " in e["chip"] else ""
    period = jdate(e["d"]) if e["d"] == e["e"] else f"{jdate(e['d'])}〜{jdate(e['e'])}"
    title = f"{e['t']}｜{city}・{short_date(e['d'])}｜山陰イベントカレンダー"
    desc = (f"{city}で{period}開催。{e['c']}")[:150]
    canon = f"{BASE}/events/{s}.html"
    ld = {
        "@context": "https://schema.org", "@type": "Event", "name": e["t"],
        "startDate": e["d"], "endDate": e["e"], "description": e["c"],
        "image": [e["img"]], "url": canon,
        "location": {"@type": "Place", "name": e["p"],
                     "address": {"@type": "PostalAddress",
                                 "addressRegion": (pref + "県") if pref else "",
                                 "addressLocality": city, "addressCountry": "JP"}},
    }
    if e.get("free") and "無料" in e["c"]:
        ld["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "JPY",
                        "url": e.get("link") or canon}
    if e.get("link"):
        ld["sameAs"] = e["link"]
    area_slug = AREA.get(city)
    crumb = '<a href="../index.html">ホーム</a> ＞ '
    if area_slug:
        crumb += f'<a href="../areas/{area_slug}.html">{esc(city)}のイベント</a> ＞ '
    crumb += esc(e["t"])
    rows = [("日時", period + (f"<br>{esc(e['time'])}" if e.get("time") else "")),
            ("会場", esc(e["p"]) + f"（{esc(e['chip'])}）"),
            ("料金", "無料" if e.get("free") else "詳細は下の説明・公式ページでご確認ください")]
    trs = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
    official = (f'<a class="official" href="{esc(e["link"])}" target="_blank" rel="noopener">公式ページを見る</a>'
                if e.get("link") else "")
    rel = [x for x in ev if x is not e and x["chip"] == e["chip"]]
    if len(rel) < 6:
        rel += [x for x in ev if x is not e and x not in rel and x["chip"].split(" ")[0] == pref]
    rel = sorted(rel, key=lambda x: x["d"])[:6]
    rel_html = ""
    if rel:
        items = "".join(
            f'<li><span class="d">{short_date(x["d"])}</span> '
            f'<a href="{slugs[id(x)]}.html">{esc(x["t"])}</a><br>'
            f'<span class="note">{esc(x["chip"])}・{esc(x["p"])}</span></li>' for x in rel)
        rel_html = f'<h2>{esc(city)}・近くのイベント</h2><ul class="rel">{items}</ul>'
    back = '<p><a href="../index.html">← 山陰イベントカレンダー トップへ</a>'
    if area_slug:
        back += f'　<a href="../areas/{area_slug}.html">{esc(city)}のイベント一覧へ</a>'
    back += "</p>"
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:type" content="article">
<meta property="og:image" content="{esc(e['img'])}">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style>
</head>
<body>
<header><a href="../index.html">山陰イベントカレンダー</a></header>
<main>
<nav class="crumb">{crumb}</nav>
<span class="badge">{esc(e['chip'])}</span>{' <span class="badge free">無料</span>' if e.get('free') else ''}
<h1>{esc(e['t'])}</h1>
<div class="ph"><img src="{esc(e['img'])}" alt="{esc(e['t'])}のチラシ・公式画像"></div>
<div class="card"><table>{trs}</table></div>
<p>{esc(e['c'])}</p>
{official}
<p class="note">※ 日時・料金などは変更になる場合があります。お出かけ前に公式情報をご確認ください。</p>
{rel_html}
{back}
</main>
<footer>
<p>山陰イベントカレンダー（sanin-event.com）は、島根県益田市に住む個人が運営しています。</p>
<p><a href="../about.html">運営者情報</a>　<a href="../contact.html">お問い合わせ</a>　<a href="../privacy.html">プライバシーポリシー</a>　<a href="../info.html">情報ください掲示板</a></p>
</footer>
</body>
</html>
"""

def main():
    idx_path = os.path.join(ROOT, "index.html")
    s = open(idx_path, encoding="utf-8").read()
    i = s.index("var EV=[") + len("var EV=")
    ev, _ = json.JSONDecoder().raw_decode(s[i:])
    slugs = {id(e): slug(e) for e in ev}
    assert len(set(slugs.values())) == len(ev), "slug重複"
    assert all(e.get("img") for e in ev), "画像なしイベントあり"
    outdir = os.path.join(ROOT, "events")
    os.makedirs(outdir, exist_ok=True)
    keep = set()
    for e in ev:
        fn = slugs[id(e)] + ".html"
        keep.add(fn)
        open(os.path.join(outdir, fn), "w", encoding="utf-8").write(page(e, ev, slugs))
    removed = 0
    for fn in os.listdir(outdir):
        if fn.endswith(".html") and fn not in keep:
            os.remove(os.path.join(outdir, fn)); removed += 1
    # sitemap: 既存の events/ を除いて再追加
    sm_path = os.path.join(ROOT, "sitemap.xml")
    sm = open(sm_path, encoding="utf-8").read()
    sm = re.sub(r"\s*<url>\s*<loc>[^<]*/events/[^<]*</loc>.*?</url>", "", sm, flags=re.S)
    entries = "".join(
        f"  <url>\n    <loc>{BASE}/events/{slugs[id(e)]}.html</loc>\n"
        f"    <changefreq>weekly</changefreq>\n    <priority>0.7</priority>\n  </url>\n"
        for e in ev)
    sm = sm.replace("</urlset>", entries + "</urlset>")
    open(sm_path, "w", encoding="utf-8").write(sm)
    # index.html: EVPAGE と詳細画面リンク（冪等）
    evpage = "/*EVPAGE-BEGIN*/var EVPAGE=" + json.dumps(
        {str(n): slugs[id(e)] for n, e in enumerate(ev)}, ensure_ascii=False) + ";/*EVPAGE-END*/\n"
    if "/*EVPAGE-BEGIN*/" in s:
        s = re.sub(r"/\*EVPAGE-BEGIN\*/.*?/\*EVPAGE-END\*/\n", evpage, s, flags=re.S)
    else:
        s = s.replace("function showDetail(i){", evpage + "function showDetail(i){", 1)
    link_js = (" if(typeof EVPAGE!=='undefined'&&EVPAGE[i])html+='<p style=\"margin:14px 0\">"
               "<a href=\"events/'+EVPAGE[i]+'.html\">このイベントの個別ページ（共有用リンク）＞</a></p>';\n")
    if "このイベントの個別ページ" not in s:
        anchor = " if(sameDay.length||sameCat.length){"
        assert anchor in s
        s = s.replace(anchor, link_js + anchor, 1)
    open(idx_path, "w", encoding="utf-8").write(s)
    print(f"events={len(ev)} removed_stale={removed} sitemap_urls={sm.count('<url>')}")

if __name__ == "__main__":
    main()
