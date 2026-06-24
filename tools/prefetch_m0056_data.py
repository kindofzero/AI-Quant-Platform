"""Prefetch MT5 OHLCV data for M0056 XAUEUR M15 parameter sweep.

Downloads M15 and M1 data and caches to local parquet/csv.
After this, the sweep script reads from local cache instead of MT5.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import load_config, load_password_file
from data_manager import DataManager
from mt5_connector import MT5Connector


def main():
    config = load_config()
    cache_dir = ROOT / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    creds = load_password_file(config.password_file)
    connector = MT5Connector(terminal_path=config.terminal_path, credentials=creds)
    connector.ensure_connection()
    dm = DataManager(connector, cache_dir=str(cache_dir))

    symbol = "XAUEUR"
    start = "2022-01-01"
    end = "2026-02-01"

    for tf in ["M15", "M1"]:
        print(f"\nDownloading {symbol} {tf} from {start} to {end}...")
        t0 = time.time()
        frame = dm.fetch_ohlcv_range(symbol, tf, start_date=start, end_date=end, use_cache=True)
        elapsed = time.time() - t0
        print(f"  -> {len(frame)} bars cached in {elapsed:.1f}s")
        print(f"  -> Range: {frame.index.min()} to {frame.index.max()}")

    print(f"\nDone! Cache dir: {cache_dir}")
    connector.shutdown()


if __name__ == "__main__":
    main()
