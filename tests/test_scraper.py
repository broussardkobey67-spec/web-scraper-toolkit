"""Offline unit tests — extraction, dedupe, and pagination run against a
fixed HTML fixture, so they need no network and are fast/deterministic.

Run:  python -m pytest -q   (from the repo root)
"""

import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from scraper import Config  # noqa: E402
from scraper.scraper import Scraper  # noqa: E402

FIXTURE = """
<html><body>
  <article class="product_pod">
    <h3><a title="Book A" href="../catalogue/a/index.html">Book A</a></h3>
    <p class="price_color">£10.00</p>
    <p class="instock availability">In stock</p>
    <p class="star-rating Three"></p>
  </article>
  <article class="product_pod">
    <h3><a title="Book B" href="../catalogue/b/index.html">Book B</a></h3>
    <p class="price_color">£20.00</p>
    <p class="instock availability">In stock</p>
    <p class="star-rating Five"></p>
  </article>
  <li class="next"><a href="page-2.html">next</a></li>
</body></html>
"""

CONFIG = {
    "target": {
        "name": "fixture",
        "start_url": "https://example.com/catalogue/page-1.html",
        "item_selector": "article.product_pod",
        "fields": {
            "title": {"selector": "h3 a", "attr": "title"},
            "price": {"selector": "p.price_color", "attr": "text"},
            "rating": {"selector": "p.star-rating", "attr": "class"},
            "detail_url": {"selector": "h3 a", "attr": "href"},
        },
        "pagination": {"next_selector": "li.next a", "attr": "href", "max_pages": 3},
    },
    "dedupe_keys": ["title", "detail_url"],
}


def _scraper():
    return Scraper(Config.from_dict(CONFIG))


def test_extracts_fields():
    soup = BeautifulSoup(FIXTURE, "html.parser")
    rows = _scraper()._extract_records(soup, base_url=CONFIG["target"]["start_url"])
    assert len(rows) == 2
    assert rows[0]["title"] == "Book A"
    assert rows[0]["price"] == "£10.00"
    assert "Three" in rows[0]["rating"]


def test_resolves_relative_urls():
    soup = BeautifulSoup(FIXTURE, "html.parser")
    rows = _scraper()._extract_records(soup, base_url=CONFIG["target"]["start_url"])
    assert rows[0]["detail_url"] == "https://example.com/catalogue/a/index.html"


def test_pagination_next_url():
    soup = BeautifulSoup(FIXTURE, "html.parser")
    nxt = _scraper()._next_url(soup, current_url=CONFIG["target"]["start_url"])
    assert nxt == "https://example.com/catalogue/page-2.html"


def test_dedupe_drops_repeats():
    s = _scraper()
    rows, seen = [], set()
    batch = [{"title": "X", "detail_url": "u"}, {"title": "X", "detail_url": "u"}]
    added = s._dedupe_extend(rows, seen, batch)
    assert added == 1
    assert len(rows) == 1
