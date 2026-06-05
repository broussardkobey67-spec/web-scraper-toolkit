"""A small, config-driven web scraping toolkit.

Public surface is intentionally tiny — load a config, run the scraper:

    from scraper import Config, Scraper
    cfg = Config.from_yaml("config.yaml")
    rows = Scraper(cfg).run()
"""

from .config import Config
from .scraper import Scraper

__all__ = ["Config", "Scraper"]
__version__ = "1.0.0"
