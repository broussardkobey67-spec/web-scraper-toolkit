"""HTTP fetching with retries, exponential backoff, polite pacing, and an
optional Playwright backend for JavaScript-rendered pages.

The Playwright import is deferred and guarded so the toolkit installs and runs
fine with just `requests` — Playwright is only needed when engine="playwright".
"""

from __future__ import annotations

import logging
import random
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

from .config import Config

log = logging.getLogger("scraper.fetcher")


class RobotsGate:
    """Caches robots.txt per host and answers can_fetch() queries.

    Fails open (allows) if robots.txt can't be loaded — but pacing/backoff
    still apply, so we never hammer a host regardless.
    """

    def __init__(self, user_agent: str):
        self.user_agent = user_agent
        self._parsers: dict[str, RobotFileParser | None] = {}

    def can_fetch(self, url: str) -> bool:
        host = urlparse(url).netloc
        if host not in self._parsers:
            self._parsers[host] = self._load(url)
        parser = self._parsers[host]
        if parser is None:
            return True
        return parser.can_fetch(self.user_agent, url)

    def _load(self, url: str) -> RobotFileParser | None:
        parts = urlparse(url)
        robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        parser = RobotFileParser()
        try:
            resp = requests.get(robots_url, timeout=10, headers={"User-Agent": self.user_agent})
            if resp.status_code >= 400:
                return None
            parser.parse(resp.text.splitlines())
            return parser
        except requests.RequestException:
            return None


class Fetcher:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.req = cfg.request
        self.session = requests.Session()
        self.session.headers["User-Agent"] = self.req.user_agent
        self.robots = RobotsGate(self.req.user_agent) if self.req.respect_robots else None
        self._browser = None  # lazily created Playwright browser
        self._pw = None

    # --- public API -------------------------------------------------------

    def get(self, url: str) -> str:
        """Return page HTML, honoring robots.txt, pacing, and retry/backoff."""
        if self.robots and not self.robots.can_fetch(url):
            raise PermissionError(f"Blocked by robots.txt: {url}")

        self._sleep()
        if self.cfg.engine == "playwright":
            return self._get_playwright(url)
        return self._get_requests(url)

    def close(self) -> None:
        self.session.close()
        if self._browser is not None:
            self._browser.close()
        if self._pw is not None:
            self._pw.stop()

    # --- pacing -----------------------------------------------------------

    def _sleep(self) -> None:
        delay = self.req.delay_seconds + random.uniform(0, self.req.jitter_seconds)
        time.sleep(delay)

    # --- requests backend -------------------------------------------------

    def _get_requests(self, url: str) -> str:
        last_exc: Exception | None = None
        for attempt in range(1, self.req.max_retries + 1):
            try:
                resp = self.session.get(url, timeout=self.req.timeout_seconds)
                # Retry on transient server/throttle responses.
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {resp.status_code}")
                resp.raise_for_status()
                # Trust the document's own charset over requests' header guess;
                # avoids mojibake like "Â£" on UTF-8 pages served without a
                # charset in the Content-Type header.
                resp.encoding = resp.apparent_encoding
                return resp.text
            except requests.RequestException as exc:
                last_exc = exc
                wait = self.req.backoff_factor ** attempt
                log.warning("fetch failed (%s/%s) for %s: %s — backing off %.1fs",
                            attempt, self.req.max_retries, url, exc, wait)
                time.sleep(wait)
        raise RuntimeError(f"Giving up on {url} after {self.req.max_retries} retries") from last_exc

    # --- playwright backend (optional) ------------------------------------

    def _ensure_browser(self):
        if self._browser is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover - depends on env
            raise RuntimeError(
                "engine='playwright' requires Playwright. Install with:\n"
                "    pip install playwright && playwright install chromium"
            ) from exc
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)

    def _get_playwright(self, url: str) -> str:
        last_exc: Exception | None = None
        for attempt in range(1, self.req.max_retries + 1):
            try:
                self._ensure_browser()
                page = self._browser.new_page(user_agent=self.req.user_agent)
                try:
                    page.goto(url, timeout=self.req.timeout_seconds * 1000,
                              wait_until="networkidle")
                    return page.content()
                finally:
                    page.close()
            except Exception as exc:  # Playwright raises its own error types
                last_exc = exc
                wait = self.req.backoff_factor ** attempt
                log.warning("playwright fetch failed (%s/%s) for %s: %s — backing off %.1fs",
                            attempt, self.req.max_retries, url, exc, wait)
                time.sleep(wait)
        raise RuntimeError(f"Giving up on {url} after {self.req.max_retries} retries") from last_exc
