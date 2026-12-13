"""Pull the ILA Union and PhilaPort RSS feeds and write news.json.

Each story gets its own photo when one can be found:
  1. an image in the feed item itself (media tags or a real <img> in the post body)
  2. otherwise the article page's og:image, or a photo uploaded with the article
Logos and icons are skipped, and no photo is used on two cards. Only rewrites news.json when something changes.
"""
import html
import json
import pathlib
import re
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
UA = {"User-Agent": "Mozilla/5.0 (compatible; ila1291-news/1.1)"}

NS_CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
NS_MEDIA = "{http://search.yahoo.com/mrss/}"
SKIP = re.compile(r"logo|icon|avatar|emoji|gravatar|badge|brochure|banner-ad|\.svg", re.I)
IMG_SRC = re.compile(r"<img[^>]+?src=[\"']([^\"']+)[\"']", re.I)
OG_IMAGE = re.compile(
    r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)[\"'][^>]*content=[\"']([^\"']+)"
    r"|<meta[^>]+content=[\"']([^\"']+)[\"'][^>]*(?:property|name)=[\"'](?:og:image|twitter:image)[\"']",
    re.I,
)


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


SIZE = re.compile(r"-(\d+)x(\d+)\.\w+$")


def good(src):
    if not src or not src.startswith("http") or SKIP.search(src):
        return False
    m = SIZE.search(src.split("?")[0])
    if m and int(m.group(1)) < 400 and int(m.group(2)) < 400:
        return False  # thumbnails (sidebar ads, brochures, logos)
    return True


def images_from_item(it):
    found = []
    for tag in ("content", "thumbnail"):
        for m in it.iter(NS_MEDIA + tag):
            found.append(m.get("url"))
    enc = it.find("enclosure")
    if enc is not None and (enc.get("type") or "").startswith("image"):
        found.append(enc.get("url"))
    body = (it.findtext(NS_CONTENT) or "") + (it.findtext("description") or "")
    found += [html.unescape(s) for s in IMG_SRC.findall(body)]
    return unique([u for u in found if good(u)])


def unique(urls):
    out = []
    for u in urls:
        if u not in out:
            out.append(u)
    return out


def images_from_page(link):
    try:
        page = get(link, timeout=20).decode("utf-8", "replace")
    except Exception as e:
        print(f"  no page images for {link}: {e}", file=sys.stderr)
        return []
    found = [html.unescape(a or b) for a, b in OG_IMAGE.findall(page)]
    found += [html.unescape(s) for s in IMG_SRC.findall(page) if "/wp-content/uploads/" in s]
    return unique([u for u in found if good(u)])


def read_feed(source, url):
    root = ET.fromstring(get(url))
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
            "image": None,
            "_feed_images": images_from_item(it),
        })
    return items


def main():
    try:
        old = json.loads(OUT.read_text(encoding="utf-8")).get("items") or []
    except Exception:
        old = []
    known_images = {o["link"]: o.get("image") for o in old if o.get("image")}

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

    # Give each story its own photo. Oldest first, so a photo stays with the story
    # it was originally posted with; a later story that reuses it gets its next
    # photo, or no photo (the site then shows a plain panel).
    used = set()
    for n in sorted(news, key=lambda n: n["date"]):
        choices = n.pop("_feed_images")
        if good(known_images.get(n["link"])):
            choices = [known_images[n["link"]]] + choices
        pick = next((u for u in choices if u not in used), None)
        if not pick:
            pick = next((u for u in images_from_page(n["link"]) if u not in used), None)
        n["image"] = pick
        if pick:
            used.add(pick)
    for n in news:
        print(f"{n['source']}: {n['title'][:60]} -> {n['image'] or 'no image'}")

    if old == news:
        print("No changes")
        return

    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "items": news,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(news)} stories")


if __name__ == "__main__":
    main()
