"""Typed configuration loaded from a YAML file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class FieldSpec:
    selector: str
    attr: str = "text"  # "text" for inner text, otherwise an HTML attribute name


@dataclass
class Pagination:
    next_selector: str
    attr: str = "href"
    max_pages: int | None = None


@dataclass
class Target:
    name: str
    start_url: str
    item_selector: str
    fields: dict[str, FieldSpec]
    pagination: Pagination | None = None


@dataclass
class RequestSettings:
    delay_seconds: float = 1.0
    jitter_seconds: float = 0.5
    timeout_seconds: int = 20
    max_retries: int = 3
    backoff_factor: float = 1.5
    user_agent: str = "portfolio-scraper/1.0"
    respect_robots: bool = True


@dataclass
class OutputSettings:
    csv_path: str = "output/data.csv"
    xlsx_path: str = "output/data.xlsx"


@dataclass
class Config:
    target: Target
    request: RequestSettings = field(default_factory=RequestSettings)
    output: OutputSettings = field(default_factory=OutputSettings)
    dedupe_keys: list[str] = field(default_factory=list)
    engine: str = "requests"  # "requests" or "playwright"

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        raw = yaml.safe_load(Path(path).read_text())
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict) -> "Config":
        t = raw["target"]
        fields = {name: FieldSpec(**spec) for name, spec in t["fields"].items()}

        pagination = None
        if t.get("pagination"):
            pagination = Pagination(**t["pagination"])

        target = Target(
            name=t["name"],
            start_url=t["start_url"],
            item_selector=t["item_selector"],
            fields=fields,
            pagination=pagination,
        )

        return cls(
            target=target,
            request=RequestSettings(**raw.get("request", {})),
            output=OutputSettings(**raw.get("output", {})),
            dedupe_keys=raw.get("dedupe_keys", []),
            engine=raw.get("engine", "requests"),
        )
