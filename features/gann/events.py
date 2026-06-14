from __future__ import annotations

import pandas as pd


EVENT_FEATURE_COLUMNS: list[str] = []


def build_event_features(frame: pd.DataFrame, *, prefix: str = "gann_") -> pd.DataFrame:
    return pd.DataFrame(index=frame.index)
