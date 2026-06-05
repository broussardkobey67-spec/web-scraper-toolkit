"""The scrape loop: walk pages, extract records, dedupe, and write output."""

from __future__ import annotations

import logging
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .config import Config, FieldSpec
from .fetcher import Fetcher
from . import writers

log = logging.getLogger("scraper")


class Scraper:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.fetcher = Fetcher(cfg)

    def run(self) -> list[dict]:
        """Scrape all pages and return the deduped records."""
        rows: list[dict] = []
        seen: set[tuple] = set()

        url = self.cfg.target.start_url
        page_num = 0
        max_pages = self._max_pages()

        try:
            while url:
                page_num += 1
                log.info("fetching page %s: %s", page_num, url)
                html = self.fetcher.get(url)
                soup = BeautifulSoup(html, "html.parser")

                page_rows = self._extract_records(soup, base_url=url)
                added = self._dedupe_extend(rows, seen, page_rows)
                log.info("page %s: %s records (%s new)", page_num, len(page_rows), added)

                if max_pages and page_num >= max_pages:
                    break
                url = self._next_url(soup, current_url=url)
        finally:
            self.fetcher.close()

        log.info("done: %s unique records across %s page(s)", len(rows), page_num)
        return rows

    def run_and_save(self) -> list[dict]:
        rows = self.run()
        writers.to_csv(rows, self.cfg.output.csv_path)
        writers.to_xlsx(rows, self.cfg.output.xlsx_path, sheet_name=self.cfg.target.name[:31])
        log.info("wrote %s and %s", self.cfg.output.csv_path, self.cfg.output.xlsx_path)
        return rows

    # --- extraction -------------------------------------------------------

    def _extract_records(self, soup: BeautifulSoup, base_url: str) -> list[dict]:
        records = []
        for item in soup.select(self.cfg.target.item_selector):
            record = {}
            for name, spec in self.cfg.target.fields.items():
                record[name] = self._extract_field(item, spec, base_url)
            records.append(record)
        return records

    @staticmethod
    def _extract_field(item, spec: FieldSpec, base_url: str):
        el = item.select_one(spec.selector)
        if el is None:
            return None

        if spec.attr == "text":
            return el.get_text(strip=True)

        value = el.get(spec.attr)
        # BeautifulSoup returns multi-valued attrs (e.g. class) as a list.
        if isinstance(value, list):
            value = " ".join(value)
        # Resolve relative links to absolute URLs.
        if value and spec.attr in ("href", "src"):
            value = urljoin(base_url, value)
        return value

    # --- pagination + dedupe ---------------------------------------------

    def _next_url(self, soup: BeautifulSoup, current_url: str) -> str | None:
        pg = self.cfg.target.pagination
        if not pg:
            return None
        el = soup.select_one(pg.next_selector)
        if el is None:
            return None
        href = el.get(pg.attr)
        return urljoin(current_url, href) if href else None

    def _dedupe_extend(self, rows: list[dict], seen: set, new_rows: list[dict]) -> int:
        keys = self.cfg.dedupe_keys
        added = 0
        for row in new_rows:
            key = tuple(row.get(k) for k in keys) if keys else tuple(sorted(row.items()))
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
            added += 1
        return added

    def _max_pages(self) -> int | None:
        pg = self.cfg.target.pagination
        return pg.max_pages if pg else 1
