from __future__ import annotations

import numpy as np
import pandas as pd

SEASONAL_FEATURE_COLUMNS = [
    "seasonal_day_of_month",
    "seasonal_month_end_proximity",
    "seasonal_quarter_end_proximity",
    "seasonal_week_of_month",
    "seasonal_turn_of_month",
    "seasonal_month_end_effect",
    "seasonal_quarter_end_effect",
    "seasonal_nfp_week",
    "seasonal_fomc_week",
    "seasonal_year_end_effect",
    "seasonal_summer_doldrums",
    "seasonal_january_effect",
]


def build_seasonal_features(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    if result.empty:
        for col in SEASONAL_FEATURE_COLUMNS:
            result[col] = 0.0
        return result

    if isinstance(result.index, pd.DatetimeIndex):
        dates = result.index
    elif "time" in result.columns:
        dates = pd.to_datetime(result["time"], errors="coerce", utc=True)
    elif "datetime" in result.columns:
        dates = pd.to_datetime(result["datetime"], errors="coerce", utc=True)
    else:
        for col in SEASONAL_FEATURE_COLUMNS:
            result[col] = 0.0
        return result

    if dates.tz is not None:
        dates = dates.tz_convert("UTC").tz_localize(None)

    day_of_month = pd.Series(dates.day, index=result.index)
    result["seasonal_day_of_month"] = day_of_month / 31.0

    days_in_month = pd.Series(dates.days_in_month, index=result.index)
    days_to_end = days_in_month - day_of_month
    result["seasonal_month_end_proximity"] = (1.0 - days_to_end / days_in_month).clip(0.0, 1.0)

    month = pd.Series(dates.month, index=result.index)
    quarter = (month - 1) // 3 + 1
    day_of_year = pd.Series(dates.dayofyear, index=result.index)
    quarter_start_day = ((quarter - 1) * 91)
    days_into_quarter = day_of_year - quarter_start_day
    result["seasonal_quarter_end_proximity"] = (1.0 - (days_into_quarter / 91).clip(0.0, 1.0))

    result["seasonal_week_of_month"] = ((day_of_month - 1) // 7) / 3.0

    result["seasonal_turn_of_month"] = ((day_of_month <= 3) | (day_of_month >= days_in_month - 2)).astype(float)

    result["seasonal_month_end_effect"] = np.where(
        (day_of_month <= 2) | (day_of_month >= days_in_month - 1),
        1.0,
        np.where((day_of_month <= 5) | (day_of_month >= days_in_month - 3), 0.5, 0.0),
    )

    result["seasonal_quarter_end_effect"] = np.where(
        (month.isin([3, 6, 9, 12])) & ((day_of_month >= 28) | (day_of_month <= 2)),
        1.0,
        0.0,
    )

    day_of_week = pd.Series(dates.dayofweek, index=result.index)
    day_of_year_series = pd.Series(dates.dayofyear, index=result.index)
    nfp_fridays = (day_of_week == 4) & ((day_of_year_series >= 1) & (day_of_year_series <= 8) |
                   (day_of_year_series >= 32) & (day_of_year_series <= 39) |
                   (day_of_year_series >= 60) & (day_of_year_series <= 67) |
                   (day_of_year_series >= 91) & (day_of_year_series <= 98) |
                   (day_of_year_series >= 121) & (day_of_year_series <= 128) |
                   (day_of_year_series >= 152) & (day_of_year_series <= 159) |
                   (day_of_year_series >= 182) & (day_of_year_series <= 189) |
                   (day_of_year_series >= 213) & (day_of_year_series <= 220) |
                   (day_of_year_series >= 244) & (day_of_year_series <= 251) |
                   (day_of_year_series >= 274) & (day_of_year_series <= 281) |
                   (day_of_year_series >= 305) & (day_of_year_series <= 312) |
                   (day_of_year_series >= 335) & (day_of_year_series <= 342))
    result["seasonal_nfp_week"] = nfp_fridays.astype(float)

    fomc_wednesdays = (day_of_week == 2) & (month.isin([1, 3, 5, 6, 7, 9, 11, 12])) & (day_of_month >= 15) & (day_of_month <= 22)
    result["seasonal_fomc_week"] = fomc_wednesdays.astype(float)

    result["seasonal_year_end_effect"] = np.where(
        (month == 12) & (day_of_month >= 15),
        1.0,
        np.where((month == 1) & (day_of_month <= 10), 0.7, 0.0),
    )

    result["seasonal_summer_doldrums"] = np.where(
        month.isin([7, 8]),
        0.7,
        0.0,
    )

    result["seasonal_january_effect"] = np.where(
        (month == 1) & (day_of_month <= 15),
        0.6,
        0.0,
    )

    return result
