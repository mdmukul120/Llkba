"""One-time scraper for desix.to MP4/video links -> Mukul virul link catalog.

Run by .github/workflows/scrape_desix.yml (or locally with `python scrape_desix.py`).
It reads the existing catalog embedded in index.html, verifies each video's
MP4 through its embed page, and prepends entries with stable embed URLs.
Short-lived MP4 tokens are deliberately never saved to the catalog.
"""

from __future__ import annotations

import html as html_lib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://desix.to/"
ROOT = Path(__file__).resolve().parent
PAGES = [ROOT / "index.html", ROOT / "game" / "index.html"]
CATALOG_RE = re.compile(
    r'(<script id="catalog-data" type="application/json">)(.*?)(</script>)',
    re.S,
)
MAX_VIDEOS = 40
TIMEOUT = 20

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,bn;q=0.8",
    "Referer": BASE_URL,
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

MP4_PATTERNS = [
    # unescape() normalizes escaped slashes before this expression runs.
    # Optional scheme also handles protocol-relative //host/file.mp4 URLs.
    re.compile(r"(?:https?:)?//[^\s\"'<>()\\]+?\.mp4(?:/)?(?:\?[^\s\"'<>()\\]*)?", re.I),
]

VIDEO_LINK_RE = re.compile(r"/video/[^/\"'#?]+/?", re.I)
EMBED_ID_RE = re.compile(r"/embed/(\d+)", re.I)
SHOT_ID_RE = re.compile(r"/videos_screenshots/\d+/(\d+)/", re.I)


MD_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((https?://[^)\s]+)\)")
MD_VIDEO_URL_RE = re.compile(r"https?://[^\s\"'<>()]+/video/[^\s\"'<>()]+", re.I)


def fetch(url: str) -> str | None:
    try:
        resp = SESSION.get(url, timeout=TIMEOUT, allow_redirects=True)
        if resp.status_code == 200:
            return resp.text
        print(f"  [!] {resp.status_code} for {url}", flush=True)
    except requests.RequestException as exc:
        print(f"  [!] request error for {url}: {exc}", flush=True)
    # Fallback: text-render proxy (returns Markdown; MP4 regexes still work on it)
    proxy = "https://r.jina.ai/" + url
    try:
        resp = SESSION.get(proxy, timeout=TIMEOUT, allow_redirects=True)
        if resp.status_code == 200:
            print(f"  [~] proxy fallback ok for {url}", flush=True)
            return resp.text
        print(f"  [!] proxy {resp.status_code} for {url}", flush=True)
    except requests.RequestException as exc:
        print(f"  [!] proxy error for {url}: {exc}", flush=True)
    return None


def unescape(text: str) -> str:
    text = html_lib.unescape(text)
    text = text.replace("\\/", "/").replace("\\:", ":").replace("\\u0026", "&").replace("&amp;", "&")
    return text


def extract_mp4(text: str, base: str) -> str | None:
    if not text:
        return None
    decoded = unescape(text)
    for pattern in MP4_PATTERNS:
        for match in pattern.finditer(decoded):
            candidate = match.group(0).strip().rstrip("\\,;")
            if candidate.startswith("//"):
                candidate = "https:" + candidate
            candidate = urljoin(base, candidate)
            parsed = urlparse(candidate)
            if parsed.scheme == "https" and ".mp4" in parsed.path.lower():
                return candidate
    return None


def clean_title(value: str | None) -> str:
    if not value:
        return "Video"
    value = html_lib.unescape(value).strip()
    value = re.sub(r"\s+", " ", value)
    return value[:180] or "Video"


def parse_homepage(markup: str) -> list[dict]:
    soup = BeautifulSoup(markup, "html.parser")
    found: dict[str, dict] = {}
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if not VIDEO_LINK_RE.search(href):
            continue
        page_url = urljoin(BASE_URL, href.split("#")[0])
        parsed = urlparse(page_url)
        if parsed.netloc.lower() not in ("desix.to", "www.desix.to"):
            continue
        img = anchor.find("img")
        image = None
        if img:
            for attr in ("src", "data-src", "data-original"):
                if img.get(attr) and img[attr].startswith("http"):
                    image = img[attr]
                    break
        title = anchor.get("title") or (img.get("alt") if img else None) or anchor.get_text(" ", strip=True)
        title = clean_title(title)
        if page_url not in found or (image and not found[page_url]["image"]):
            found[page_url] = {"pageUrl": page_url, "title": title, "image": image}
    if not found:
        # r.jina.ai returns Markdown instead of HTML when the direct request is blocked.
        for match in MD_VIDEO_URL_RE.finditer(markup):
            href = match.group(0)
            if not VIDEO_LINK_RE.search(href):
                continue
            page_url = urljoin(BASE_URL, href.split("#")[0])
            parsed = urlparse(page_url)
            if parsed.netloc.lower() not in ("desix.to", "www.desix.to"):
                continue
            prefix = markup[max(0, match.start() - 1000):match.start()]
            images = list(MD_IMAGE_RE.finditer(prefix))
            image = images[-1].group(2) if images else None
            found[page_url] = {
                "pageUrl": page_url,
                "title": "Video",
                "image": image,
            }
    return list(found.values())


def meta_content(soup: BeautifulSoup, *keys: str) -> str | None:
    for key in keys:
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and tag.get("content"):
            return tag["content"]
    return None


def scrape_video(entry: dict) -> dict | None:
    page_url = entry["pageUrl"]
    page_html = fetch(page_url)
    if not page_html:
        return None

    soup = BeautifulSoup(page_html, "html.parser")
    title = clean_title(
        meta_content(soup, "og:title", "twitter:title")
        or (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else None)
        or entry["title"]
    )
    image = meta_content(soup, "og:image", "twitter:image")
    if not image and soup.find("meta", attrs={"itemprop": "thumbnailUrl"}):
        image = soup.find("meta", attrs={"itemprop": "thumbnailUrl"}).get("content")
    image = image or entry.get("image")
    if image and image.startswith("//"):
        image = "https:" + image
    if image and image.startswith("/"):
        image = urljoin(BASE_URL, image)

    # Verify that a playable MP4 exists, but save only the stable embed URL.
    # DesiX rotates v-acctoken, so storing a direct MP4 URL makes it expire.
    mp4 = extract_mp4(page_html, page_url)
    match = (
        EMBED_ID_RE.search(page_html)
        or SHOT_ID_RE.search(page_html)
        or SHOT_ID_RE.search(image or "")
        or SHOT_ID_RE.search(entry.get("image") or "")
    )
    embed_url = urljoin(BASE_URL, f"/embed/{match.group(1)}/") if match else None
    if not mp4 and embed_url:
        embed_html = fetch(embed_url)
        mp4 = extract_mp4(embed_html or "", embed_url)
        if embed_html and not image:
            embed_soup = BeautifulSoup(embed_html, "html.parser")
            image = meta_content(embed_soup, "og:image")
    if not mp4:
        print(f"  [-] no mp4 for {page_url}", flush=True)
        return None
    if not embed_url:
        print(f"  [-] no stable embed URL for {page_url}", flush=True)
        return None

    print(f"  [+] {title[:60]} -> {embed_url}", flush=True)
    return {
        "title": title,
        "image": image or "",
        "link": embed_url,
        "embedUrl": embed_url,
        "pageUrl": page_url,
        "source": "desix",
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    print("=== DesiX one-time MP4 scraper ===", flush=True)
    home = fetch(BASE_URL)
    if not home:
        print("[!] Could not load homepage; keeping existing catalog unchanged.", flush=True)
        return 1

    entries = parse_homepage(home)[:MAX_VIDEOS]
    print(f"Found {len(entries)} video pages on homepage.", flush=True)

    primary = PAGES[0]
    if not primary.exists():
        print(f"[!] Missing {primary}", flush=True)
        return 1
    original = primary.read_text(encoding="utf-8")
    match = CATALOG_RE.search(original)
    if not match:
        print("[!] catalog-data script not found in index.html", flush=True)
        return 1
    catalog = json.loads(match.group(2))

    known_pages = {v.get("pageUrl") for v in catalog if v.get("pageUrl")}
    known_links = {v.get("link") for v in catalog}

    scraped: list[dict] = []
    for entry in entries:
        if entry["pageUrl"] in known_pages:
            continue
        item = scrape_video(entry)
        if item and item["link"] not in known_links:
            scraped.append(item)
            known_links.add(item["link"])
            known_pages.add(item["pageUrl"])

    if not scraped:
        print("No new MP4 links found; catalog unchanged.", flush=True)
        return 0

    lowest_order = min((int(v.get("order", 0)) for v in catalog), default=-100)
    scraped_at = datetime.now(timezone.utc).isoformat()
    for i, item in enumerate(scraped):
        # All new items share a timestamp; ascending order keeps homepage order.
        item["createdAt"] = scraped_at
        item["order"] = lowest_order - len(scraped) + i
    # Homepage order preserved: first scraped video ends up at the very top.
    new_catalog = scraped + catalog

    payload = json.dumps(new_catalog, ensure_ascii=False, separators=(",", ":"))
    updated = original[: match.start(2)] + payload + original[match.end(2) :]
    for path in PAGES:
        if path.exists():
            path.write_text(updated, encoding="utf-8")
    print(f"Added {len(scraped)} MP4 videos; catalog now has {len(new_catalog)} items.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
