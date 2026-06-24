from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time, timezone

import pandas as pd

logger = logging.getLogger(__name__)

HIGH_IMPACT_EVENTS = {
    "FOMC": time(18, 0),
    "NFP": time(12, 30),
    "CPI": time(12, 30),
    "ECB": time(11, 45),
    "BOE": time(11, 0),
    "BOJ": time(3, 0),
    "RBA": time(0, 30),
    "SNB": time(8, 30),
}

ROLLOVER_WINDOWS = {
    "default": (time(21, 0), time(22, 0)),
    "US": (time(21, 0), time(22, 0)),
    "AU": (time(21, 0), time(22, 30)),
}


@dataclass(slots=True)
class SessionGateResult:
    blocked: bool
    reason: str
    minutes_to_event: float
    in_rollover: bool
    session: str


class SessionGate:
    def __init__(
        self,
        pre_event_minutes: float = 15.0,
        rollover_enabled: bool = True,
        session_filter: str = "london_ny",
        block_low_liquidity: bool = True,
        low_liquidity_hour_start: time = time(21, 0),
        low_liquidity_hour_end: time = time(0, 0),
    ) -> None:
        self.pre_event_minutes = pre_event_minutes
        self.rollover_enabled = rollover_enabled
        self.session_filter = session_filter
        self.block_low_liquidity = block_low_liquidity
        self.low_liquidity_hour_start = low_liquidity_hour_start
        self.low_liquidity_hour_end = low_liquidity_hour_end

    def check_bar(self, bar_time: pd.Timestamp) -> SessionGateResult:
        if bar_time.tzinfo is None:
            bar_time = bar_time.tz_localize("UTC")
        utc_time = bar_time.astimezone(timezone.utc)
        current_time = utc_time.replace(tzinfo=None).time()

        session = self._detect_session(current_time)

        rollover_start, rollover_end = ROLLOVER_WINDOWS.get(self.session_filter, ROLLOVER_WINDOWS["default"])
        in_rollover = False
        if self.rollover_enabled:
            if rollover_start <= rollover_end:
                in_rollover = rollover_start <= current_time <= rollover_end
            else:
                in_rollover = current_time >= rollover_start or current_time <= rollover_end

        if in_rollover:
            return SessionGateResult(
                blocked=True,
                reason=f"Rollover window ({rollover_start.strftime('%H:%M')}-{rollover_end.strftime('%H:%M')} UTC)",
                minutes_to_event=0.0,
                in_rollover=True,
                session=session,
            )

        minutes_to_event = self._minutes_to_nearest_event(utc_time)
        if minutes_to_event <= self.pre_event_minutes:
            event_name = self._nearest_event_name(utc_time)
            return SessionGateResult(
                blocked=True,
                reason=f"High-impact event {event_name} in {minutes_to_event:.0f}min",
                minutes_to_event=minutes_to_event,
                in_rollover=False,
                session=session,
            )

        if self.block_low_liquidity and self._is_low_liquidity(current_time):
            return SessionGateResult(
                blocked=True,
                reason=f"Low-liquidity hour ({current_time.strftime('%H:%M')} UTC)",
                minutes_to_event=minutes_to_event,
                in_rollover=False,
                session=session,
            )

        if self.session_filter != "all":
            if not self._is_allowed_session(session):
                return SessionGateResult(
                    blocked=True,
                    reason=f"Session '{session}' not in filter '{self.session_filter}'",
                    minutes_to_event=minutes_to_event,
                    in_rollover=False,
                    session=session,
                )

        return SessionGateResult(
            blocked=False,
            reason="",
            minutes_to_event=minutes_to_event,
            in_rollover=False,
            session=session,
        )

    def apply_to_frame(self, frame: pd.DataFrame, time_col: str = "time") -> pd.DataFrame:
        if frame.empty:
            return frame
        result_frame = frame.copy()
        if time_col not in result_frame.columns:
            if isinstance(result_frame.index, pd.DatetimeIndex):
                times = result_frame.index
            else:
                return result_frame
        else:
            times = pd.to_datetime(result_frame[time_col], errors="coerce", utc=True)

        blocked = []
        reasons = []
        sessions = []
        for t in times:
            if pd.isna(t):
                blocked.append(False)
                reasons.append("")
                sessions.append("unknown")
            else:
                gate = self.check_bar(t)
                blocked.append(gate.blocked)
                reasons.append(gate.reason)
                sessions.append(gate.session)

        result_frame["session_gate_blocked"] = blocked
        result_frame["session_gate_reason"] = reasons
        result_frame["market_session"] = sessions
        return result_frame

    def _detect_session(self, t: time) -> str:
        if time(0, 0) <= t < time(7, 0):
            return "asia"
        if time(7, 0) <= t < time(13, 0):
            return "london"
        if time(13, 0) <= t < time(16, 0):
            return "overlap"
        if time(16, 0) <= t < time(21, 0):
            return "new_york"
        return "off_hours"

    def _is_allowed_session(self, session: str) -> bool:
        f = self.session_filter.lower()
        if f == "all":
            return True
        if f == "london_ny":
            return session in ("london", "new_york", "overlap")
        if f == "london":
            return session in ("london", "overlap")
        if f == "new_york":
            return session in ("new_york", "overlap")
        if f == "asia":
            return session == "asia"
        return True

    def _is_low_liquidity(self, t: time) -> bool:
        if self.low_liquidity_hour_start <= self.low_liquidity_hour_end:
            return self.low_liquidity_hour_start <= t <= self.low_liquidity_hour_end
        return t >= self.low_liquidity_hour_start or t <= self.low_liquidity_hour_end

    def _minutes_to_nearest_event(self, utc_now: datetime) -> float:
        min_minutes = float("inf")
        today = utc_now.date()
        for _name, event_time in HIGH_IMPACT_EVENTS.items():
            event_dt = datetime.combine(today, event_time, tzinfo=timezone.utc)
            diff = (event_dt - utc_now).total_seconds() / 60.0
            if 0 <= diff <= 1440:
                min_minutes = min(min_minutes, diff)
            tomorrow = today + pd.Timedelta(days=1)
            event_dt_tomorrow = datetime.combine(tomorrow, event_time, tzinfo=timezone.utc)
            diff_tomorrow = (event_dt_tomorrow - utc_now).total_seconds() / 60.0
            if 0 <= diff_tomorrow <= 1440:
                min_minutes = min(min_minutes, diff_tomorrow)
        return min_minutes if min_minutes != float("inf") else 9999.0

    def _nearest_event_name(self, utc_now: datetime) -> str:
        min_minutes = float("inf")
        nearest = "Unknown"
        today = utc_now.date()
        for name, event_time in HIGH_IMPACT_EVENTS.items():
            event_dt = datetime.combine(today, event_time, tzinfo=timezone.utc)
            diff = (event_dt - utc_now).total_seconds() / 60.0
            if 0 <= diff < min_minutes:
                min_minutes = diff
                nearest = name
        return nearest
