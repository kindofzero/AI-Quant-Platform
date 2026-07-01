from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(slots=True)
class MetaLabelingArtifacts:
    features: pd.DataFrame
    labels: pd.Series
    weights: pd.Series


class MetaLabelingDatasetBuilder:
    def __init__(self, feature_columns: list[str]) -> None:
        self.feature_columns = feature_columns

    def sample_weights(self, df: pd.DataFrame) -> pd.Series:
        volatility_rank = df["volatility_20"].rank(pct=True).fillna(0.5)
        signal_weight = df["signal_strength"].abs().fillna(0.0)
        return 1.0 + volatility_rank + signal_weight

    def build(self, df: pd.DataFrame) -> MetaLabelingArtifacts:
        frame = df.copy()
        if "primary_signal" not in frame.columns:
            if "signal_strength" in frame.columns:
                signal = pd.to_numeric(frame["signal_strength"], errors="coerce").fillna(0.0)
                frame["primary_signal"] = signal.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
            elif "close" in frame.columns:
                close = pd.to_numeric(frame["close"], errors="coerce")
                direction = close.pct_change().fillna(0.0)
                frame["primary_signal"] = direction.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
            else:
                frame["primary_signal"] = 1
        signal_rows = frame["primary_signal"] != 0
        dataset = frame.loc[signal_rows].copy()
        present_features = [c for c in self.feature_columns if c in dataset.columns]
        dataset = dataset.dropna(subset=present_features + ["meta_label"])
        if dataset.empty:
            return MetaLabelingArtifacts(
                features=pd.DataFrame(columns=self.feature_columns),
                labels=pd.Series(dtype=int),
                weights=pd.Series(dtype=float),
            )
        return MetaLabelingArtifacts(
            features=dataset.reindex(columns=self.feature_columns, fill_value=0.0),
            labels=dataset["meta_label"].astype(int),
            weights=self.sample_weights(dataset),
        )