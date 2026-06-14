from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import numpy as np
import pandas as pd
import requests
from requests import exceptions as requests_exceptions

try:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
except Exception:
    AutoModelForSequenceClassification = None
    AutoTokenizer = None
    pipeline = None

try:
    import torch
except Exception:
    torch = None

from serving.market_intelligence.news_ingest_service import NewsIngestService


POSITIVE_KEYWORDS = {
    "beat",
    "bullish",
    "upgrade",
    "rally",
    "growth",
    "surge",
    "eases",
    "cools",
    "stimulus",
    "dovish",
    "strong",
    "record",
    "optimism",
}
NEGATIVE_KEYWORDS = {
    "miss",
    "bearish",
    "downgrade",
    "selloff",
    "recession",
    "crash",
    "panic",
    "hawkish",
    "war",
    "tariff",
    "inflation",
    "weak",
    "default",
    "cuts forecast",
}
VOLATILITY_KEYWORDS = {
    "fomc",
    "ecb",
    "nfp",
    "cpi",
    "ppi",
    "payrolls",
    "rate decision",
    "emergency",
    "sanctions",
    "conflict",
    "earnings",
    "guidance",
    "surprise",
    "black swan",
}


@dataclass(slots=True)
class SentimentServiceConfig:
    model_mode: str = "finbert"
    news_feed_path: str = "data/news/live_headlines.jsonl"
    finbert_model_path: str = "external_models/finbert"
    finbert_model_id: str = "ProsusAI/finbert"
    allow_remote_model_download: bool = True
    allow_insecure_ssl_fallback: bool = True
    llm_model_path: str = ""
    lookback_minutes: int = 180
    min_confidence: float = 0.55


@dataclass(slots=True)
class SentimentVector:
    direction: float = 0.0
    confidence: float = 0.0
    volatility_impact: float = 0.0
    record_count: int = 0


class NewsSentimentService:
    def __init__(
        self,
        config: SentimentServiceConfig | None = None,
        *,
        ingest_service: NewsIngestService | None = None,
        tracked_symbols: list[str] | None = None,
    ) -> None:
        self.config = config or SentimentServiceConfig()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.feed_path = Path(self.config.news_feed_path)
        self._cached_mtime: float = -1.0
        self._cached_records: list[dict[str, object]] = []
        self._classifier = None
        self._classifier_load_attempted = False
        self._classifier_failed = False
        self._vector_cache: dict[tuple[str, int, float], SentimentVector] = {}
        self._vector_cache_limit = 2048
        self.provider_status = "neutral_fallback"
        self.ingest_service = ingest_service
        self.tracked_symbols = [str(symbol).strip().upper() for symbol in list(tracked_symbols or []) if str(symbol).strip()]
        self._finbert_core_files = (
            "config.json",
            "vocab.txt",
        )
        self._finbert_optional_files = (
            "tokenizer_config.json",
            "special_tokens_map.json",
            "tokenizer.json",
        )
        self._finbert_weight_candidates = ("model.safetensors", "pytorch_model.bin")

    def _ensure_records(self) -> list[dict[str, object]]:
        if not self.feed_path.exists():
            self.provider_status = "no_feed"
            self._cached_records = []
            self._cached_mtime = -1.0
            return self._cached_records
        try:
            stat = self.feed_path.stat()
            if stat.st_mtime == self._cached_mtime and self._cached_records:
                return self._cached_records
            records: list[dict[str, object]] = []
            for raw_line in self.feed_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                except Exception:
                    continue
                timestamp = pd.to_datetime(payload.get("timestamp"), utc=True, errors="coerce")
                if pd.isna(timestamp):
                    continue
                symbols = [str(item).strip().upper() for item in list(payload.get("symbols", [])) if str(item).strip()]
                title = str(payload.get("title", "") or "")
                body = str(payload.get("body", "") or "")
                text = " ".join(part for part in [title, body] if part).strip()
                if not text:
                    continue
                records.append(
                    {
                        "timestamp": timestamp,
                        "symbols": symbols,
                        "title": title,
                        "body": body,
                        "text": text,
                    }
                )
            self._cached_records = sorted(records, key=lambda item: item["timestamp"])
            self._cached_mtime = stat.st_mtime
            self.provider_status = f"feed_loaded:{len(self._cached_records)}"
        except Exception as exc:
            self.logger.warning("Failed to parse news feed %s: %s", self.feed_path, exc)
            self.provider_status = f"feed_error:{type(exc).__name__}"
            self._cached_records = []
            self._cached_mtime = -1.0
        return self._cached_records

    def _load_classifier(self):
        if self._classifier is not None:
            return self._classifier
        if self._classifier_failed:
            return None
        if pipeline is None or AutoTokenizer is None or AutoModelForSequenceClassification is None:
            self.provider_status = "heuristic_only"
            self._classifier_failed = True
            return None
        mode = str(self.config.model_mode or "finbert").strip().lower()
        if mode == "disabled":
            self.provider_status = "disabled"
            self._classifier_failed = True
            return None
        self._classifier_load_attempted = True
        try:
            if mode == "finbert":
                local_path = Path(self.config.finbert_model_path)
                model_source = str(local_path) if self._has_local_finbert_assets(local_path) else ""
                source_kind = "local"
                if not model_source:
                    if not self.config.allow_remote_model_download:
                        self.provider_status = "finbert_missing_local"
                        return None
                    self._download_finbert_snapshot(local_path)
                    model_source = str(local_path)
                    source_kind = "downloaded"
                tokenizer = AutoTokenizer.from_pretrained(model_source)
                model = AutoModelForSequenceClassification.from_pretrained(model_source)
                pipeline_device = 0 if torch is not None and bool(getattr(torch.cuda, "is_available", lambda: False)()) else -1
                self._classifier = pipeline(
                    "text-classification",
                    model=model,
                    tokenizer=tokenizer,
                    truncation=True,
                    device=pipeline_device,
                )
                self.provider_status = f"finbert_loaded:{source_kind}"
                return self._classifier
            model_path = str(self.config.llm_model_path or "").strip()
            if not model_path:
                self.provider_status = "llm_missing_path"
                return None
            self._classifier = pipeline(
                "text-classification",
                model=model_path,
                tokenizer=model_path,
                truncation=True,
                device=(0 if torch is not None and bool(getattr(torch.cuda, "is_available", lambda: False)()) else -1),
            )
            self.provider_status = f"{mode}_loaded"
            return self._classifier
        except Exception as exc:
            self.provider_status = f"{mode}_fallback:{type(exc).__name__}"
            self._classifier_failed = True
            self.logger.warning("Sentiment model disabled for this session; using heuristic fallback: %s", exc)
            self._classifier = None
            return None

    def _has_local_finbert_assets(self, local_path: Path) -> bool:
        has_core = all((local_path / name).exists() for name in self._finbert_core_files)
        has_weights = any((local_path / name).exists() for name in self._finbert_weight_candidates)
        return has_core and has_weights

    def _download_finbert_snapshot(self, local_path: Path) -> None:
        local_path.mkdir(parents=True, exist_ok=True)
        model_id = str(self.config.finbert_model_id or "ProsusAI/finbert").strip()
        if not model_id:
            raise ValueError("FinBERT model id is empty")
        missing_core = [name for name in self._finbert_core_files if not (local_path / name).exists()]
        if self._has_local_finbert_assets(local_path) and not missing_core:
            return
        self.logger.info("Downloading FinBERT snapshot %s into %s", model_id, local_path)
        for filename in missing_core:
            url = f"https://huggingface.co/{model_id}/resolve/main/{filename}"
            target = local_path / filename
            self._download_file(url, target)
        if not any((local_path / name).exists() for name in self._finbert_weight_candidates):
            downloaded_weight = False
            for filename in self._finbert_weight_candidates:
                url = f"https://huggingface.co/{model_id}/resolve/main/{filename}"
                target = local_path / filename
                try:
                    self._download_file(url, target)
                    downloaded_weight = True
                    break
                except Exception as exc:
                    self.logger.info("FinBERT weight candidate failed %s: %s", filename, exc)
            if not downloaded_weight:
                raise RuntimeError("Could not download any FinBERT weight file")
        for filename in self._finbert_optional_files:
            target = local_path / filename
            if target.exists():
                continue
            url = f"https://huggingface.co/{model_id}/resolve/main/{filename}"
            try:
                self._download_file(url, target)
            except Exception:
                continue

    def _download_file(self, url: str, target: Path) -> None:
        headers = {"User-Agent": "AdaptiveTradingWorkstation/1.0"}
        request_kwargs = {"headers": headers, "timeout": 60, "stream": True}
        try:
            response = requests.get(url, **request_kwargs)
        except requests_exceptions.SSLError:
            if not self.config.allow_insecure_ssl_fallback:
                raise
            self.logger.warning("FinBERT SSL verification failed for %s, retrying with verify=False", url)
            response = requests.get(url, verify=False, **request_kwargs)
        response.raise_for_status()
        with target.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)

    def _maybe_refresh_news_feed(self, symbol: str, as_of: pd.Timestamp) -> None:
        if self.ingest_service is None:
            return
        timestamp = pd.Timestamp(as_of)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")
        now_utc = pd.Timestamp.utcnow()
        if abs(now_utc - timestamp) > pd.Timedelta(hours=12):
            return
        symbols = sorted({item for item in ([symbol] + self.tracked_symbols) if str(item).strip()})
        try:
            self.ingest_service.refresh(symbols=symbols, force=False)
        except Exception as exc:
            self.logger.info("News ingest refresh skipped: %s", exc)

    def _match_symbol(self, record: dict[str, object], symbol: str) -> bool:
        target = str(symbol or "").strip().upper()
        if not target:
            return False
        symbols = [str(item).strip().upper() for item in list(record.get("symbols", []))]
        if target in symbols:
            return True
        alias = target.split(".", 1)[0]
        if alias != target and alias in symbols:
            return True
        text = str(record.get("text", "") or "").upper()
        return target in text or alias in text

    def _recent_records(self, symbol: str, as_of: pd.Timestamp) -> list[dict[str, object]]:
        records = self._ensure_records()
        if not records:
            return []
        upper_bound = pd.Timestamp(as_of).tz_convert("UTC") if pd.Timestamp(as_of).tzinfo else pd.Timestamp(as_of, tz="UTC")
        lower_bound = upper_bound - pd.Timedelta(minutes=max(int(self.config.lookback_minutes), 1))
        selected = [
            item
            for item in records
            if lower_bound <= item["timestamp"] <= upper_bound and self._match_symbol(item, symbol)
        ]
        return selected[-8:]

    def _heuristic_vector(self, records: list[dict[str, object]]) -> SentimentVector:
        if not records:
            return SentimentVector()
        texts = [str(item.get("text", "") or "").lower() for item in records]
        joined = " ".join(texts)
        positive_hits = sum(keyword in joined for keyword in POSITIVE_KEYWORDS)
        negative_hits = sum(keyword in joined for keyword in NEGATIVE_KEYWORDS)
        volatility_hits = sum(keyword in joined for keyword in VOLATILITY_KEYWORDS)
        total_direction_hits = positive_hits + negative_hits
        direction = 0.0
        if total_direction_hits > 0:
            direction = (positive_hits - negative_hits) / max(total_direction_hits, 1)
        confidence = min(1.0, abs(direction) * 0.55 + min(len(records), 4) * 0.08 + (0.10 if total_direction_hits > 0 else 0.0))
        volatility_impact = min(1.0, volatility_hits / max(len(VOLATILITY_KEYWORDS) * 0.35, 1.0))
        return SentimentVector(
            direction=float(np.clip(direction, -1.0, 1.0)),
            confidence=float(np.clip(confidence, 0.0, 1.0)),
            volatility_impact=float(np.clip(volatility_impact, 0.0, 1.0)),
            record_count=len(records),
        )

    def build_vector(self, symbol: str, as_of: pd.Timestamp) -> SentimentVector:
        timestamp = pd.Timestamp(as_of)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")
        self._ensure_records()
        cache_key = (
            str(symbol or "").strip().upper(),
            int(timestamp.value // 10**9),
            float(self._cached_mtime),
        )
        cached = self._vector_cache.get(cache_key)
        if cached is not None:
            return cached
        records = self._recent_records(symbol, as_of)
        if not records:
            vector = SentimentVector()
            self._cache_vector(cache_key, vector)
            return vector
        classifier = self._load_classifier()
        if classifier is None:
            vector = self._heuristic_vector(records)
            self._cache_vector(cache_key, vector)
            return vector
        texts = [str(item.get("text", "") or "")[:700] for item in records]
        try:
            results = classifier(texts)
            mapped: list[float] = []
            confidence: list[float] = []
            for result in results:
                label = str(result.get("label", "") or "").strip().lower()
                score = float(result.get("score", 0.0) or 0.0)
                if "neg" in label or "bear" in label:
                    mapped.append(-score)
                elif "pos" in label or "bull" in label:
                    mapped.append(score)
                else:
                    mapped.append(0.0)
                confidence.append(score)
            heuristic = self._heuristic_vector(records)
            direction = float(np.clip(np.mean(mapped), -1.0, 1.0))
            conf = float(np.clip(np.mean(confidence), 0.0, 1.0))
            if conf < float(self.config.min_confidence):
                direction *= conf / max(float(self.config.min_confidence), 1e-6)
            vector = SentimentVector(
                direction=direction,
                confidence=max(conf, heuristic.confidence * 0.75),
                volatility_impact=heuristic.volatility_impact,
                record_count=len(records),
            )
            self._cache_vector(cache_key, vector)
            return vector
        except Exception as exc:
            self.logger.info("Sentiment classifier inference fallback: %s", exc)
            self.provider_status = f"inference_fallback:{type(exc).__name__}"
            vector = self._heuristic_vector(records)
            self._cache_vector(cache_key, vector)
            return vector

    def _cache_vector(self, cache_key: tuple[str, int, float], vector: SentimentVector) -> None:
        self._vector_cache[cache_key] = vector
        if len(self._vector_cache) > self._vector_cache_limit:
            overflow = len(self._vector_cache) - self._vector_cache_limit
            for key in list(self._vector_cache.keys())[:overflow]:
                self._vector_cache.pop(key, None)

    def annotate_frame(self, symbol: str, frame: pd.DataFrame) -> pd.DataFrame:
        enriched = frame.copy()
        if frame.empty:
            return enriched
        self._maybe_refresh_news_feed(symbol, pd.Timestamp(frame.index[-1]))
        if not self.feed_path.exists():
            enriched["news_sentiment_direction"] = 0.0
            enriched["news_sentiment_confidence"] = 0.0
            enriched["news_volatility_impact"] = 0.0
            enriched["news_sentiment_records"] = 0.0
            return enriched
        directions: list[float] = []
        confidences: list[float] = []
        volatility_impact: list[float] = []
        record_counts: list[float] = []
        for timestamp in frame.index:
            vector = self.build_vector(symbol, pd.Timestamp(timestamp))
            directions.append(vector.direction)
            confidences.append(vector.confidence)
            volatility_impact.append(vector.volatility_impact)
            record_counts.append(float(vector.record_count))
        enriched["news_sentiment_direction"] = pd.Series(directions, index=frame.index, dtype=float).clip(-1.0, 1.0)
        enriched["news_sentiment_confidence"] = pd.Series(confidences, index=frame.index, dtype=float).clip(0.0, 1.0)
        enriched["news_volatility_impact"] = pd.Series(volatility_impact, index=frame.index, dtype=float).clip(0.0, 1.0)
        enriched["news_sentiment_records"] = pd.Series(record_counts, index=frame.index, dtype=float)
        return enriched
