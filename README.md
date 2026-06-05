# web-scraper-toolkit

A configurable Python web scraper — point it at a site with a YAML file, get clean CSV and Excel out.

No code changes needed to scrape a new target: the selectors, pagination, pacing, and output paths all live in `config.yaml`. Ships with a working example against [books.toscrape.com](https://books.toscrape.com), a sandbox built for scraping practice.

## Features

- **Config-driven** — define selectors, fields, and pagination in YAML; the code stays generic.
- **Pagination** — follows "next" links automatically, with a page cap.
- **Polite by default** — per-request delay + jitter, and an opt-in `robots.txt` check.
- **Resilient** — retries with exponential backoff on timeouts, 429s, and 5xx errors.
- **Dedupe** — drops repeat records by a configurable key.
- **CSV + Excel output** — Excel via `openpyxl`, with a styled header and frozen panes.
- **Optional Playwright mode** — render JS-heavy pages; gracefully degrades to `requests` if Playwright isn't installed.
- **Encoding-safe** — uses the document's own charset to avoid mojibake (e.g. `Â£` → `£`).

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Playwright is optional — only needed for `engine: playwright`:

```bash
pip install playwright && playwright install chromium
```

## Usage

```bash
python scrape.py                       # uses config.yaml
python scrape.py --config other.yaml   # different target
python scrape.py --engine playwright   # force the JS-rendering backend
python scrape.py --quiet               # warnings/errors only
```

Output is written to the paths set in `config.yaml` (default `output/books.csv` and `output/books.xlsx`).

### Pointing it at a new site

Edit `config.yaml`. Each field is a CSS selector plus what to pull from it — `text` for inner text, or an attribute name like `href`, `src`, or `class`:

```yaml
target:
  start_url: "https://example.com/products?page=1"
  item_selector: "div.product-card"
  fields:
    name:  { selector: "h2.title", attr: text }
    price: { selector: "span.price", attr: text }
    link:  { selector: "a.more",    attr: href }
  pagination:
    next_selector: "a.next-page"
    attr: href
    max_pages: 10
```

## Example output

Running the default config produces 100 book records (5 pages × 20):

| title                | price  | availability | rating            | detail_url |
|----------------------|--------|--------------|-------------------|------------|
| A Light in the Attic | £51.77 | In stock     | star-rating Three | …/a-light-in-the-attic_1000/index.html |
| Tipping the Velvet   | £53.74 | In stock     | star-rating One   | …/tipping-the-velvet_999/index.html |
| Soumission           | £50.10 | In stock     | star-rating One   | …/soumission_998/index.html |

A real sample run is committed under [`output/`](output/).

## Project layout

```
config.yaml            # the only file you edit to scrape a new site
scrape.py              # CLI entry point
src/scraper/
  config.py            # typed config loaded from YAML
  fetcher.py           # HTTP + retries/backoff + robots + optional Playwright
  scraper.py           # the scrape loop: extract, paginate, dedupe
  writers.py           # CSV + Excel writers
tests/                 # offline unit tests (no network)
output/                # sample CSV/XLSX from a real run
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

Tests run against an inline HTML fixture — no network required.

## Responsible use

This toolkit defaults to respecting `robots.txt` and rate-limiting itself. Before scraping any site:

- Check the site's `robots.txt` and Terms of Service; some sites prohibit scraping.
- Keep `delay_seconds` reasonable — don't overload a server.
- Don't collect personal data without a lawful basis.
- Prefer an official API when one exists.

The bundled target, `books.toscrape.com`, is published specifically as a scraping sandbox.

## License

MIT — see [LICENSE](LICENSE).
