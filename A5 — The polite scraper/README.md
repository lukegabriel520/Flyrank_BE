# A5 — The polite scraper

Workshop pipeline: **fetch → parse → extract → clean → structure**, with politeness (robots.txt, rate limits, clear User-Agent). Scrapes [quotes.toscrape.com](https://quotes.toscrape.com/) into an Excel corpus for a quotes business / future RAG (W6).

On this site, **tags are the genre/category** (e.g. `inspirational`, `life`, `humor`).

## Setup

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r librariesneeded.txt
```

## Run

```bash
python firstapi.py
```

Writes `output/quotes.xlsx` (~1 request/second; typically ~10 quote pages).

## Politeness

| Practice | What we do |
|----------|------------|
| robots.txt | Checked once before crawling; if missing (404), treat as no disallow |
| Identity | `User-Agent: Luke-Lumakin-Bot/1.0 (+educational; contact: lukegabriellumakin@gmail.com)` |
| Rate limit | ~1 second delay after each successful GET |
| Scope | GET-only quote list pages (`/`, `/page/N/`). No login POSTs, no author bios, no tag-page crawl |

## Output schema

**Sheet `quotes`**

| Column | Meaning |
|--------|---------|
| `quote_id` | Stable index `1..N` |
| `text` | Cleaned quote body |
| `author` | Author name |
| `tags` | Pipe-separated tags (genre), e.g. `life\|inspirational` |
| `primary_tag` | First tag (genre filter helper) |
| `source_url` | Page URL where the quote was found |
| `scraped_at` | ISO UTC timestamp |

**Sheet `tags`** (index)

| Column | Meaning |
|--------|---------|
| `tag` | Tag slug |
| `quote_count` | Quotes carrying this tag |
| `tag_url` | Reference URL (not crawled) |

## Notes for W6

Use `quotes` as the RAG / daily-post source; filter by `primary_tag` or parse `tags`. Regenerate anytime with `python firstapi.py`.
