from __future__ import annotations

import html
import json
import logging
import re
import time
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

import feedparser
import requests
from requests import exceptions as requests_exceptions


DEFAULT_USER_AGENT = "AdaptiveTradingWorkstation/1.0 (+https://local.desktop)"
TAG_RE = re.compile(r"<[^>]+>")


@dataclass(slots=True)
class NewsIngestServiceConfig:
    output_path: str = "data/news/live_headlines.jsonl"
    enabled: bool = True
    refresh_interval_minutes: int = 15
    request_timeout_seconds: int = 15
    allow_insecure_ssl_fallback: bool = True
    max_entries_per_source: int = 10
    max_total_records: int = 400
    user_agent: str = DEFAULT_USER_AGENT
    google_news_enabled: bool = True
    google_news_language: str = "en-US"
    google_news_region: str = "US"
    google_news_ceid: str = "US:en"
    extra_rss_urls: list[str] = field(default_factory=list)


class NewsIngestService:
    SYMBOL_KEYWORDS: dict[str, list[str]] = {
        "XAUUSD": ["xauusd", "gold", "bullion", "precious metals"],
        "EURUSD": ["eurusd", "euro dollar", "euro usd", "eur usd", "euro"],
        "USDJPY": ["usdjpy", "usd jpy", "yen", "boj", "bank of japan"],
        "GBPUSD": ["gbpusd", "pound dollar", "sterling", "boe", "bank of england"],
        "US500": ["s&p 500", "sp500", "us500", "s&p500"],
        "US100": ["nasdaq 100", "us100", "nasdaq"],
        "BTCUSD": ["bitcoin", "btc", "btcusd", "crypto"],
    }
    MACRO_QUERIES: tuple[str, ...] = (
        "Federal Reserve OR ECB OR BOJ OR inflation OR CPI OR PPI OR payrolls OR NFP OR rate decision",
        "gold OR crude oil OR treasury yields OR dollar index OR recession OR tariffs",
    )

    def __init__(self, config: NewsIngestServiceConfig | None = None) -> None:
        self.config = config or NewsIngestServiceConfig()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.output_path = Path(self.config.output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self._last_refresh_ts: float = 0.0
        self.last_status = "idle"

    def _google_news_url(self, query: str) -> str:
        query_text = str(query or "").strip()
        if "when:" not in query_text.lower():
            query_text = f"{query_text} when:7d"
        encoded = quote_plus(query_text)
        return (
            "https://news.google.com/rss/search"
            f"?q={encoded}"
            f"&hl={self.config.google_news_language}"
            f"&gl={self.config.google_news_region}"
            f"&ceid={self.config.google_news_ceid}"
        )

    def _normalize_symbol(self, symbol: str) -> str:
        return str(symbol or "").strip().upper().split(".", 1)[0]

    def _symbol_query(self, symbol: str) -> str:
        normalized = self._normalize_symbol(symbol)
        keywords = self.SYMBOL_KEYWORDS.get(normalized, [normalized.lower()])
        return " OR ".join(keywords)

    def _build_sources(self, symbols: list[str]) -> list[dict[str, object]]:
        normalized_symbols = [self._normalize_symbol(symbol) for symbol in symbols if str(symbol).strip()]
        sources: list[dict[str, object]] = []
        if self.config.google_news_enabled:
            for query in self.MACRO_QUERIES:
                sources.append(
                    {
                        "name": f"macro:{query[:24]}",
                        "url": self._google_news_url(query),
                        "symbols": list(normalized_symbols),
                    }
                )
            for symbol in normalized_symbols:
                query = self._symbol_query(symbol)
                sources.append(
                    {
                        "name": f"symbol:{symbol}",
                        "url": self._google_news_url(query),
                        "symbols": [symbol],
                    }
                )
        for index, url in enumerate(self.config.extra_rss_urls, start=1):
            clean = str(url or "").strip()
            if not clean:
                continue
            sources.append(
                {
                    "name": f"extra:{index}",
                    "url": clean,
                    "symbols": list(normalized_symbols),
                }
            )
        return sources

    def _extract_symbols(self, text: str, seed_symbols: list[str]) -> list[str]:
        lowered = str(text or "").lower()
        symbols = {self._normalize_symbol(symbol) for symbol in seed_symbols if str(symbol).strip()}
        for symbol, keywords in self.SYMBOL_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                symbols.add(symbol)
        return sorted(item for item in symbols if item)

    def _clean_text(self, value: str) -> str:
        raw = html.unescape(str(value or "").strip())
        without_tags = TAG_RE.sub(" ", raw)
        return " ".join(without_tags.split()).strip()

    def _load_existing_records(self) -> dict[str, dict[str, object]]:
        if not self.output_path.exists():
            return {}
        records: dict[str, dict[str, object]] = {}
        try:
            for raw_line in self.output_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                payload = json.loads(line)
                key = str(payload.get("url") or payload.get("id") or payload.get("title") or "").strip()
                if key:
                    records[key] = payload
        except Exception as exc:
            self.logger.warning("Failed to read existing news feed %s: %s", self.output_path, exc)
        return records

    def _entry_timestamp(self, entry) -> str:
        for attr_name in ("published", "updated", "created"):
            value = entry.get(attr_name)
            if value:
                try:
                    return parsedate_to_datetime(value).astimezone().isoformat()
                except Exception:
                    pass
        for attr_name in ("published_parsed", "updated_parsed", "created_parsed"):
            value = entry.get(attr_name)
            if value:
                try:
                    return time.strftime("%Y-%m-%dT%H:%M:%SZ", value)
                except Exception:
                    pass
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def _fetch_source(self, source: dict[str, object]) -> list[dict[str, object]]:
        headers = {"User-Agent": self.config.user_agent or DEFAULT_USER_AGENT}
        request_kwargs = {
            "headers": headers,
            "timeout": max(int(self.config.request_timeout_seconds), 5),
        }
        try:
            response = requests.get(str(source["url"]), **request_kwargs)
        except requests_exceptions.SSLError:
            if not self.config.allow_insecure_ssl_fallback:
                raise
            self.logger.warning("News ingest SSL verification failed for %s, retrying with verify=False", source.get("url"))
            response = requests.get(str(source["url"]), verify=False, **request_kwargs)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
        entries: list[dict[str, object]] = []
        for entry in list(parsed.entries)[: max(int(self.config.max_entries_per_source), 1)]:
            title = self._clean_text(entry.get("title", "") or "")
            summary = self._clean_text(entry.get("summary", "") or entry.get("description", "") or "")
            if not title and not summary:
                continue
            link = str(entry.get("link", "") or "").strip()
            combined = " ".join(part for part in (title, summary) if part).strip()
            entries.append(
                {
                    "id": link or title,
                    "url": link,
                    "timestamp": self._entry_timestamp(entry),
                    "title": title,
                    "body": summary[:1500],
                    "source": str(source.get("name", "") or ""),
                    "symbols": self._extract_symbols(combined, list(source.get("symbols", []))),
                    "text": combined,
                }
            )
        return entries

    def refresh(self, symbols: list[str], force: bool = False) -> dict[str, object]:
        if not self.config.enabled:
            self.last_status = "disabled"
            return {"status": self.last_status, "written": 0, "sources": 0}
        now_ts = time.time()
        interval_seconds = max(int(self.config.refresh_interval_minutes), 1) * 60
        if not force and now_ts - self._last_refresh_ts < interval_seconds:
            self.last_status = "skipped_interval_guard"
            return {"status": self.last_status, "written": 0, "sources": 0}

        sources = self._build_sources(symbols)
        if not sources:
            self.last_status = "no_sources"
            return {"status": self.last_status, "written": 0, "sources": 0}

        existing = self._load_existing_records()
        fetched_count = 0
        for source in sources:
            try:
                for record in self._fetch_source(source):
                    key = str(record.get("url") or record.get("id") or record.get("title") or "").strip()
                    if key:
                        existing[key] = record
                        fetched_count += 1
            except Exception as exc:
                self.logger.info("News ingest source failed %s: %s", source.get("url"), exc)

        merged = sorted(
            existing.values(),
            key=lambda item: str(item.get("timestamp", "") or ""),
        )[-max(int(self.config.max_total_records), 50) :]
        self.output_path.write_text(
            "\n".join(json.dumps(item, ensure_ascii=False) for item in merged) + ("\n" if merged else ""),
            encoding="utf-8",
        )
        self._last_refresh_ts = now_ts
        self.last_status = f"ok:{len(merged)}"
        return {
            "status": self.last_status,
            "written": len(merged),
            "fetched": fetched_count,
            "sources": len(sources),
            "output_path": str(self.output_path.resolve()),
        }
