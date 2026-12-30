#!/usr/bin/env python3
"""Rebuild index.html for the iBilik Group social media dashboard.

Facebook Pages and Instagram accounts are pulled live from the Windsor.ai API.
TikTok, RedNote, the Hemei inbox and the written findings come from static.json.

Usage:
  WINDSOR_API_KEY=xxx python build.py            # live pull + rebuild
  python build.py --local raw.json               # rebuild from a saved pull (testing)
"""
import datetime as dt
import html
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
MYT = dt.timezone(dt.timedelta(hours=8))
API = "https://connectors.windsor.ai/{connector}"

# ---------- brand mapping ----------
FB_BRAND = {
    # Hemei
    "451863398014183": "Hemei", "668659776328983": "Hemei", "1521907687666540": "Hemei",
    "1562130386973839": "Hemei", "1493852090475470": "Hemei", "1420844914453137": "Hemei",
    "1535249906329246": "Hemei", "1480470388485737": "Hemei", "1483783184817959": "Hemei",
    "1534253753101357": "Hemei", "1434290029772196": "Hemei",
    # LaBeBe
    "422054397665027": "LaBéBé", "708306212365060": "LaBéBé", "661844310346382": "LaBéBé",
    # Lilla
    "2170004053084486": "Lilla", "1368779572995782": "Lilla", "1205589639306726": "Lilla",
    "991153204077071": "Lilla", "342583625602847": "Lilla", "153370421195014": "Lilla",
    # Wonderspace & venues
    "278118898712795": "Wonderspace & venues", "1429544006917596": "Wonderspace & venues",
    "1383465844859960": "Wonderspace & venues", "941766572363047": "Wonderspace & venues",
    "766161779912198": "Wonderspace & venues", "759397727246608": "Wonderspace & venues",
    "563556890164961": "Wonderspace & venues", "122900717565213": "Wonderspace & venues",
    "100981142803609": "Wonderspace & venues",
    # Kingston
    "1380170368523708": "Kingston", "1428318203709015": "Kingston", "1517947261396979": "Kingston",
    "1504989156030876": "Kingston", "1492976610565194": "Kingston", "1343860065468675": "Kingston",
    "885744564631552": "Kingston", "526339837237205": "Kingston",
    # Swing & Pillows
    "1098210760051337": "Swing & Pillows", "101278959501714": "Swing & Pillows",
    # iBilik
    "1438670939333010": "iBilik", "1089643630889206": "iBilik", "987730857749547": "iBilik",
    "561104547335115": "iBilik", "104443408004893": "iBilik",
}
IG_BRAND = {
    "hemei_lifecarecenter": "Hemei", "hemeibukitbintang": "Hemei",
    "labebeconfinement": "LaBéBé", "labebesignature": "LaBéBé", "labebeconfinementselayang": "LaBéBé",
    "lilla_hilltop_retreat": "Lilla", "lilla_rainforest_retreat": "Lilla", "lilla_summer_retreat": "Lilla",
    "lillawaterfallretreat": "Lilla", "lillaseaviewretreatmelaka": "Lilla", "lilla_beachside_retreat": "Lilla",
    "wonderspace.event": "Wonderspace & venues", "gglasshouseatklang": "Wonderspace & venues",
    "gballroomatklang": "Wonderspace & venues", "artelierhall": "Wonderspace & venues",
    "artelierhallpoweredbyibilik": "Wonderspace & venues", "romaniahall": "Wonderspace & venues",
    "kingstonmiceevents": "Wonderspace & venues",
    "kingstonhotelsmy": "Kingston", "hotelselerakampungbuffet": "Kingston",
    "swingandpillowscoliving": "Swing & Pillows", "swingandpillowshotel": "Swing & Pillows",
    "ibilik.official": "iBilik", "whoisbibi_my": "iBilik",
}
FB_FMT = {"video_inline": "Reel/Video", "video_direct_response": "Reel/Video", "photo": "Photo",
          "album": "Album", "share": "Shared link", "multi_share": "Shared link", "link": "Shared link",
          "status": "Text"}
IG_FMT = {"REELS": "Reel/Video", "VIDEO": "Reel/Video", "IMAGE": "Photo", "CAROUSEL_ALBUM": "Carousel"}

FB_POST_FIELDS = ["account_id", "account_name", "post_id", "post_created_time", "type", "permalink_url",
                  "post_impressions", "post_impressions_paid", "post_reactions_no_shares",
                  "post_comments_with_reply", "post_activity_by_action_type_share", "post_message"]
FB_MONTH_FIELDS = ["account_id", "account_name", "year_month", "page_impressions_organic", "page_follows"]
IG_POST_FIELDS = ["account_name", "media_id", "timestamp", "media_type", "media_permalink",
                  "media_views", "media_engagement", "media_shares", "media_caption"]
IG_FOL_FIELDS = ["account_name", "followers_count"]


def windsor(connector, fields, key, tries=8, **params):
    q = {"api_key": key, "fields": ",".join(fields), **params}
    url = API.format(connector=connector) + "?" + urllib.parse.urlencode(q)
    last = None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=600) as r:
                body = json.loads(r.read().decode("utf-8"))
            rows = body.get("data", body) if isinstance(body, dict) else body
            if not isinstance(rows, list):
                raise ValueError(f"unexpected response: {str(body)[:300]}")
            print(f"  {connector}: {len(rows)} rows", flush=True)
            return rows
        except Exception as e:  # Windsor returns 400 while a large pull is still being prepared; retry
            last = e
            detail = ""
            if hasattr(e, "read"):
                try:
                    detail = e.read().decode("utf-8", "replace")[:200]
                except Exception:
                    pass
            print(f"  {connector} attempt {attempt + 1} failed: {e} {detail}", flush=True)
            time.sleep(min(30 * (attempt + 1), 120))
    raise SystemExit(f"Windsor pull failed for {connector}: {last}")


def n(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def myt(ts):
    t = dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    return t.astimezone(MYT)


def clean(s, k=140):
    return html.unescape(" ".join((s or "").split()))[:k]


def posts_from(raw, start, end):
    posts, seen = [], set()
    for r in raw["fb_posts"]:
        if r.get("type") in ("profile_media", "cover_photo") or not r.get("post_created_time"):
            continue
        if r["post_id"] in seen:
            continue
        seen.add(r["post_id"])
        t = myt(r["post_created_time"])
        d = t.strftime("%Y-%m-%d")
        if not (start <= d <= end):
            continue
        imp, paid = n(r.get("post_impressions")), n(r.get("post_impressions_paid"))
        posts.append(dict(p="FB", brand=FB_BRAND.get(str(r["account_id"]), "Others"),
                          acct=html.unescape(r.get("account_name") or ""), d=d, m=t.month,
                          f=FB_FMT.get(r.get("type"), "Other"), cap=clean(r.get("post_message")),
                          url=html.unescape(r.get("permalink_url") or "") or (f"https://www.facebook.com/{r['post_id']}" if r.get("post_id") else ""), v=max(imp - paid, 0), vp=paid,
                          e=n(r.get("post_reactions_no_shares")) + n(r.get("post_comments_with_reply"))
                          + n(r.get("post_activity_by_action_type_share")),
                          c=n(r.get("post_comments_with_reply")), s=None))
    for r in raw["ig_posts"]:
        if not r.get("media_type") or not r.get("timestamp"):
            continue
        t = myt(r["timestamp"])
        d = t.strftime("%Y-%m-%d")
        if not (start <= d <= end):
            continue
        u = r.get("account_name") or ""
        posts.append(dict(p="IG", brand=IG_BRAND.get(u, "Others"), acct=u, d=d, m=t.month,
                          f=IG_FMT.get(r["media_type"], "Other"), cap=clean(r.get("media_caption")),
                          url=r.get("media_permalink") or "", v=n(r.get("media_views")), vp=0,
                          e=n(r.get("media_engagement")), s=n(r.get("media_shares"))))
    return posts


HIST_DIR = os.path.join(ROOT, "data")
HEMEI_AD_ACCOUNT = "1525425864766215"
INBOX_FIELDS = ["date", "actions_onsite_conversion_messaging_first_reply",
                "actions_onsite_conversion_messaging_conversation_started_7d", "spend"]


def inbox_from(rows, year):
    """Monthly new messaging contacts / conversations / spend from daily Meta Ads rows."""
    m = [dict(month=i + 1, new=0, conv=0, spend=0.0) for i in range(12)]
    for r in rows or []:
        d = str(r.get("date") or "")
        if not d.startswith(str(year)):
            continue
        x = m[int(d[5:7]) - 1]
        x["new"] += int(r.get("actions_onsite_conversion_messaging_first_reply") or 0)
        x["conv"] += int(r.get("actions_onsite_conversion_messaging_conversation_started_7d") or 0)
        x["spend"] = round(x["spend"] + float(r.get("spend") or 0), 2)
    return m


def inbox_days(rows, year, asof):
    """New messaging contacts per day of the report year (index 0 = 1 Jan), for day-level date ranges."""
    if not rows:
        return None
    n = (asof - dt.date(year, 1, 1)).days + 1
    v = [0] * max(n, 0)
    for r in rows:
        d = str(r.get("date") or "")[:10]
        if not d.startswith(str(year)):
            continue
        i = (dt.date.fromisoformat(d) - dt.date(year, 1, 1)).days
        if 0 <= i < n:
            v[i] += int(r.get("actions_onsite_conversion_messaging_first_reply") or 0)
    return dict(y=year, v=v)


def load_hist(y):
    fn = os.path.join(HIST_DIR, f"hist_{y}.json")
    return json.load(open(fn, encoding="utf-8")) if os.path.exists(fn) else None


def pull_hist(y, key, today):
    """Closed years are pulled once and kept in data/hist_<year>.json."""
    notes, raw = [], dict(fb_posts=[], ig_posts=[])
    fb_from = max(dt.date(y, 1, 1), today - dt.timedelta(days=729))
    if fb_from <= dt.date(y, 12, 31):
        if fb_from > dt.date(y, 1, 1):
            notes.append(f"Facebook: Meta only keeps post insights for 2 years, so posts before {fb_from:%-d %b %Y} are missing.")
        try:
            raw["fb_posts"] = windsor("facebook_organic", FB_POST_FIELDS, key, tries=4,
                                      date_from=fb_from.isoformat(), date_to=f"{y}-12-31")
        except SystemExit as e:
            notes.append(f"Facebook: pull failed ({e}).")
    else:
        notes.append("Facebook: Meta only keeps post insights for the last 2 years, so this year isn't available.")
    try:
        raw["ig_posts"] = windsor("instagram", IG_POST_FIELDS, key, tries=4,
                                  date_from=f"{y}-01-01", date_to=f"{y}-12-31")
    except SystemExit as e:
        notes.append(f"Instagram: pull failed ({e}).")
    posts = posts_from(raw, f"{y}-01-01", f"{y}-12-31")
    for p in posts:
        p["cap"] = (p.get("cap") or "")[:90]
    os.makedirs(HIST_DIR, exist_ok=True)
    json.dump(dict(year=y, pulled=today.isoformat(), notes=notes, posts=posts),
              open(os.path.join(HIST_DIR, f"hist_{y}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"history {y}: {len(posts)} posts saved; notes: {notes}", flush=True)


URL_PRE = ["https://www.facebook.com/", "https://www.instagram.com/", "https://www.tiktok.com/",
           "https://www.rednote.com/explore/", "https://www.lemon8-app.com/"]
FMTS = []


def pack(posts):
    """Compact rows so the page stays light on phones: [acct, brand, day, format, caption, url, v, vp, e]."""
    accts, brands, fmts, rows = [], [], [], []
    base = dt.date(2020, 1, 1)
    def ix(lst, v):
        if v not in lst:
            lst.append(v)
        return lst.index(v)
    aidx, bidx, fidx = {}, {}, {}
    for p in sorted(posts, key=lambda p: p["d"]):
        ak = (p["p"], p["acct"])
        if ak not in aidx:
            aidx[ak] = len(accts); accts.append(list(ak))
        if p["brand"] not in bidx:
            bidx[p["brand"]] = len(brands); brands.append(p["brand"])
        if p["f"] not in fidx:
            fidx[p["f"]] = len(fmts); fmts.append(p["f"])
        u = p.get("url") or ""
        for i, pre in enumerate(URL_PRE):
            if u.startswith(pre):
                u = f"{i}|{u[len(pre):]}"
                break
        u = u.replace("&xsec_source=pc_user", "")
        cap = (p.get("cap") or "")[:70]
        rows.append([aidx[ak], bidx[p["brand"]], (dt.date.fromisoformat(p["d"]) - base).days, fidx[p["f"]],
                     cap, u, p.get("v"), p.get("vp") or 0, p.get("e")])
    return dict(accts=accts, brands=brands, fmts=fmts, rows=rows)


def build(raw, year, asof):
    static = json.load(open(os.path.join(ROOT, "static.json"), encoding="utf-8"))
    start, end = f"{year}-01-01", asof.strftime("%Y-%m-%d")
    posts = posts_from(raw, start, end)
    years = [year - 2, year - 1, year]
    hist_notes = {}
    for y in years[:-1]:
        h = load_hist(y)
        if h:
            posts += h["posts"]
            hist_notes[str(y)] = h.get("notes", [])
    # static TikTok / RedNote posts only when they belong to the reporting year
    posts += [p for p in static["posts"] if f"{years[0]}-01-01" <= p["d"] <= end]
    for p in posts:
        p["y"] = int(p["d"][:4])

    accounts = list(static["accounts"])
    # Facebook Pages: every Page in the monthly pull, followers = latest non-zero follows
    fol, names, hemei_hist = {}, {}, {}
    for r in raw["fb_month"]:
        aid = str(r["account_id"])
        names[aid] = html.unescape(r.get("account_name") or aid)
        f = n(r.get("page_follows"))
        ym = r.get("year_month") or ""
        if f:
            fol[aid] = max(fol.get(aid, 0), f)
        if aid == "451863398014183" and f and ym.startswith(f"{year}|"):
            hemei_hist[int(ym.split("|")[1])] = f
    for r in raw["fb_posts"]:
        names.setdefault(str(r["account_id"]), html.unescape(r.get("account_name") or ""))
    counts = {}
    for aid, nm in names.items():
        counts[nm] = counts.get(nm, 0) + 1
    for aid, nm in sorted(names.items()):
        label = nm if counts[nm] == 1 or aid == "451863398014183" else f"{nm} (ID …{aid[-6:]})"
        accounts.append(dict(p="FB", brand=FB_BRAND.get(aid, "Others"), name=label, acct=nm,
                             fol=fol.get(aid, 0), url=f"https://www.facebook.com/{aid}"))
    igfol = {}
    for r in raw["ig_fol"]:
        if r.get("account_name"):
            igfol[r["account_name"]] = max(igfol.get(r["account_name"], 0), n(r.get("followers_count")))
    for r in raw["ig_posts"]:
        igfol.setdefault(r.get("account_name") or "", 0)
    for u, f in sorted(igfol.items()):
        if u:
            accounts.append(dict(p="IG", brand=IG_BRAND.get(u, "Others"), name="@" + u, acct=u, fol=f,
                                 url=f"https://www.instagram.com/{u}"))

    hist = {r["month"]: r["page_follows"] for r in static["hemeiFollows"]} if static["year"] == year else {}
    hist.update(hemei_hist)
    fb_monthly = [dict(page="Hemei Life Care 和美护理中心", month=m, page_follows=v) for m, v in sorted(hist.items())]

    cur = [p for p in posts if p["y"] == year]
    os.makedirs(HIST_DIR, exist_ok=True)
    for y in years[:-1]:
        yp = [p for p in posts if p["y"] == y]
        json.dump(pack(yp), open(os.path.join(HIST_DIR, f"p_{y}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))
    D = dict(brands=static["brands"], posts=pack(cur), ver=dt.datetime.now(MYT).strftime("%Y%m%d%H%M"), accounts=accounts, fbMonthly=fb_monthly,
             inbox={str(y): (inbox_from(raw["inbox_daily"], y) if y == year and raw.get("inbox_daily") else None)
                    or static.get("inboxByYear", {}).get(str(y)) or [dict(month=i + 1, new=0, conv=0) for i in range(12)] for y in years},
             inboxLive=bool(raw.get("inbox_daily")),
             inboxDay=inbox_days(raw.get("inbox_daily"), year, asof),
             years=years, histNotes=hist_notes, findYear=static["year"],
             find=static["find"],
             asof=dict(y=year, m=asof.month, d=asof.isoformat(), label=asof.strftime("%-d %b")))
    pulled = dt.datetime.now(MYT).strftime("%-d %b %Y, %H:%M MYT")
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    rn_asof = dt.date.fromisoformat(static.get("rnAsOf", "2026-12-17"))
    tt_asof = dt.date.fromisoformat(static.get("ttAsOf", "2026-12-17"))
    l8acct = next((a for a in static["accounts"] if a["p"] == "L8"), {})
    out = (tpl.replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")))
           .replace("__ASOF__", asof.strftime("%-d %b")).replace("__YEAR__", str(year))
           .replace("__PULLED__", pulled)
           .replace("__FBPAGES__", str(len(names))).replace("__IGACCTS__", str(len([u for u in igfol if u])))
           .replace("__RNASOF__", rn_asof.strftime("%-d %b %Y")).replace("__RNSHORT__", rn_asof.strftime("%-d %b"))
           .replace("__TTASOF__", tt_asof.strftime("%-d %b %Y")).replace("__TTSHORT__", tt_asof.strftime("%-d %b"))
           .replace("__TTN__", str(sum(1 for a in static["accounts"] if a["p"] == "TT" and not a.get("nf"))))
           .replace("__TTNF__", (lambda n: "" if not n else f" {n} Lilla handle{'s' if n > 1 else ''} {'were' if n > 1 else 'was'}n't found.")(sum(1 for a in static["accounts"] if a["p"] == "TT" and a.get("nf"))))
           .replace("__L8FOL__", f"{l8acct.get('fol') or 0:,}").replace("__L8TOTAL__", str(l8acct.get("total") or "")))
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)
    print(f"index.html written: {len(posts)} posts, {len(accounts)} accounts, as of {asof:%Y-%m-%d}")


def main():
    today = dt.datetime.now(MYT).date()
    asof = today - dt.timedelta(days=1)
    year = int(os.environ.get("REPORT_YEAR", asof.year))
    if len(sys.argv) > 2 and sys.argv[1] == "--local":
        raw = json.load(open(sys.argv[2], encoding="utf-8"))
        asof = dt.date.fromisoformat(raw.get("asof", str(asof)))
        return build(raw, year, asof)
    key = os.environ.get("WINDSOR_API_KEY")
    if not key:
        raise SystemExit("WINDSOR_API_KEY is not set (add it under repo Settings → Secrets → Actions).")
    for y in (year - 2, year - 1):
        if os.environ.get("REFRESH_HISTORY") == "1" or not load_hist(y):
            pull_hist(y, key, today)
    rng = dict(date_from=f"{year}-01-01", date_to=asof.isoformat())
    print(f"Pulling {rng['date_from']} → {rng['date_to']}")
    raw = dict(
        fb_posts=windsor("facebook_organic", FB_POST_FIELDS, key, **rng),
        fb_month=windsor("facebook_organic", FB_MONTH_FIELDS, key, **rng),
        ig_posts=windsor("instagram", IG_POST_FIELDS, key, **rng),
        ig_fol=windsor("instagram", IG_FOL_FIELDS, key, date_preset="last_1d"),
    )
    try:  # Hemei ads inbox (Meta Ads connector); falls back to the stored figures if it fails
        raw["inbox_daily"] = windsor("facebook", INBOX_FIELDS, key, tries=3, select_accounts=HEMEI_AD_ACCOUNT, **rng)
    except SystemExit as e:
        print(f"  inbox pull skipped: {e}", flush=True)
    if not raw["fb_posts"] and not raw["ig_posts"]:
        raise SystemExit("Windsor returned no posts; keeping the previous index.html.")
    build(raw, year, asof)


if __name__ == "__main__":
    main()
