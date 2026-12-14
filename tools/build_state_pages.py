#!/usr/bin/env python3
"""Build one static page per state (plus DC) from scholarships.json, and rewrite sitemap.xml.

Run from the repo root after every change to scholarships.json:
    python3 tools/build_state_pages.py
"""
import datetime
import html
import json
import os
import re
import sys

SITE = "https://scholarshipscout.github.io"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIONAL_LIMIT = 40  # national awards shown on each state page (soonest deadlines first)

STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
          "CT": "Connecticut", "DE": "Delaware", "DC": "Washington, DC", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
          "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky",
          "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
          "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
          "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
          "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
          "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
          "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
ESSAY = {"n": ("No essay", "p-n"), "y": ("Essay", "p-y"), "?": ("Not listed", "p-q")}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def class_year(today):
    # Seniors graduate in the spring: from July on, the senior class is next year's.
    return today.year + 1 if today.month >= 7 else today.year


def esc(s):
    return html.escape(str(s), quote=True)


def fmt(d):
    dt = datetime.date.fromisoformat(d)
    return dt.strftime("%b ") + str(dt.day) + dt.strftime(", %Y")


def sort_key(x):
    return ((x.get("d") or "9999-12-31"), x["n"])


def row(x):
    e = ESSAY.get(x.get("e"), ESSAY["?"])
    due = fmt(x["d"]) if x.get("d") else (x.get("o") or "Check site")
    url = x["u"] if re.match(r"^https?://", x.get("u", "")) else "#"
    return ("<tr data-d='{d}'><td class='name'><a href='{u}' target='_blank' rel='noopener'>{n}</a>"
            "<span class='note'>{w}</span></td><td class='amt'>{a}</td><td class='due'>{due}</td>"
            "<td><span class='pill {ec}'>{el}</span></td></tr>").format(
        d=esc(x.get("d") or ""), u=esc(url), n=esc(x["n"]), w=esc(x.get("w", "")), a=esc(x.get("a", "")),
        due=esc(due), ec=e[1], el=e[0])


CSS = """:root{color-scheme:light dark;--bg:light-dark(#fafaf8,#0e0f11);--surface:light-dark(#fff,#16181b);--ink:light-dark(#111317,#f1f2f4);--mute:light-dark(#5d6370,#a3a9b5);--line:light-dark(#e5e5e1,#2a2e34);--accent:light-dark(#1d4ed8,#6b8cff);--okBg:light-dark(#e7f6ec,#163322);--ok:light-dark(#166534,#86efac);--esBg:light-dark(#fdeceb,#3a1a1a);--es:light-dark(#9f1239,#fda4af);--qBg:light-dark(#f0f1f3,#24272c);--q:light-dark(#475063,#c0c6d1)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}.wrap{max-width:1000px;margin:0 auto;padding:0 max(4vw,16px)}
header{border-bottom:1px solid var(--line)}header .wrap{display:flex;align-items:center;gap:16px;min-height:60px}
.logo{display:flex;align-items:center;gap:10px;font:700 17px "Inter Tight",Inter,sans-serif;text-decoration:none;margin-right:auto}
.mark{width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,#1d4ed8,#3b82f6);color:#fff;display:grid;place-items:center;font-size:15px}
h1,h2{font-family:"Inter Tight",Inter,sans-serif;letter-spacing:-.025em;line-height:1.1;margin:0}h1{font-size:clamp(30px,4.6vw,46px);margin-top:36px}h2{font-size:24px;margin:40px 0 12px}
.sub{color:var(--mute);font-size:17px;max-width:62ch;margin:12px 0 0}
.trust{display:flex;flex-wrap:wrap;gap:8px 18px;margin:18px 0 0;font-size:14px;color:var(--mute)}.trust span:before{content:"✓ ";color:var(--ok)}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:10px 18px;border-radius:10px;background:var(--accent);color:#fff;font:600 15px Inter,sans-serif;text-decoration:none;margin-top:20px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;overflow:hidden}
table{width:100%;border-collapse:collapse}th{text-align:left;font-size:13px;color:var(--mute);font-weight:500;padding:12px 14px;border-bottom:1px solid var(--line)}
td{padding:12px 14px;border-bottom:1px solid var(--line);vertical-align:top}tr:last-child td{border-bottom:0}
td.name a{font-weight:600;text-decoration:none}td.name a:hover{text-decoration:underline}.note{display:block;color:var(--mute);font-size:14px;margin-top:2px}
.amt{white-space:nowrap;font-weight:600}.due{white-space:nowrap;font-size:14px}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}.p-n{background:var(--okBg);color:var(--ok)}.p-y{background:var(--esBg);color:var(--es)}.p-q{background:var(--qBg);color:var(--q)}
.btn.line{background:transparent;color:var(--accent);border:1px solid var(--line);cursor:pointer;margin-left:6px}
.soon{margin-top:28px;border-color:var(--accent)}.soon h2{font-size:19px;margin:16px 14px 4px}
.small{color:var(--mute);font-size:14px}.states{columns:4 150px;font-size:14px;padding:0;list-style:none}.states li{margin:0 0 6px}
footer{border-top:1px solid var(--line);margin-top:56px;padding:28px 0;font-size:14px;color:var(--mute)}
@media(max-width:640px){thead{display:none}tr{display:grid;grid-template-columns:1fr auto;gap:4px 12px;padding:12px 14px;border-bottom:1px solid var(--line)}td{padding:0;border:0}td.name{grid-column:1/-1}}"""

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#1d4ed8">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Scholarship Scout">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site}/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{site}/og.png">
<script type="application/ld+json">{ld}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>{css}</style>
<script data-goatcounter="https://scholarshipscout.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<header><div class="wrap"><a class="logo" href="../"><span class="mark" aria-hidden="true">S</span>Scholarship Scout</a><a href="../#list" class="small">All scholarships</a></div></header>
<main class="wrap">
<h1>{name} Scholarships for High School Seniors, Class of {year}</h1>
<p class="sub">{nst} scholarship{s_st} just for {name} students, plus {nnat} national awards any senior can apply to, sorted by deadline. Updated {updated}.</p>
<div class="trust"><span>100% free</span><span>No sign-up: we never collect your info</span><span>Updated weekly</span></div>
<a class="btn" href="../?state={code}#list">Filter, search and track these in the full finder</a> <button class="btn line" type="button" id="share">Send this list to a friend</button>

<div class="card soon" id="soon" hidden><h2>Due in the next 30 days</h2><table><tbody></tbody></table></div>

<h2>{name} scholarships</h2>
{state_block}

<h2>National scholarships open to {name} seniors</h2>
<div class="card"><table><thead><tr><th>Scholarship</th><th>Amount</th><th>Deadline</th><th>Essay</th></tr></thead><tbody>
{nat_rows}
</tbody></table></div>
<p class="small">Showing the {nshow} national awards due soonest. <a href="../?state={code}&amp;show=us#list">See all {nnat_all} national scholarships</a>. Details change, so confirm on the provider's page before applying. Never pay to apply.</p>

<h2>Other states</h2>
<ul class="states">{state_links}</ul>
</main>
<footer><div class="wrap">Scholarship Scout is independent and student-run, not affiliated with any scholarship provider. Contact: scholarshipscoutus@gmail.com<br>More free tools: <a href="../earnspendgrow/">Earn Spend Grow</a> (budgeting and first-paycheck help) · <a href="https://gridwise-lemon.vercel.app/">Gridwise</a> (learn Excel free)</div></footer>
<script>
(function(){{var t=new Date(),k=t.getFullYear()+"-"+String(t.getMonth()+1).padStart(2,"0")+"-"+String(t.getDate()).padStart(2,"0");
document.querySelectorAll("tr[data-d]").forEach(function(r){{var d=r.getAttribute("data-d");if(d&&d<k)r.remove();}});
var e=new Date(t.getTime()+30*864e5),ek=e.getFullYear()+"-"+String(e.getMonth()+1).padStart(2,"0")+"-"+String(e.getDate()).padStart(2,"0");
var soon=[].slice.call(document.querySelectorAll("main .card:not(.soon) tr[data-d]")).filter(function(r){{var d=r.getAttribute("data-d");return d&&d<=ek;}}).sort(function(a,b){{return a.getAttribute("data-d").localeCompare(b.getAttribute("data-d"));}}).slice(0,5);
if(soon.length){{var tb=document.querySelector("#soon tbody");soon.forEach(function(r){{tb.appendChild(r.cloneNode(true));}});document.getElementById("soon").hidden=false;}}
var sb=document.getElementById("share");sb.addEventListener("click",function(){{var u=location.href.split("#")[0],m="Free list of "+document.querySelector("h1").textContent.split(",")[0]+" by deadline: "+u;
if(navigator.share){{navigator.share({{title:document.title,text:m,url:u}}).catch(function(){{}});}}else{{try{{navigator.clipboard.writeText(m);sb.textContent="Link copied. Paste it in a text!";}}catch(x){{location.href="sms:?&body="+encodeURIComponent(m);}}}}
if(window.goatcounter&&goatcounter.count)goatcounter.count({{path:"share-state",event:true}});}});}})();
</script>
</body>
</html>
"""


def main():
    today = datetime.date.today()
    data = json.load(open(os.path.join(ROOT, "scholarships.json"), encoding="utf-8"))
    live = [x for x in data if not x.get("d") or x["d"] >= today.isoformat()]
    nat_all = sorted([x for x in live if x["s"] == "US"], key=sort_key)
    nat = nat_all[:NATIONAL_LIMIT]
    year = class_year(today)
    links_for = lambda cur: "".join(
        "<li><a href='../{0}/'>{1}</a></li>".format(slug(n), esc(n)) for c, n in sorted(STATES.items(), key=lambda i: i[1]) if c != cur)
    urls = []
    for code, name in STATES.items():
        st = sorted([x for x in live if x["s"] == code], key=sort_key)
        sl = slug(name)
        url = "{}/{}/".format(SITE, sl)
        urls.append(url)
        title = "{} Scholarships for High School Seniors (Class of {}) | Scholarship Scout".format(name, year)
        desc = "{} free {} scholarships for high school seniors plus {} national awards, sorted by deadline. No sign-up, no spam.".format(
            len(st), name, len(nat_all))
        if st:
            state_block = ("<div class='card'><table><thead><tr><th>Scholarship</th><th>Amount</th><th>Deadline</th><th>Essay</th></tr></thead><tbody>\n"
                           + "\n".join(row(x) for x in st) + "\n</tbody></table></div>")
        else:
            state_block = "<p class='small'>No {} scholarships are open right now. New ones are added every week; national awards are below.</p>".format(esc(name))
        ld = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url,
                         "description": desc, "isPartOf": {"@id": SITE + "/#site"},
                         "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
                             {"@type": "ListItem", "position": 1, "name": "Scholarship Scout", "item": SITE + "/"},
                             {"@type": "ListItem", "position": 2, "name": name + " scholarships", "item": url}]}},
                        ensure_ascii=False).replace("</", "<\\/")
        page = PAGE.format(title=esc(title), desc=esc(desc), url=url, site=SITE, ld=ld, css=CSS, name=esc(name), code=code,
                           year=year, nst=len(st), s_st="" if len(st) == 1 else "s", nnat=len(nat_all),
                           updated=fmt(today.isoformat()), state_block=state_block,
                           nat_rows="\n".join(row(x) for x in nat), nshow=len(nat), nnat_all=len(nat_all),
                           state_links=links_for(code))
        os.makedirs(os.path.join(ROOT, sl), exist_ok=True)
        with open(os.path.join(ROOT, sl, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
    lastmod = today.isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          '  <url><loc>{}/</loc><lastmod>{}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>'.format(SITE, lastmod)]
    sm += ['  <url><loc>{}</loc><lastmod>{}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>'.format(u, lastmod) for u in urls]
    sm.append('  <url><loc>{}/earnspendgrow/</loc><lastmod>{}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>'.format(SITE, lastmod))
    sm.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm) + "\n")
    print("Built {} state pages, sitemap has {} URLs".format(len(urls), len(urls) + 1))


if __name__ == "__main__":
    sys.exit(main())
