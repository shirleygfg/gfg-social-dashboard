"""Merge a fresh RedNote / Lemon8 profile read into static.json.

Usage: python update_static.py scraped.json [static.json]

scraped.json:
{
  "asof": "YYYY-MM-DD",
  "rednote": {
    "Hemei":  {"fol": 280, "notes": [["<24-char note id>", "<xsec token, '~' allowed for '='>", "V" or "N", likes], ...]},
    "LaBéBé": {"fol": 1150, "notes": [...]}
  },
  "lemon8": {"fol": 6910, "total": 97, "posts": [["<groupId>", "V", likes, "title"], ...]}
}
Notes/posts already in static.json are updated (likes, link); new ones are added; ones not in
the read are kept as they were (the web profiles only show recent items).
"""
import datetime as dt
import json
import sys

RN_ACCT = {"Hemei": "和美照护日常", "LaBéBé": "Labebe 宝妈咨询"}
FIRST_YEAR = 2024


def myt_date(ts):
    return (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=ts + 8 * 3600)).date()


def main():
    src = json.load(open(sys.argv[1], encoding="utf-8"))
    path = sys.argv[2] if len(sys.argv) > 2 else "static.json"
    S = json.load(open(path, encoding="utf-8"))
    asof = src.get("asof") or dt.date.today().isoformat()
    posts = S["posts"]
    by_url_id = {}
    for i, p in enumerate(posts):
        if p["p"] == "RN":
            by_url_id[("RN", p["url"].split("/explore/")[1].split("?")[0])] = i
        elif p["p"] == "L8":
            by_url_id[("L8", p["url"].rstrip("/").split("/")[-1])] = i
    added = updated = 0

    for brand, blk in (src.get("rednote") or {}).items():
        acct = RN_ACCT[brand]
        for nid, tok, typ, likes in blk.get("notes", []):
            tok = tok.replace("~", "=")
            d = myt_date(int(nid[:8], 16))
            if d.year < FIRST_YEAR or d.isoformat() > asof:
                continue
            url = f"https://www.rednote.com/explore/{nid}?xsec_token={tok}&xsec_source=pc_user"
            rec = dict(p="RN", brand=brand, acct=acct, d=d.isoformat(), m=d.month,
                       f="Video" if typ == "V" else "Note", cap="", url=url, v=None, vp=0,
                       e=int(likes), s=None)
            k = ("RN", nid)
            likes = int(likes or 0)
            rec["e"] = likes
            if k in by_url_id:
                upd = dict(e=likes)
                if tok:  # an empty token means "likes only, keep the stored link"
                    upd["url"] = url
                posts[by_url_id[k]].update(upd); updated += 1
            elif not tok:
                continue
            else:
                by_url_id[k] = len(posts); posts.append(rec); added += 1
        if blk.get("fol"):
            for a in S["accounts"]:
                if a["p"] == "RN" and a["brand"] == brand:
                    a["fol"] = int(blk["fol"])

    l8 = src.get("lemon8")
    if l8:
        for gid, typ, likes, title in l8.get("posts", []):
            d = myt_date(int(gid) >> 32)
            if d.year < FIRST_YEAR:
                continue
            k = ("L8", gid)
            url = f"https://www.lemon8-app.com/@ibilik.com/{gid}"
            if k in by_url_id:
                posts[by_url_id[k]].update(e=int(likes)); updated += 1
            else:
                by_url_id[k] = len(posts)
                posts.append(dict(p="L8", brand="iBilik", acct="ibilik.com", d=d.isoformat(), m=d.month,
                                  f="Video" if typ == "V" else "Post", cap=(title or "")[:70], url=url,
                                  v=None, vp=0, e=int(likes), s=None)); added += 1
        for a in S["accounts"]:
            if a["p"] == "L8":
                if l8.get("fol"):
                    a["fol"] = int(l8["fol"])
                if l8.get("total"):
                    a["total"] = int(l8["total"])
                ds = [p["d"] for p in posts if p["p"] == "L8"]
                if ds:
                    a["last"] = max(ds)

    S["rnAsOf"] = asof
    json.dump(S, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"static.json updated as of {asof}: {added} new, {updated} refreshed "
          f"(RN {sum(p['p'] == 'RN' for p in posts)}, L8 {sum(p['p'] == 'L8' for p in posts)})")


if __name__ == "__main__":
    main()
