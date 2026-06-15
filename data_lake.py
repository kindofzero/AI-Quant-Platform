from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from runtime.data_quality import audit_market_frame


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_symbol(symbol: str) -> str:
    return symbol.replace("/", "_").replace(".", "_")


# DuckDB INTERVAL units we accept for OHLCV resampling. The rule is interpolated
# into the query (INTERVAL cannot be a bound parameter), so it is validated
# against this whitelist to keep it injection-safe.
_RESAMPLE_RULE_RE = re.compile(
    r"^\s*\d+\s+(second|minute|hour|day|week|month|year)s?\s*$", re.IGNORECASE
)


def _validate_resample_rule(rule: str) -> str:
    text = str(rule).strip().lower()
    if not _RESAMPLE_RULE_RE.match(text):
        raise ValueError(
            f"Invalid resample rule {rule!r}; expected e.g. '1 hour', '4 hours', '1 day'"
        )
    return text


@dataclass(slots=True)
class MarketDataSnapshot:
    snapshot_id: str
    source: str
    role: str
    symbol: str
    timeframe: str
    parquet_path: str
    row_count: int
    start_time: str
    end_time: str
    created_at: str
    columns: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class LocalDataLake:
    def __init__(self, project_root: Path, logger: logging.Logger | None = None) -> None:
        self.project_root = Path(project_root)
        self.lake_root = self.project_root / "data" / "lake"
        self.catalog_path = self.lake_root / "catalog.duckdb"
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.lake_root.mkdir(parents=True, exist_ok=True)
        self._ensure_catalog()

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.catalog_path))

    def _ensure_catalog(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS market_data_snapshots (
                    snapshot_id VARCHAR PRIMARY KEY,
                    zone VARCHAR,
                    source VARCHAR,
                    role VARCHAR,
                    symbol VARCHAR,
                    timeframe VARCHAR,
                    parquet_path VARCHAR,
                    row_count BIGINT,
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    created_at TIMESTAMP,
                    columns_json VARCHAR,
                    metadata_json VARCHAR
                )
                """
            )
            connection.execute("ALTER TABLE market_data_snapshots ADD COLUMN IF NOT EXISTS zone VARCHAR")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dataset_manifests (
                    manifest_id VARCHAR PRIMARY KEY,
                    manifest_type VARCHAR,
                    symbol VARCHAR,
                    timeframe VARCHAR,
                    manifest_path VARCHAR,
                    created_at TIMESTAMP,
                    start_date VARCHAR,
                    end_date VARCHAR,
                    bars BIGINT,
                    snapshot_ids_json VARCHAR,
                    metadata_json VARCHAR
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feature_set_versions (
                    version_id VARCHAR PRIMARY KEY,
                    symbol VARCHAR,
                    timeframe VARCHAR,
                    manifest_path VARCHAR,
                    created_at TIMESTAMP,
                    feature_count BIGINT,
                    columns_json VARCHAR,
                    metadata_json VARCHAR
                )
                """
            )

    def store_market_frame(
        self,
        frame: pd.DataFrame,
        *,
        symbol: str,
        timeframe: str,
        source: str,
        role: str,
        zone: str = "raw",
        metadata: dict[str, Any] | None = None,
    ) -> MarketDataSnapshot:
        if frame.empty:
            raise ValueError("Cannot store empty frame in data lake")

        metadata_payload = dict(metadata or {})
        try:
            metadata_payload["data_quality"] = audit_market_frame(frame, timeframe=timeframe)
        except Exception as exc:
            metadata_payload["data_quality"] = {
                "schema_version": "market_data_quality_v1",
                "status": "review",
                "warnings": [f"quality_audit_failed={exc}"],
                "errors": [],
            }

        created_at = _utc_now()
        snapshot_id = uuid.uuid4().hex
        safe_symbol = _safe_symbol(symbol)
        tf = timeframe.upper()
        first_ts = pd.Timestamp(frame.index.min()).tz_convert("UTC") if getattr(frame.index, "tz", None) else pd.Timestamp(frame.index.min(), tz="UTC")
        year = f"{first_ts.year:04d}"
        month = f"{first_ts.month:02d}"
        zone = zone.strip().lower() or "raw"
        destination_dir = self.lake_root / zone / safe_symbol / tf / year / month
        destination_dir.mkdir(parents=True, exist_ok=True)
        parquet_path = destination_dir / f"{source}_{created_at.strftime('%Y%m%dT%H%M%SZ')}_{snapshot_id[:8]}.parquet"

        payload = frame.reset_index().copy()
        payload.columns = [str(column) for column in payload.columns]
        payload.to_parquet(parquet_path, index=False)

        snapshot = MarketDataSnapshot(
            snapshot_id=snapshot_id,
            source=source,
            role=role,
            symbol=symbol,
            timeframe=tf,
            parquet_path=str(parquet_path.resolve()),
            row_count=int(len(frame)),
            start_time=str(pd.Timestamp(frame.index.min()).isoformat()),
            end_time=str(pd.Timestamp(frame.index.max()).isoformat()),
            created_at=created_at.isoformat(),
            columns=list(payload.columns),
            metadata=metadata_payload,
        )
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO market_data_snapshots (
                        snapshot_id, source, role, symbol, timeframe, parquet_path, row_count,
                        start_time, end_time, created_at, columns_json, metadata_json, zone
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        snapshot.snapshot_id,
                        snapshot.source,
                        snapshot.role,
                        snapshot.symbol,
                        snapshot.timeframe,
                        snapshot.parquet_path,
                        snapshot.row_count,
                        snapshot.start_time,
                        snapshot.end_time,
                        snapshot.created_at,
                        json.dumps(snapshot.columns),
                        json.dumps(snapshot.metadata),
                        zone,
                    ],
                )
        except duckdb.IOException as exc:
            snapshot.metadata["catalog_insert_status"] = "skipped_locked"
            snapshot.metadata["catalog_insert_error"] = str(exc)
            self.logger.warning(
                "Stored lake parquet snapshot %s for %s %s, but skipped DuckDB catalog insert because catalog is locked: %s",
                snapshot.snapshot_id,
                symbol,
                tf,
                exc,
            )
        self.logger.info(
            "Stored lake snapshot %s for %s %s rows=%s source=%s zone=%s",
            snapshot.snapshot_id,
            symbol,
            tf,
            snapshot.row_count,
            source,
            zone,
        )
        return snapshot

    def list_market_data_snapshots(
        self,
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
        source: str | None = None,
        role: str | None = None,
        zone: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        filters: list[str] = []
        params: list[Any] = []
        if symbol:
            filters.append("symbol = ?")
            params.append(symbol)
        if timeframe:
            filters.append("timeframe = ?")
            params.append(timeframe.upper())
        if source:
            filters.append("source = ?")
            params.append(source)
        if role:
            filters.append("role = ?")
            params.append(role)
        if zone:
            filters.append("coalesce(zone, 'raw') = ?")
            params.append(zone.lower())
        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        limit_clause = f"LIMIT {int(limit)}" if limit is not None else ""
        query = f"""
            SELECT
                snapshot_id, coalesce(zone, 'raw') AS zone, source, role, symbol, timeframe,
                parquet_path, row_count, start_time, end_time, created_at,
                columns_json, metadata_json
            FROM market_data_snapshots
            {where_clause}
            ORDER BY created_at DESC
            {limit_clause}
        """
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            results.append(
                {
                    "snapshot_id": row[0],
                    "zone": row[1],
                    "source": row[2],
                    "role": row[3],
                    "symbol": row[4],
                    "timeframe": row[5],
                    "parquet_path": row[6],
                    "row_count": row[7],
                    "start_time": row[8].isoformat() if row[8] is not None else "",
                    "end_time": row[9].isoformat() if row[9] is not None else "",
                    "created_at": row[10].isoformat() if row[10] is not None else "",
                    "columns": json.loads(row[11] or "[]"),
                    "metadata": json.loads(row[12] or "{}"),
                }
            )
        return results

    def load_market_frame(
        self,
        *,
        symbol: str,
        timeframe: str,
        zone: str = "raw",
        start_time: str | None = None,
        end_time: str | None = None,
        source: str | None = None,
        role: str | None = None,
        limit_snapshots: int | None = None,
    ) -> pd.DataFrame:
        snapshots = self.list_market_data_snapshots(
            symbol=symbol,
            timeframe=timeframe,
            source=source,
            role=role,
            zone=zone,
            limit=limit_snapshots,
        )
        if not snapshots:
            raise ValueError(f"No lake snapshots found for {symbol} {timeframe} zone={zone}")
        paths = [snapshot["parquet_path"] for snapshot in snapshots]
        query = "SELECT * FROM read_parquet(?)"
        filters: list[str] = []
        params: list[Any] = [paths]
        if start_time:
            filters.append('"time" >= ?')
            params.append(start_time)
        if end_time:
            filters.append('"time" <= ?')
            params.append(end_time)
        if filters:
            query += " WHERE " + " AND ".join(filters)
        with self._connect() as connection:
            frame = connection.execute(query, params).fetch_df()
        if frame.empty:
            raise ValueError(f"Lake query returned no rows for {symbol} {timeframe}")
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        frame = frame.sort_values("time").drop_duplicates(subset=["time"], keep="last").set_index("time")
        return frame

    @staticmethod
    def resample_ohlcv_frame(
        frame: pd.DataFrame,
        rule: str,
        *,
        time_column: str = "time",
    ) -> pd.DataFrame:
        """Resample an OHLCV frame to a coarser bar size with DuckDB.

        ``rule`` is a DuckDB INTERVAL spec, e.g. ``"1 hour"``, ``"4 hours"``,
        ``"1 day"``. Aggregation uses the standard OHLCV convention: open = first
        bar's open, high = max high, low = min low, close = last bar's close,
        volume = sum. Only the columns present in ``frame`` are aggregated, so this
        works on bare OHLCV as well as feature-enriched frames (extra columns are
        dropped). Returns a frame indexed by the bucket start time (UTC).
        """
        interval = _validate_resample_rule(rule)
        work = frame.copy()
        if time_column not in work.columns:
            # Accept a time-indexed frame (as returned by load_market_frame).
            if work.index.name == time_column or isinstance(work.index, pd.DatetimeIndex):
                work = work.reset_index()
        if time_column not in work.columns:
            raise ValueError(f"Frame has no '{time_column}' column or index to resample on")
        work[time_column] = pd.to_datetime(work[time_column], utc=True)

        columns = set(work.columns)
        selects = [f'time_bucket(INTERVAL \'{interval}\', "{time_column}") AS "{time_column}"']
        if "open" in columns:
            selects.append(f'arg_min("open", "{time_column}") AS "open"')
        if "high" in columns:
            selects.append('max("high") AS "high"')
        if "low" in columns:
            selects.append('min("low") AS "low"')
        if "close" in columns:
            selects.append(f'arg_max("close", "{time_column}") AS "close"')
        if "volume" in columns:
            selects.append('sum("volume") AS "volume"')
        query = f"SELECT {', '.join(selects)} FROM frame GROUP BY 1 ORDER BY 1"

        connection = duckdb.connect()
        try:
            connection.register("frame", work)
            resampled = connection.execute(query).fetch_df()
        finally:
            connection.close()
        resampled[time_column] = pd.to_datetime(resampled[time_column], utc=True)
        return resampled.set_index(time_column)

    def resample_market_frame(
        self,
        *,
        symbol: str,
        timeframe: str,
        rule: str,
        zone: str = "raw",
        start_time: str | None = None,
        end_time: str | None = None,
        source: str | None = None,
        role: str | None = None,
        limit_snapshots: int | None = None,
    ) -> pd.DataFrame:
        """Load stored OHLCV from the lake and resample it to ``rule`` via DuckDB.

        Convenience wrapper over :meth:`load_market_frame` +
        :meth:`resample_ohlcv_frame` for building coarser timeframes (e.g. H1/H4
        bars) on demand from finer cached data without re-fetching from MT5.
        """
        frame = self.load_market_frame(
            symbol=symbol,
            timeframe=timeframe,
            zone=zone,
            start_time=start_time,
            end_time=end_time,
            source=source,
            role=role,
            limit_snapshots=limit_snapshots,
        )
        return self.resample_ohlcv_frame(frame, rule)

    def list_dataset_manifests(
        self,
        *,
        manifest_type: str | None = None,
        symbol: str | None = None,
        timeframe: str | None = None,
        limit: int | None = 20,
    ) -> list[dict[str, Any]]:
        filters: list[str] = []
        params: list[Any] = []
        if manifest_type:
            filters.append("manifest_type = ?")
            params.append(manifest_type)
        if symbol:
            filters.append("symbol = ?")
            params.append(symbol)
        if timeframe:
            filters.append("timeframe = ?")
            params.append(timeframe.upper())
        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        limit_clause = f"LIMIT {int(limit)}" if limit is not None else ""
        query = f"""
            SELECT manifest_id, manifest_type, symbol, timeframe, manifest_path, created_at,
                   start_date, end_date, bars, snapshot_ids_json, metadata_json
            FROM dataset_manifests
            {where_clause}
            ORDER BY created_at DESC
            {limit_clause}
        """
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        manifests: list[dict[str, Any]] = []
        for row in rows:
            manifests.append(
                {
                    "manifest_id": row[0],
                    "manifest_type": row[1],
                    "symbol": row[2],
                    "timeframe": row[3],
                    "manifest_path": row[4],
                    "created_at": row[5].isoformat() if row[5] is not None else "",
                    "start_date": row[6],
                    "end_date": row[7],
                    "bars": row[8],
                    "snapshot_ids": json.loads(row[9] or "[]"),
                    "metadata": json.loads(row[10] or "{}"),
                }
            )
        return manifests

    def register_dataset_manifest(
        self,
        *,
        manifest_id: str,
        manifest_type: str,
        symbol: str,
        timeframe: str,
        manifest_path: str,
        start_date: str,
        end_date: str,
        bars: int,
        snapshot_ids: list[str],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO dataset_manifests (
                        manifest_id, manifest_type, symbol, timeframe, manifest_path,
                        created_at, start_date, end_date, bars, snapshot_ids_json, metadata_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        manifest_id,
                        manifest_type,
                        symbol,
                        timeframe.upper(),
                        manifest_path,
                        _utc_now().isoformat(),
                        start_date,
                        end_date,
                        int(bars),
                        json.dumps(snapshot_ids),
                        json.dumps(metadata or {}),
                    ],
                )
        except duckdb.IOException as exc:
            self.logger.warning(
                "Skipped DuckDB dataset manifest catalog insert for %s because catalog is locked: %s",
                manifest_path,
                exc,
            )

    def register_feature_set_version(
        self,
        *,
        version_id: str,
        symbol: str,
        timeframe: str,
        manifest_path: str,
        feature_columns: list[str],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO feature_set_versions (
                        version_id, symbol, timeframe, manifest_path, created_at,
                        feature_count, columns_json, metadata_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        version_id,
                        symbol,
                        timeframe.upper(),
                        manifest_path,
                        _utc_now().isoformat(),
                        int(len(feature_columns)),
                        json.dumps(feature_columns),
                        json.dumps(metadata or {}),
                    ],
                )
        except duckdb.IOException as exc:
            self.logger.warning(
                "Skipped DuckDB feature-set catalog insert for %s because catalog is locked: %s",
                version_id,
                exc,
            )

    def list_feature_set_versions(
        self,
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
        limit: int | None = 20,
    ) -> list[dict[str, Any]]:
        filters: list[str] = []
        params: list[Any] = []
        if symbol:
            filters.append("symbol = ?")
            params.append(symbol)
        if timeframe:
            filters.append("timeframe = ?")
            params.append(timeframe.upper())
        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        limit_clause = f"LIMIT {int(limit)}" if limit is not None else ""
        query = f"""
            SELECT version_id, symbol, timeframe, manifest_path, created_at,
                   feature_count, columns_json, metadata_json
            FROM feature_set_versions
            {where_clause}
            ORDER BY created_at DESC
            {limit_clause}
        """
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        versions: list[dict[str, Any]] = []
        for row in rows:
            versions.append(
                {
                    "version_id": row[0],
                    "symbol": row[1],
                    "timeframe": row[2],
                    "manifest_path": row[3],
                    "created_at": row[4].isoformat() if row[4] is not None else "",
                    "feature_count": row[5],
                    "feature_columns": json.loads(row[6] or "[]"),
                    "metadata": json.loads(row[7] or "{}"),
                }
            )
        return versions
