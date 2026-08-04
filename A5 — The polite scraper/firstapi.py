"""
A5 — The polite scraper
Fetch → parse → extract → clean → Excel for quotes.toscrape.com
"""

from __future__ import annotations

import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

BASE_URL = "https://quotes.toscrape.com/"
USER_AGENT = "Luke-Lumakin-Bot/1.0 (+educational; contact: lukegabriellumakin@gmail.com)"
REQUEST_DELAY_SEC = 1.0
REQUEST_TIMEOUT_SEC = 20
OUTPUT_PATH = Path(__file__).resolve().parent / "output" / "quotes.xlsx"

QUOTE_COLUMNS = [
    "quote_id",
    "text",
    "author",
    "tags",
    "primary_tag",
    "source_url",
    "scraped_at",
]
TAG_COLUMNS = ["tag", "quote_count", "tag_url"]


def check_robots(base_url: str, user_agent: str) -> bool:
    """Fetch robots.txt once. Missing file = no disallow. Return True if crawl OK."""
    robots_url = urljoin(base_url, "robots.txt")
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        resp = requests.get(
            robots_url,
            headers={"User-Agent": user_agent},
            timeout=REQUEST_TIMEOUT_SEC,
        )
        if resp.status_code == 404:
            print(f"[robots] {robots_url} not found (404) — treating as no disallow.")
            return True
        if not resp.ok:
            print(
                f"[robots] Unexpected status {resp.status_code} for {robots_url} "
                "— treating as no disallow."
            )
            return True
        parser.parse(resp.text.splitlines())
        allowed = parser.can_fetch(user_agent, base_url)
        if not allowed:
            print(f"[robots] Disallowed for {user_agent} at {base_url}. Aborting.")
            return False
        print(f"[robots] Allowed for {user_agent}.")
        return True
    except requests.RequestException as exc:
        print(f"[robots] Could not read robots.txt ({exc}) — treating as no disallow.")
        return True


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en",
        }
    )
    return session


def fetch(session: requests.Session, url: str) -> str:
    resp = session.get(url, timeout=REQUEST_TIMEOUT_SEC)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY_SEC)
    return resp.text


def clean_text(value: str) -> str:
    text = value.strip()
    # Strip wrapping curly/smart/straight quotes often around quote bodies
    text = text.strip("\u201c\u201d\u2018\u2019\"'")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_quotes_from_page(html: str, page_url: str, scraped_at: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows: list[dict] = []
    for card in soup.select("div.quote"):
        raw_text = card.select_one("span.text")
        raw_author = card.select_one("small.author")
        if raw_text is None or raw_author is None:
            continue
        tags = [clean_text(t.get_text()).lower() for t in card.select("a.tag")]
        tags = [t for t in tags if t]
        rows.append(
            {
                "text": clean_text(raw_text.get_text()),
                "author": clean_text(raw_author.get_text()),
                "tags": "|".join(tags),
                "primary_tag": tags[0] if tags else "",
                "source_url": page_url,
                "scraped_at": scraped_at,
            }
        )
    return rows


def next_page_url(html: str, current_url: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    link = soup.select_one("li.next > a")
    if link is None or not link.get("href"):
        return None
    return urljoin(current_url, link["href"])


def crawl_quotes(session: requests.Session) -> list[dict]:
    scraped_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = BASE_URL
    all_quotes: list[dict] = []
    seen: set[tuple[str, str]] = set()
    page_num = 0

    while url:
        page_num += 1
        print(f"[fetch] page {page_num}: {url}")
        html = fetch(session, url)
        for row in extract_quotes_from_page(html, url, scraped_at):
            key = (row["text"], row["author"])
            if key in seen:
                continue
            seen.add(key)
            all_quotes.append(row)
        url = next_page_url(html, url)

    for i, row in enumerate(all_quotes, start=1):
        row["quote_id"] = i
    return all_quotes


def build_tag_index(quotes: list[dict]) -> list[dict]:
    counts: Counter[str] = Counter()
    for row in quotes:
        if not row["tags"]:
            continue
        for tag in row["tags"].split("|"):
            if tag:
                counts[tag] += 1
    base = BASE_URL.rstrip("/")
    return [
        {
            "tag": tag,
            "quote_count": count,
            "tag_url": f"{base}/tag/{tag}/",
        }
        for tag, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    ]


def _autosize(ws) -> None:
    for col_idx, column_cells in enumerate(ws.columns, start=1):
        max_len = 0
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, min(len(value), 60))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len + 2


def write_excel(quotes: list[dict], tags: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    ws_quotes = wb.active
    ws_quotes.title = "quotes"
    ws_quotes.append(QUOTE_COLUMNS)
    for cell in ws_quotes[1]:
        cell.font = Font(bold=True)
    for row in quotes:
        ws_quotes.append([row[col] for col in QUOTE_COLUMNS])
    ws_quotes.freeze_panes = "A2"
    ws_quotes.auto_filter.ref = ws_quotes.dimensions
    _autosize(ws_quotes)

    ws_tags = wb.create_sheet("tags")
    ws_tags.append(TAG_COLUMNS)
    for cell in ws_tags[1]:
        cell.font = Font(bold=True)
    for row in tags:
        ws_tags.append([row[col] for col in TAG_COLUMNS])
    ws_tags.freeze_panes = "A2"
    ws_tags.auto_filter.ref = ws_tags.dimensions
    _autosize(ws_tags)

    wb.save(path)
    print(f"[write] {path} ({len(quotes)} quotes, {len(tags)} tags)")


def main() -> None:
    host = urlparse(BASE_URL).netloc
    print(f"[start] Polite scrape of {host}")
    if not check_robots(BASE_URL, USER_AGENT):
        raise SystemExit(1)

    session = make_session()
    quotes = crawl_quotes(session)
    if not quotes:
        print("[warn] No quotes extracted.")
        raise SystemExit(1)

    tags = build_tag_index(quotes)
    write_excel(quotes, tags, OUTPUT_PATH)
    print("[done]")


if __name__ == "__main__":
    main()
