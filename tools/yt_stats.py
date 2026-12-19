#!/usr/bin/env python3
"""Scrape per-channel video (and subscriber) counts from YouTube and write stats.json."""
import json, re, subprocess, sys, datetime

CHANNELS = [
    ("Knowledgeplanettv", "كوكب المعرفة TV"),
    ("IslamicInfoEg",     "معلومة دينية"),
    ("AklaMasr",          "أكلة"),
    ("SahetkAwlan",       "صحتك أولا"),
    ("HaddoutaTales",     "حدوتة"),
    ("oka-sha",           "عكاشة — أغاني"),
    ("BoslaMasr",         "بوصلة الحياة"),
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
WORDS = {"واحد": 1, "واحدة": 1, "اثنان": 2, "اثنين": 2, "فيديوهان": 2, "فيديوهين": 2}


def num(s):
    if s is None:
        return None
    s = s.translate(AR_DIGITS).replace(",", "").replace("٬", "").strip()
    m = re.search(r"\d+", s)
    return int(m.group(0)) if m else None


def parse_views(html):
    """Total channel views from the About page, e.g. "viewCountText":"40,133 مشاهدة"."""
    m = re.search(r'"viewCountText":"([^"]*)"', html)
    if m:
        return num(m.group(1))
    m = re.search(r"([\d٠-٩,]{1,12})\s*(?:مشاهدة|views)", html)
    return num(m.group(1)) if m else None


def parse_count(labels, kind):
    for l in labels:
        if kind == "videos":
            m = re.search(r"([\d٠-٩,]{1,9})\s*(?:فيديو|video)", l)
            if m:
                return num(m.group(1))
            for w, v in WORDS.items():
                if w in l and ("فيديو" in l or "video" in l):
                    return v
        else:
            m = re.search(r"([\d٠-٩,]{1,9})\s*(?:مشترك|subscriber)", l)
            if m:
                return num(m.group(1))
    return None


def fetch(url):
    r = subprocess.run(["curl", "-s", "-L", "--max-time", "30", "-A", UA,
                        "-H", "Accept-Language: ar,en;q=0.8", url],
                       capture_output=True, text=True)
    return r.stdout or ""


def main():
    out = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "channels": {}, "totals": {"videos": 0, "subs": 0}}
    ok = 0
    for handle, name in CHANNELS:
        html = fetch("https://www.youtube.com/@%s/videos" % handle)
        labels = re.findall(r'"accessibilityLabel":"([^"]*)"', html)
        title = re.search(r'"channelMetadataRenderer":\{"title":"([^"]*)"', html)
        cid = re.search(r"channel/(UC[A-Za-z0-9_-]{20,24})", html)
        vids = parse_count(labels, "videos")
        subs = parse_count(labels, "subs")
        if vids is None:
            html2 = fetch("https://www.youtube.com/@%s" % handle)
            labels2 = re.findall(r'"accessibilityLabel":"([^"]*)"', html2)
            vids = parse_count(labels2, "videos")
            subs = subs if subs is not None else parse_count(labels2, "subs")
            cid = cid or re.search(r"channel/(UC[A-Za-z0-9_-]{20,24})", html2)
        about = fetch("https://www.youtube.com/@%s/about" % handle)
        views = parse_views(about)
        out["channels"][handle] = {
            "name": title.group(1) if title else name,
            "id": cid.group(1) if cid else None,
            "videos": vids, "subs": subs, "views": views,
        }
        if vids is not None:
            ok += 1
            out["totals"]["videos"] += vids
        if subs:
            out["totals"]["subs"] += subs
        print(handle, out["channels"][handle], flush=True)
    all_views = [c["views"] for c in out["channels"].values()]
    if all_views and all(v is not None for v in all_views):
        out["totals"]["views"] = sum(all_views)
    out["totals"]["channels"] = len(CHANNELS)
    paths = sys.argv[1:] or ["/tmp/stats.json"]
    body = json.dumps(out, ensure_ascii=False, indent=1)
    for path in paths:
        open(path, "w").write(body)
        print("wrote", path)
    print("ok", ok, "of", len(CHANNELS))
    return 0 if ok == len(CHANNELS) else 1


if __name__ == "__main__":
    sys.exit(main())
