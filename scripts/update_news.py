"""Pull the ILA Union and PhilaPort RSS feeds and write news.json.

Only rewrites news.json when the list of stories changes.
"""
import json
import pathlib
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

FEEDS = [
    ("ILA Union", "https://ilaunion.org/feed/"),
    ("PhilaPort", "https://www.philaport.com/feed/"),
]
MAX_ITEMS = 6
OUT = pathlib.Path(__file__).resolve().parent.parent / "news.json"


def read_feed(source, url):
    req = urllib.request.Request(url, headers={"User-Agent": "ila1291-news/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        if not (title and link and pub):
            continue
        date = parsedate_to_datetime(pub).astimezone(timezone.utc)
        items.append({
            "title": title,
            "link": link,
            "date": date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "source": source,
        })
    return items


def main():
    news, seen = [], set()
    for source, url in FEEDS:
        try:
            for n in read_feed(source, url):
                if n["link"] not in seen:
                    seen.add(n["link"])
                    news.append(n)
        except Exception as e:
            print(f"Warning: {source} feed failed: {e}", file=sys.stderr)

    news.sort(key=lambda n: n["date"], reverse=True)
    news = news[:MAX_ITEMS]

    if len(news) < 3:
        print("Too few stories; keeping the existing news.json")
        return

    try:
        old = json.loads(OUT.read_text(encoding="utf-8")).get("items")
    except Exception:
        old = None
    if old == news:
        print("No new stories")
        return

    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "items": news,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(news)} stories")


if __name__ == "__main__":
    main()
