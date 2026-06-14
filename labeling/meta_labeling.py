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
        signal_rows = df["primary_signal"] != 0
        dataset = df.loc[signal_rows].copy()
        dataset = dataset.dropna(subset=self.feature_columns + ["meta_label"])
        if dataset.empty:
            return MetaLabelingArtifacts(
                features=pd.DataFrame(columns=self.feature_columns),
                labels=pd.Series(dtype=int),
                weights=pd.Series(dtype=float),
            )
        return MetaLabelingArtifacts(
            features=dataset[self.feature_columns],
            labels=dataset["meta_label"].astype(int),
            weights=self.sample_weights(dataset),
        )
