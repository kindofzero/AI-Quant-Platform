from __future__ import annotations

import csv
import json
import math
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import AppConfig, load_config
from layer_presets import get_stack_scenarios, scenario_rating


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _read_jsonl(path: Path, limit: int = 100) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            raw = line.strip()
            if not raw:
                continue
            value = json.loads(raw)
            if isinstance(value, dict):
                rows.append(value)
    except Exception:
        return rows[-limit:]
    return rows[-limit:]


def _read_csv_rows(path: Path, limit: int = 500) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    except Exception:
        return []
    return rows[: max(int(limit), 1)]


def _tail_text(path: Path, max_lines: int = 120) -> list[str]:
    if not path.exists() or not path.is_file():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    return lines[-max_lines:]


@dataclass(slots=True)
class ResearchHypothesis:
    title: str
    rationale: str
    experiment: str
    expected_metric: str
    priority: int
    risk: str
    source: str


@dataclass(slots=True)
class ExperimentPlan:
    experiment_id: str
    title: str
    hypothesis: str
    priority: int
    symbol: str
    timeframe: str
    engine: str
    setup: dict[str, Any]
    control_changes: list[dict[str, Any]]
    success_metric: str
    failure_metric: str
    safety: str
    command_hint: str


@dataclass(slots=True)
class BacktestVerdict:
    title: str
    verdict: str
    severity: str
    evidence: str
    recommended_action: str
    row: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ResearchCycle:
    created_at: str
    objective: str
    observations: list[str] = field(default_factory=list)
    hypotheses: list[ResearchHypothesis] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    report_path: str = ""
    context_path: str = ""
    codex_request_path: str = ""
    experiment_queue_path: str = ""


@dataclass(slots=True)
class CodexDialogueMessage:
    message_id: str
    created_at: str
    role: str
    status: str
    objective: str
    body: str
    context_path: str = ""
    linked_cycle_at: str = ""


@dataclass(slots=True)
class ResearchAgentNote:
    role: str
    team: str
    verdict: str
    confidence: float
    evidence: str
    proposal: str
    safety_gate: str


@dataclass(slots=True)
class ImprovementProposal:
    proposal_id: str
    title: str
    category: str
    priority: int
    expected_gain: str
    risk: str
    rationale: str
    affected_files: list[str]
    validation: list[str]
    safety_gate: str
    status: str = "proposed"


class TradingResearchSupervisor:
    """Read-only research supervisor that turns bot evidence into testable ideas."""

    def __init__(self, project_root: str | Path, config: AppConfig | None = None) -> None:
        self.project_root = Path(project_root)
        self.config = config or load_config(self.project_root / "config.json")
        self.output_dir = self.project_root / str(getattr(self.config, "research_supervisor_output_dir", "research/supervisor") or "research/supervisor")
        self.memory_path = self.output_dir / "research_supervisor_memory.json"
        self.latest_report_path = self.output_dir / "latest_report.json"
        self.latest_context_path = self.output_dir / "assistant_context.md"
        self.hypotheses_path = self.output_dir / "hypotheses_queue.json"
        self.codex_requests_path = self.output_dir / "codex_requests.jsonl"
        self.codex_responses_path = self.output_dir / "codex_responses.jsonl"
        self.latest_codex_request_path = self.output_dir / "latest_codex_request.md"
        self.latest_codex_response_path = self.output_dir / "latest_codex_response.md"
        self.dialogue_state_path = self.output_dir / "dialogue_state.json"
        self.experiment_queue_path = self.output_dir / "experiment_queue.json"
        self.result_judgement_path = self.output_dir / "result_judgement.json"
        self.no_trade_audit_path = self.output_dir / "no_trade_audit.json"
        self.backtest_quality_gate_path = self.output_dir / "backtest_quality_gate.json"
        self.model_lineage_audit_path = self.output_dir / "model_lineage_audit.json"
        self.autoscientist_cycle_path = self.output_dir / "autoscientist_cycle.json"
        self.agent_forum_path = self.output_dir / "agent_forum.json"
        self.improvement_proposals_path = self.output_dir / "improvement_proposals.json"
        self.implementation_stages_path = self.output_dir / "implementation_stages.json"
        self.learning_journal_path = self.output_dir / "learning_journal.jsonl"
        self.self_improvement_plan_path = self.output_dir / "self_improvement_plan.md"
        self.research_brief_path = self.output_dir / "codex_research_brief.md"
        self.next_actions_path = self.output_dir / "next_best_actions.json"

    def run_cycle(self, objective: str = "Improve trading scenarios safely") -> ResearchCycle:
        snapshot = self.collect_snapshot()
        observations = self._build_observations(snapshot)
        hypotheses = self._generate_hypotheses(snapshot, observations)
        warnings = self._build_warnings(snapshot)
        result_judgements = self._judge_backtest_results(snapshot)
        no_trade_audit = self._diagnose_no_trade_blockers(snapshot)
        backtest_quality_gate = self._build_backtest_quality_gate(snapshot, result_judgements, no_trade_audit)
        model_lineage_audit = self._audit_model_lineage(snapshot)
        experiment_queue = self._plan_experiments(
            snapshot=snapshot,
            hypotheses=hypotheses,
            judgements=result_judgements,
            no_trade_audit=no_trade_audit,
            model_lineage_audit=model_lineage_audit,
        )
        analysis_payload = {
            "result_judgements": [asdict(item) for item in result_judgements],
            "no_trade_audit": no_trade_audit,
            "backtest_quality_gate": backtest_quality_gate,
            "model_lineage_audit": model_lineage_audit,
            "experiment_queue": [asdict(item) for item in experiment_queue],
        }
        implementation_stages = self._build_master_roadmap_stages(
            snapshot=snapshot,
            backtest_quality_gate=backtest_quality_gate,
            model_lineage_audit=model_lineage_audit,
        )
        analysis_payload["implementation_stages"] = implementation_stages
        agent_forum = self._run_autoscientist_forum(
            snapshot=snapshot,
            observations=observations,
            hypotheses=hypotheses,
            judgements=result_judgements,
            no_trade_audit=no_trade_audit,
            model_lineage_audit=model_lineage_audit,
        )
        improvement_proposals = self._build_improvement_proposals(
            snapshot=snapshot,
            hypotheses=hypotheses,
            judgements=result_judgements,
            no_trade_audit=no_trade_audit,
            model_lineage_audit=model_lineage_audit,
            agent_forum=agent_forum,
        )
        autoscientist_payload = self._build_autoscientist_payload(
            objective=objective,
            snapshot=snapshot,
            hypotheses=hypotheses,
            experiment_queue=experiment_queue,
            agent_forum=agent_forum,
            improvement_proposals=improvement_proposals,
        )
        analysis_payload["autoscientist"] = autoscientist_payload
        analysis_payload["agent_forum"] = [asdict(item) for item in agent_forum]
        analysis_payload["improvement_proposals"] = [asdict(item) for item in improvement_proposals]
        next_actions = self._build_next_best_actions(snapshot=snapshot, analysis=analysis_payload)
        analysis_payload["next_best_actions"] = next_actions

        cycle = ResearchCycle(
            created_at=_utc_now(),
            objective=objective,
            observations=observations,
            hypotheses=hypotheses,
            warnings=warnings,
        )
        report_payload = {
            "created_at": cycle.created_at,
            "objective": cycle.objective,
            "snapshot": snapshot,
            "observations": observations,
            "hypotheses": [asdict(item) for item in hypotheses],
            "warnings": warnings,
            "analysis": analysis_payload,
        }
        _write_json(self.latest_report_path, report_payload)
        _write_json(self.result_judgement_path, analysis_payload["result_judgements"])
        _write_json(self.no_trade_audit_path, no_trade_audit)
        _write_json(self.backtest_quality_gate_path, backtest_quality_gate)
        _write_json(self.model_lineage_audit_path, model_lineage_audit)
        _write_json(self.experiment_queue_path, analysis_payload["experiment_queue"])
        _write_json(self.autoscientist_cycle_path, autoscientist_payload)
        _write_json(self.agent_forum_path, analysis_payload["agent_forum"])
        _write_json(self.improvement_proposals_path, analysis_payload["improvement_proposals"])
        _write_json(self.implementation_stages_path, implementation_stages)
        _write_json(self.next_actions_path, next_actions)
        self.self_improvement_plan_path.write_text(
            self._render_self_improvement_plan(improvement_proposals, agent_forum, autoscientist_payload),
            encoding="utf-8",
        )
        self.latest_context_path.write_text(self._render_context_markdown(cycle, snapshot, analysis_payload), encoding="utf-8")
        self.research_brief_path.write_text(
            self._render_codex_research_brief(cycle=cycle, snapshot=snapshot, analysis=analysis_payload),
            encoding="utf-8",
        )
        _write_json(self.hypotheses_path, [asdict(item) for item in hypotheses])
        self._update_memory(cycle)
        self._append_learning_journal(cycle, autoscientist_payload, improvement_proposals)
        if bool(getattr(self.config, "research_supervisor_dialogue_enabled", True)) and bool(getattr(self.config, "research_supervisor_auto_codex_request", True)):
            _request = self.create_codex_request(cycle=cycle, snapshot=snapshot)
            cycle.codex_request_path = str(self.latest_codex_request_path.resolve())

        cycle.report_path = str(self.latest_report_path.resolve())
        cycle.context_path = str(self.latest_context_path.resolve())
        cycle.experiment_queue_path = str(self.experiment_queue_path.resolve())
        return cycle

    def create_codex_request(
        self,
        cycle: ResearchCycle | None = None,
        snapshot: dict[str, Any] | None = None,
        question: str | None = None,
    ) -> CodexDialogueMessage:
        if cycle is None:
            report = _read_json(self.latest_report_path, {})
            cycle = ResearchCycle(
                created_at=str(report.get("created_at") or _utc_now()),
                objective=str(report.get("objective") or "Improve trading scenarios safely"),
                observations=[str(item) for item in report.get("observations", [])],
                hypotheses=[ResearchHypothesis(**item) for item in report.get("hypotheses", []) if isinstance(item, dict)],
                warnings=[str(item) for item in report.get("warnings", [])],
                report_path=str(self.latest_report_path.resolve()),
                context_path=str(self.latest_context_path.resolve()),
            )
            snapshot = report.get("snapshot", {}) if isinstance(report.get("snapshot"), dict) else {}
        if snapshot is None:
            snapshot = self.collect_snapshot()

        message_id = f"codex_req_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        body = self._render_codex_request_markdown(cycle, snapshot, question=question)
        message = CodexDialogueMessage(
            message_id=message_id,
            created_at=_utc_now(),
            role="research_supervisor",
            status="open",
            objective=cycle.objective,
            body=body,
            context_path=str(self.latest_context_path.resolve()),
            linked_cycle_at=cycle.created_at,
        )
        self.latest_codex_request_path.write_text(body, encoding="utf-8")
        _append_jsonl(self.codex_requests_path, asdict(message))
        self._update_dialogue_state(latest_request=asdict(message))
        return message

    def record_codex_response(self, response: str, message_id: str = "") -> CodexDialogueMessage:
        clean_response = str(response or "").strip()
        response_id = f"codex_resp_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        message = CodexDialogueMessage(
            message_id=response_id,
            created_at=_utc_now(),
            role="codex",
            status="recorded",
            objective="Codex response to Research Supervisor",
            body=clean_response,
            context_path=str(self.latest_context_path.resolve()),
            linked_cycle_at=message_id,
        )
        self.latest_codex_response_path.write_text(clean_response + "\n", encoding="utf-8")
        _append_jsonl(self.codex_responses_path, asdict(message))
        self._update_dialogue_state(latest_response=asdict(message))
        return message

    def collect_snapshot(self) -> dict[str, Any]:
        max_rows = int(getattr(self.config, "research_supervisor_max_leaderboard_rows", 500) or 500)
        leaderboard_rows = _read_csv_rows(self.project_root / "research" / "leaderboards" / "experiment_leaderboard.csv", max_rows)
        experiment_rows = _read_json(self.project_root / "research" / "experiments" / "experiment_registry.json", [])
        leaderboard_summary = _read_json(self.project_root / "research" / "leaderboards" / "experiment_leaderboard_summary.json", {})
        model_registry = _read_json(self.project_root / "training" / "registry" / "model_registry.json", [])
        version_status_files = list((self.project_root / "models" / "versions").glob("*/*/*/version_status.json"))
        report_files = list((self.project_root / "research" / "reports").glob("*.json"))
        decision_report_files = list((self.project_root / "outputs" / "decision_reports").glob("*.json"))
        log_files = sorted((self.project_root / "logs").glob("*.log"), key=lambda item: item.stat().st_mtime if item.exists() else 0, reverse=True)

        scenarios = []
        for scenario in get_stack_scenarios():
            rating = scenario_rating(scenario.key)
            scenarios.append(
                {
                    "key": scenario.key,
                    "title": scenario.title,
                    "family": scenario.stack_family,
                    "preset": scenario.base_preset_key,
                    "rank": rating.get("rank"),
                    "score": rating.get("score"),
                    "risk": rating.get("risk"),
                    "summary": rating.get("summary"),
                }
            )

        return {
            "created_at": _utc_now(),
            "config": self._config_snapshot(),
            "scenarios": scenarios,
            "leaderboard": self._summarize_leaderboard(leaderboard_rows),
            "leaderboard_rows_sample": leaderboard_rows[:20],
            "leaderboard_rows_recent": [self._compact_row(self._enrich_leaderboard_row(row)) for row in leaderboard_rows[:80]],
            "leaderboard_summary": leaderboard_summary,
            "experiment_count": len(experiment_rows) if isinstance(experiment_rows, list) else 0,
            "model_registry_count": len(model_registry) if isinstance(model_registry, list) else 0,
            "model_registry_sample": model_registry[:25] if isinstance(model_registry, list) else [],
            "model_version_count": len(version_status_files),
            "research_report_count": len(report_files),
            "latest_training_reports": self._summarize_training_reports(report_files),
            "latest_decision_reports": self._summarize_decision_reports(decision_report_files),
            "codex_dialogue": self._summarize_codex_dialogue(),
            "latest_logs": [{"path": str(path), "tail": _tail_text(path, 80)} for path in log_files[:2]],
            "paths": {
                "leaderboard_csv": str((self.project_root / "research" / "leaderboards" / "experiment_leaderboard.csv").resolve()),
                "experiment_registry": str((self.project_root / "research" / "experiments" / "experiment_registry.json").resolve()),
                "model_registry": str((self.project_root / "training" / "registry" / "model_registry.json").resolve()),
            },
        }

    def _enrich_leaderboard_row(self, row: dict[str, Any]) -> dict[str, Any]:
        item = dict(row)
        raw_trades = row.get("trades")
        item["net_pnl_num"] = _safe_float(row.get("net_pnl"))
        item["win_rate_num"] = _safe_float(str(row.get("win_rate", "")).replace("%", ""))
        if item["win_rate_num"] > 1.0:
            item["win_rate_num"] = item["win_rate_num"] / 100.0
        item["profit_factor_num"] = _safe_float(row.get("profit_factor"))
        item["drawdown_num"] = _safe_float(str(row.get("drawdown", row.get("max_drawdown", ""))).replace("%", ""))
        if item["drawdown_num"] > 1.0:
            item["drawdown_num"] = item["drawdown_num"] / 100.0
        item["trades_num"] = None if raw_trades is None or str(raw_trades).strip() == "" else _safe_float(raw_trades)
        item["trades_known"] = item["trades_num"] is not None
        item["research_score"] = (
            item["net_pnl_num"]
            + item["profit_factor_num"] * 100.0
            + item["win_rate_num"] * 250.0
            - item["drawdown_num"] * 350.0
        )
        return item

    def _summarize_training_reports(self, report_files: list[Path]) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        for path in sorted(report_files, key=lambda item: item.stat().st_mtime if item.exists() else 0, reverse=True)[:20]:
            payload = _read_json(path, {})
            if not isinstance(payload, dict):
                continue
            components = payload.get("components", [])
            feature_count = payload.get("feature_count")
            sample_count = payload.get("sample_count")
            model_path = payload.get("model_path") or payload.get("artifact_path") or ""
            if isinstance(components, list):
                for component in components:
                    if not isinstance(component, dict):
                        continue
                    if component.get("component") in {"catboost_meta", "training_dataset_builder"}:
                        feature_count = feature_count or component.get("feature_count")
                        sample_count = sample_count or component.get("sample_count")
                        model_path = model_path or component.get("artifact_path") or ""
            summaries.append(
                {
                    "path": str(path.resolve()),
                    "name": path.name,
                    "status": payload.get("status", ""),
                    "feature_count": int(_safe_float(feature_count, 0.0)),
                    "sample_count": int(_safe_float(sample_count, 0.0)),
                    "model_path": model_path,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                }
            )
        return summaries

    def _summarize_decision_reports(self, report_files: list[Path]) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        for path in sorted(report_files, key=lambda item: item.stat().st_mtime if item.exists() else 0, reverse=True)[:20]:
            payload = _read_json(path, {})
            if not isinstance(payload, dict):
                continue
            diagnostics = payload.get("decision_diagnostics")
            stats = payload.get("stats")
            stack = payload.get("stack")
            if not isinstance(diagnostics, dict):
                diagnostics = {}
            if not isinstance(stats, dict):
                stats = {}
            if not isinstance(stack, dict):
                stack = {}
            skipped = diagnostics.get("skipped_signals")
            if not isinstance(skipped, dict):
                skipped = {}
            biggest_blocker = ""
            if skipped:
                biggest_blocker = str(max(skipped.items(), key=lambda item: _safe_float(item[1]))[0])
            summaries.append(
                {
                    "path": str(path.resolve()),
                    "symbol": payload.get("symbol", ""),
                    "timeframe": payload.get("timeframe", ""),
                    "scenario": stack.get("scenario", ""),
                    "family": stack.get("family", ""),
                    "trades": int(_safe_float(stats.get("trades"), 0.0)),
                    "net_pnl": round(_safe_float(stats.get("net_pnl"), 0.0), 2),
                    "win_rate": round(_safe_float(stats.get("win_rate"), 0.0), 4),
                    "profit_factor": round(_safe_float(stats.get("profit_factor"), 0.0), 3),
                    "quality_status": stats.get("quality_status", ""),
                    "biggest_blocker": biggest_blocker,
                    "created_at": payload.get("created_at", ""),
                }
            )
        return summaries

    def _summarize_codex_dialogue(self) -> dict[str, Any]:
        requests = _read_jsonl(self.codex_requests_path, 50)
        responses = _read_jsonl(self.codex_responses_path, 50)
        latest_response = responses[-1] if responses else {}
        latest_request = requests[-1] if requests else {}
        return {
            "requests": len(requests),
            "responses": len(responses),
            "latest_request_id": latest_request.get("message_id", ""),
            "latest_response_id": latest_response.get("message_id", ""),
            "latest_response_preview": str(latest_response.get("body", ""))[:700],
        }

    def _config_snapshot(self) -> dict[str, Any]:
        selected_scenario = getattr(self.config, "selected_stack_scenario", "")
        return {
            "symbols": list(getattr(self.config, "symbols", [])),
            "timeframe": getattr(self.config, "timeframe", ""),
            "stack_family": getattr(self.config, "stack_family", ""),
            "scenario": selected_scenario,
            "selected_stack_scenario": selected_scenario,
            "selected_layer_preset": getattr(self.config, "selected_layer_preset", ""),
            "sequence_backend": getattr(self.config, "sequence_backend", ""),
            "foundation_mode": getattr(self.config, "next_gen_foundation_mode", ""),
            "experimental_runtime": getattr(self.config, "experimental_foundation_runtime", ""),
            "risk_per_trade": getattr(self.config, "risk_per_trade", 0.0),
            "entry_confidence_threshold": getattr(self.config, "entry_confidence_threshold", 0.0),
            "max_trades_per_day": getattr(self.config, "max_trades_per_day", 0),
            "active_layers": self.config.layer_toggles.active_layers(),
        }

    def _summarize_leaderboard(self, rows: list[dict[str, str]]) -> dict[str, Any]:
        if not rows:
            return {"rows": 0, "best_by_score": [], "best_by_win_rate": [], "zero_trade_like": 0, "families": {}}

        enriched: list[dict[str, Any]] = []
        for row in rows:
            enriched.append(self._enrich_leaderboard_row(row))

        best_by_score = sorted(enriched, key=lambda item: (item["research_score"], item["net_pnl_num"]), reverse=True)[:5]
        best_by_win_rate = sorted(enriched, key=lambda item: (item["win_rate_num"], item["net_pnl_num"]), reverse=True)[:5]
        families: dict[str, dict[str, Any]] = {}
        for item in enriched:
            family = str(item.get("stack_family") or "-")
            current = families.setdefault(family, {"rows": 0, "best_score": -1e18, "best": None})
            current["rows"] += 1
            if item["research_score"] > current["best_score"]:
                current["best_score"] = item["research_score"]
                current["best"] = self._compact_row(item)

        return {
            "rows": len(rows),
            "best_by_score": [self._compact_row(item) for item in best_by_score],
            "best_by_win_rate": [self._compact_row(item) for item in best_by_win_rate],
            "zero_trade_like": sum(
                1
                for item in enriched
                if item.get("trades_known") and item.get("trades_num", 0.0) <= 0.0 and item.get("run_type") in {"python_backtest", "mt5_backtest"}
            ),
            "families": families,
        }

    def _compact_row(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "time": row.get("time") or row.get("created_at") or "",
            "run_type": row.get("run_type") or row.get("mode") or "",
            "symbol": row.get("symbol") or "",
            "timeframe": row.get("tf") or row.get("timeframe") or "",
            "family": row.get("stack_family") or row.get("family") or "",
            "scenario": row.get("scenario") or row.get("stack_variant") or "",
            "net_pnl": round(_safe_float(row.get("net_pnl_num", row.get("net_pnl"))), 2),
            "win_rate": round(_safe_float(row.get("win_rate_num", row.get("win_rate"))), 4),
            "profit_factor": round(_safe_float(row.get("profit_factor_num", row.get("profit_factor"))), 3),
            "drawdown": round(_safe_float(row.get("drawdown_num", row.get("drawdown", row.get("max_drawdown")))), 4),
            "trades": None if row.get("trades_num") is None else int(_safe_float(row.get("trades_num", row.get("trades")), 0.0)),
            "trades_known": bool(row.get("trades_known", row.get("trades") not in {None, ""})),
        }

    def _build_observations(self, snapshot: dict[str, Any]) -> list[str]:
        observations: list[str] = []
        leaderboard = snapshot.get("leaderboard", {})
        config = snapshot.get("config", {})
        observations.append(
            f"Поточний активний стек: scenario={config.get('selected_stack_scenario')}, family={config.get('stack_family')}, backend={config.get('sequence_backend')}."
        )
        observations.append(
            f"У leaderboard знайдено {leaderboard.get('rows', 0)} рядків; моделей у registry: {snapshot.get('model_registry_count', 0)}, model versions: {snapshot.get('model_version_count', 0)}."
        )
        best = (leaderboard.get("best_by_score") or [{}])[0]
        if best:
            observations.append(
                f"Найсильніший historical candidate за research-score: {best.get('symbol')} {best.get('timeframe')} {best.get('family')} {best.get('scenario')} | PnL={best.get('net_pnl')} | win={best.get('win_rate')} | PF={best.get('profit_factor')} | DD={best.get('drawdown')}."
            )
        if leaderboard.get("zero_trade_like", 0):
            observations.append(f"Є {leaderboard.get('zero_trade_like')} backtest-запусків з нульовою або майже нульовою кількістю угод.")
        decision_reports = snapshot.get("latest_decision_reports", [])
        if isinstance(decision_reports, list) and decision_reports:
            latest_decision = decision_reports[0]
            observations.append(
                "Останній decision report: "
                f"{latest_decision.get('symbol')} {latest_decision.get('timeframe')} "
                f"{latest_decision.get('family')}/{latest_decision.get('scenario')} | "
                f"trades={latest_decision.get('trades')} | biggest_blocker={latest_decision.get('biggest_blocker') or '-'}."
            )
        top_scenarios = snapshot.get("scenarios", [])[:5]
        if top_scenarios:
            observations.append("Топ scenario за системним рейтингом: " + ", ".join(str(item.get("key")) for item in top_scenarios) + ".")
        dialogue = snapshot.get("codex_dialogue", {})
        if dialogue.get("responses", 0):
            observations.append(
                f"Є {dialogue.get('responses')} відповідей Codex у research dialogue; остання відповідь: {dialogue.get('latest_response_preview', '')[:220]}."
            )
        return observations

    def _build_warnings(self, snapshot: dict[str, Any]) -> list[str]:
        warnings: list[str] = []
        config = snapshot.get("config", {})
        if "rl_risk_service" in config.get("active_layers", []) and _safe_float(config.get("risk_per_trade")) > 0.02:
            warnings.append("RL Risk увімкнений разом з risk_per_trade > 2%; для live краще знизити ризик до перевірки.")
        if snapshot.get("leaderboard", {}).get("rows", 0) < 5:
            warnings.append("Мало backtest/leaderboard даних. Research Supervisor може формувати ідеї, але confidence ще низький.")
        if str(config.get("experimental_runtime", "disabled")).lower() != "disabled":
            warnings.append("Experimental foundation runtime увімкнений. Це може сповільнювати UI/live і потребує окремого тесту.")
        return warnings

    def _generate_hypotheses(self, snapshot: dict[str, Any], observations: list[str]) -> list[ResearchHypothesis]:
        hypotheses: list[ResearchHypothesis] = []
        leaderboard = snapshot.get("leaderboard", {})
        best = (leaderboard.get("best_by_score") or [{}])[0]
        best_win = (leaderboard.get("best_by_win_rate") or [{}])[0]

        if best:
            hypotheses.append(
                ResearchHypothesis(
                    title="Exploit best historical family with strict forward replay",
                    rationale=f"Leaderboard має сильний кандидат: {best.get('symbol')} {best.get('timeframe')} {best.get('family')} {best.get('scenario')} з PnL={best.get('net_pnl')} і PF={best.get('profit_factor')}.",
                    experiment="Повторити цей самий setup на сусідньому forward-періоді, потім на MT5 tester; не міняти risk/deposit між A/B тестами.",
                    expected_metric="PF стабільний > 1.25, drawdown не росте непропорційно, trades не падають до нуля.",
                    priority=1,
                    risk="medium",
                    source="leaderboard",
                )
            )
        if best_win and _safe_float(best_win.get("win_rate")) >= 0.65:
            hypotheses.append(
                ResearchHypothesis(
                    title="Win-rate preservation test",
                    rationale=f"Є конфігурація з високим win rate: {best_win.get('symbol')} {best_win.get('timeframe')} {best_win.get('scenario')} win={best_win.get('win_rate')}.",
                    experiment="Зробити sweep take_profit_multiple/trailing_atr, щоб зберегти win rate, але підняти average trade.",
                    expected_metric="Win rate падає не більше ніж на 3-5 п.п., net PnL і PF ростуть.",
                    priority=2,
                    risk="low-medium",
                    source="leaderboard",
                )
            )
        if leaderboard.get("zero_trade_like", 0):
            hypotheses.append(
                ResearchHypothesis(
                    title="No-trade blocker audit",
                    rationale="Частина backtest-запусків не відкриває угоди; це часто означає конфлікт між AI Exit, strict risk, session/spread або confidence thresholds.",
                    experiment="Запустити один і той самий період 4 рази: baseline, AI Exit OFF, adaptive score lower by 0.05, strict risk OFF. Порівняти trades і PF.",
                    expected_metric="Виявити конкретний blocker, який прибирає trades без покращення PF/DD.",
                    priority=1,
                    risk="low",
                    source="diagnostics",
                )
            )
        hypotheses.append(
            ResearchHypothesis(
                title="Adaptive scalper lab-in-the-loop cycle",
                rationale="Нова концепція Adaptive AI Scalping 2026 потребує циклу як у AI scientist системах: спостереження, гіпотеза, тест, аналіз, уточнення.",
                experiment="На XAUUSD M15/M5 запустити mini-sweep adaptive_min_score 0.62/0.68/0.72, max_spread 20/28/35, SL ATR 0.65/0.8/1.0.",
                expected_metric="Знайти зону, де trades достатньо, DD контрольований, PF > baseline chronos_balanced.",
                priority=1,
                risk="medium-high",
                source="scenario_rating",
            )
        )
        hypotheses.append(
            ResearchHypothesis(
                title="Regime-conditioned scenario routing",
                rationale="Якщо різні scenarios перемагають у різних режимах, один універсальний scenario може бути гірший за router.",
                experiment="Для top-5 scenarios зберегти regime distribution і порівняти PnL/PF окремо для trend, mean-reversion, volatility expansion.",
                expected_metric="Знайти regime->scenario mapping, який покращує PF без збільшення DD.",
                priority=2,
                risk="medium",
                source="research_design",
            )
        )
        hypotheses.append(
            ResearchHypothesis(
                title="Portfolio risk budget ablation",
                rationale="Portfolio Optimization може зменшувати просадку, але іноді занадто душить PnL.",
                experiment="Порівняти hybrid_quant_smc_lab з portfolio ON/OFF та volatility_target 0.08/0.10/0.12 на однаковому періоді.",
                expected_metric="DD нижче мінімум на 10-20% при втраті PnL не більше 5-10%.",
                priority=3,
                risk="medium",
                source="portfolio_layer",
            )
        )
        return sorted(hypotheses, key=lambda item: item.priority)

    def _judge_backtest_results(self, snapshot: dict[str, Any]) -> list[BacktestVerdict]:
        recent_rows = [
            row
            for row in snapshot.get("leaderboard_rows_recent", [])
            if row.get("run_type") in {"python_backtest", "mt5_backtest"} and str(row.get("status", "finished")) != "launched"
        ]
        min_trades = int(getattr(self.config, "research_supervisor_min_trades_for_claim", 20) or 20)
        verdicts: list[BacktestVerdict] = []
        for row in recent_rows[:40]:
            trades_known = bool(row.get("trades_known"))
            trades = None if not trades_known else int(_safe_float(row.get("trades"), 0.0))
            pnl = _safe_float(row.get("net_pnl"), 0.0)
            win = _safe_float(row.get("win_rate"), 0.0)
            pf = _safe_float(row.get("profit_factor"), 0.0)
            drawdown = _safe_float(row.get("drawdown"), 0.0)
            label = f"{row.get('symbol')} {row.get('timeframe')} {row.get('family')} {row.get('scenario')}"

            if trades_known and trades is not None and trades <= 0:
                verdicts.append(
                    BacktestVerdict(
                        title=f"No-trade result: {label}",
                        verdict="blocked",
                        severity="high",
                        evidence="Backtest finished with zero trades. PnL/PF cannot be trusted because no market exposure was tested.",
                        recommended_action="Run No-trade blocker audit: AI Exit OFF, strict risk OFF, lower confidence, inspect spread/session/data availability.",
                        row=row,
                    )
                )
                continue
            if trades_known and trades is not None and trades < min_trades:
                verdicts.append(
                    BacktestVerdict(
                        title=f"Too few trades: {label}",
                        verdict="weak_evidence",
                        severity="medium",
                        evidence=f"Only {trades} trades. This can be luck even if PnL={pnl:.2f}, win={win:.2%}, PF={pf:.2f}.",
                        recommended_action=f"Do not promote to live. Extend period or lower only one blocker until trades >= {min_trades}.",
                        row=row,
                    )
                )
                continue
            if not trades_known:
                evidence_suffix = "Trade count is not present in leaderboard, so exposure quality is unknown."
                if pnl > 0 and pf >= 1.25 and drawdown <= 0.20:
                    verdicts.append(
                        BacktestVerdict(
                            title=f"Promising but trades unknown: {label}",
                            verdict="promising_needs_trade_count",
                            severity="medium",
                            evidence=f"PnL={pnl:.2f}, PF={pf:.2f}, win={win:.2%}, DD={drawdown:.2%}. {evidence_suffix}",
                            recommended_action="Open the report/trades CSV and confirm trade count before promoting this setup.",
                            row=row,
                        )
                    )
                    continue
                if pnl <= 0 or pf < 1.0:
                    verdicts.append(
                        BacktestVerdict(
                            title=f"Rejected candidate: {label}",
                            verdict="rejected",
                            severity="medium",
                            evidence=f"PnL={pnl:.2f}, PF={pf:.2f}, win={win:.2%}, DD={drawdown:.2%}. {evidence_suffix}",
                            recommended_action="Keep only for diagnostics; missing trade count makes this weaker evidence.",
                            row=row,
                        )
                    )
                    continue
            if pnl > 0 and pf >= 1.25 and drawdown <= 0.20:
                verdicts.append(
                    BacktestVerdict(
                        title=f"Promising candidate: {label}",
                        verdict="promising",
                        severity="low",
                        evidence=f"PnL={pnl:.2f}, PF={pf:.2f}, win={win:.2%}, DD={drawdown:.2%}, trades={trades}.",
                        recommended_action="Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.",
                        row=row,
                    )
                )
                continue
            if pnl > 0 and drawdown > 0.30:
                verdicts.append(
                    BacktestVerdict(
                        title=f"High drawdown candidate: {label}",
                        verdict="overfit_or_risk_too_high",
                        severity="high",
                        evidence=f"PnL is positive but drawdown is {drawdown:.2%}; this can destroy a small account before edge appears.",
                        recommended_action="Retest with lower risk, max DD stop, profit-lock and portfolio/risk filters. Do not use as live preset yet.",
                        row=row,
                    )
                )
                continue
            if pnl <= 0 or pf < 1.0:
                verdicts.append(
                    BacktestVerdict(
                        title=f"Rejected candidate: {label}",
                        verdict="rejected",
                        severity="medium",
                        evidence=f"PnL={pnl:.2f}, PF={pf:.2f}, win={win:.2%}, DD={drawdown:.2%}, trades={trades}.",
                        recommended_action="Keep only for diagnostics. Do not tune risk upward to rescue a negative setup.",
                        row=row,
                    )
                )

        return verdicts[:16]

    def _diagnose_no_trade_blockers(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        recent_rows = snapshot.get("leaderboard_rows_recent", [])
        zero_rows = [
            row
            for row in recent_rows
            if row.get("run_type") in {"python_backtest", "mt5_backtest"}
            and (
                (row.get("trades_known") and int(_safe_float(row.get("trades"), 0.0)) <= 0)
                or (
                    not row.get("trades_known")
                    and abs(_safe_float(row.get("net_pnl"), 0.0)) <= 1e-9
                    and _safe_float(row.get("profit_factor"), 0.0) <= 0.0
                )
            )
        ]
        config = snapshot.get("config", {})
        active_layers = set(config.get("active_layers", []))
        likely_blockers: list[dict[str, Any]] = []
        if "ai_exit_layer" in active_layers:
            likely_blockers.append({"blocker": "AI Exit Layer", "why": "AI Exit can reject weak entries before orders are opened.", "test": "Run same backtest with AI Exit OFF."})
        if "rl_risk_service" in active_layers:
            likely_blockers.append({"blocker": "RL Risk Service", "why": "RL risk can reduce position size/execution below practical threshold.", "test": "Run same backtest with RL Risk OFF and fixed risk."})
        if _safe_float(config.get("entry_confidence_threshold"), 0.0) >= 0.20:
            likely_blockers.append({"blocker": "Entry confidence threshold", "why": "High threshold can remove all model signals.", "test": "Lower confidence by 0.03-0.05 for one A/B test only."})
        if "strict_risk_gate" in " ".join(active_layers) or bool(getattr(self.config, "strict_risk_gate", False)):
            likely_blockers.append({"blocker": "Strict risk gate", "why": "Strict risk can reject trades when SL/TP/spread validation is tight.", "test": "Run same period with strict risk OFF, then inspect PF/DD."})

        log_keywords = {
            "confidence": 0,
            "spread": 0,
            "ai_exit": 0,
            "strict": 0,
            "skip": 0,
            "blocked": 0,
            "invalid params": 0,
            "rates": 0,
        }
        matched_log_lines: list[str] = []
        for item in snapshot.get("latest_logs", []):
            for line in item.get("tail", []):
                lower = str(line).lower()
                if any(keyword in lower for keyword in log_keywords):
                    matched_log_lines.append(str(line)[-300:])
                for keyword in log_keywords:
                    if keyword in lower:
                        log_keywords[keyword] += 1

        single_next_test = "Run baseline again with the same model/settings and verify trade count is written."
        if likely_blockers:
            single_next_test = str(likely_blockers[0].get("test") or single_next_test)
        if log_keywords.get("invalid params", 0) or log_keywords.get("rates", 0):
            single_next_test = "First fix/refresh MT5 history for the selected symbol/timeframe, then repeat baseline without changing model settings."
        elif log_keywords.get("spread", 0) > max(log_keywords.get("confidence", 0), log_keywords.get("ai_exit", 0)):
            single_next_test = "Run one A/B with a wider spread filter only; keep confidence, AI Exit and strict risk unchanged."

        return {
            "zero_trade_runs": len(zero_rows),
            "zero_trade_examples": zero_rows[:8],
            "likely_blockers": likely_blockers,
            "single_next_test": single_next_test,
            "log_keyword_counts": log_keywords,
            "matched_log_lines": matched_log_lines[-20:],
            "recommended_protocol": [
                "1. Повтори той самий період як baseline.",
                "2. Вимкни тільки AI Exit і повтори.",
                "3. Поверни AI Exit, вимкни тільки strict risk і повтори.",
                "4. Поверни strict risk, знизь confidence на 0.03-0.05 і повтори.",
                "5. Якщо trades з'явились, порівняй PF/DD, а не тільки кількість угод.",
            ],
        }

    def _build_backtest_quality_gate(
        self,
        snapshot: dict[str, Any],
        judgements: list[BacktestVerdict],
        no_trade_audit: dict[str, Any],
    ) -> dict[str, Any]:
        """First-class gate for zero-trade and weak-evidence backtests.

        The gate is intentionally advisory. It blocks promotion in research reports,
        but it never changes live settings or relaxes filters automatically.
        """
        min_trades = int(getattr(self.config, "research_supervisor_min_trades_for_claim", 20) or 20)
        blocked_verdicts = [item for item in judgements if item.verdict == "blocked"]
        weak_verdicts = [item for item in judgements if item.verdict in {"weak_evidence", "promising_needs_trade_count"}]
        rejected_verdicts = [item for item in judgements if item.verdict in {"rejected", "overfit_or_risk_too_high"}]
        promising_verdicts = [item for item in judgements if item.verdict == "promising"]

        candidates: list[dict[str, Any]] = []
        for verdict in blocked_verdicts + weak_verdicts:
            row = verdict.row or {}
            trades = row.get("trades")
            next_test = no_trade_audit.get("single_next_test") or "Repeat the same backtest with one blocker changed at a time."
            if verdict.verdict == "weak_evidence":
                next_test = f"Extend test period or lower only one blocker until trades >= {min_trades}; do not promote yet."
            if verdict.verdict == "promising_needs_trade_count":
                next_test = "Open report/trades CSV and backfill trade count before treating this as a candidate."
            candidates.append(
                {
                    "title": verdict.title,
                    "quality_status": verdict.verdict,
                    "severity": verdict.severity,
                    "symbol": row.get("symbol"),
                    "timeframe": row.get("timeframe"),
                    "family": row.get("family"),
                    "scenario": row.get("scenario"),
                    "run_type": row.get("run_type"),
                    "trades": trades,
                    "net_pnl": row.get("net_pnl"),
                    "profit_factor": row.get("profit_factor"),
                    "drawdown": row.get("drawdown"),
                    "blocking_reason": verdict.evidence,
                    "next_single_test": next_test,
                    "eligible_for_live_candidate": False,
                }
            )

        if blocked_verdicts:
            global_status = "blocked_results_need_audit"
            next_action = no_trade_audit.get("single_next_test") or "Run No-trade blocker isolation before any tuning."
        elif weak_verdicts:
            global_status = "weak_evidence_needs_more_trades"
            next_action = f"Increase evidence quality: require trades >= {min_trades} or confirm trade count from report."
        elif rejected_verdicts and not promising_verdicts:
            global_status = "no_promotable_candidate"
            next_action = "Do not tune risk upward. Choose a new scenario/model or run controlled A/B with strict drawdown checks."
        elif promising_verdicts:
            global_status = "promising_candidates_need_forward_mt5"
            next_action = "Run adjacent-period forward replay and MT5 parity before live promotion."
        else:
            global_status = "insufficient_recent_evidence"
            next_action = "Run at least one Python and one MT5 backtest with trade counts."

        return {
            "created_at": _utc_now(),
            "status": global_status,
            "min_trades_for_claim": min_trades,
            "counts": {
                "blocked": len(blocked_verdicts),
                "weak_evidence": len(weak_verdicts),
                "rejected_or_high_risk": len(rejected_verdicts),
                "promising": len(promising_verdicts),
            },
            "next_action": next_action,
            "promotion_rules": [
                "Never promote zero-trade results.",
                f"Require at least {min_trades} trades or an explicit manual exception.",
                "Require known trade count before trusting PnL/PF.",
                "Require MT5 parity or mark result as research-only.",
            ],
            "problem_rows": candidates[:20],
            "source_paths": {
                "leaderboard_csv": snapshot.get("paths", {}).get("leaderboard_csv", ""),
                "no_trade_audit": str(self.no_trade_audit_path.resolve()),
            },
        }

    def _audit_model_lineage(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        config = snapshot.get("config", {})
        symbols = [str(item) for item in config.get("symbols", [])] or [""]
        timeframe = str(config.get("timeframe") or "")
        family = str(config.get("stack_family") or "")
        registry = _read_json(self.project_root / "training" / "registry" / "model_registry.json", [])
        registry_rows = registry if isinstance(registry, list) else []
        issues: list[dict[str, Any]] = []
        matches: list[dict[str, Any]] = []
        catalog_matches: list[dict[str, Any]] = []
        seen_catalog_paths: set[str] = set()

        for symbol in symbols:
            symbol_variants = {symbol, symbol.replace(".r", ""), symbol.replace(".", "")}
            for row in registry_rows:
                if not isinstance(row, dict):
                    continue
                text = " ".join(str(row.get(key, "")) for key in ("version", "artifact_path", "notes"))
                if timeframe and timeframe not in text:
                    continue
                if not any(variant and variant in text for variant in symbol_variants):
                    continue
                if family and family not in text and family not in str(row.get("artifact_path", "")):
                    continue
                artifact = Path(str(row.get("artifact_path", "")))
                matches.append(
                    {
                        "model_name": row.get("model_name", ""),
                        "version": row.get("version", ""),
                        "status": row.get("status", ""),
                        "artifact_path": str(artifact),
                        "artifact_exists": artifact.exists(),
                        "features_version": row.get("features_version", ""),
                        "created_at": row.get("created_at", ""),
                        "metrics": row.get("metrics", {}),
                    }
                )

        for symbol in symbols:
            symbol_variants = {symbol, symbol.replace(".r", ""), symbol.replace(".", "")}
            for variant in sorted(item for item in symbol_variants if item):
                if not family or not timeframe:
                    continue
                status_path = self.project_root / "models" / "catalog" / family / f"{variant}_{timeframe}_stack_status.json"
                status = _read_json(status_path, {})
                if not isinstance(status, dict) or not status:
                    continue
                resolved_status_path = str(status_path.resolve())
                if resolved_status_path in seen_catalog_paths:
                    continue
                seen_catalog_paths.add(resolved_status_path)
                artifacts: list[dict[str, Any]] = []
                for name, raw_artifact in (status.get("artifacts") or {}).items():
                    if isinstance(raw_artifact, dict):
                        artifact_path = str(raw_artifact.get("path") or raw_artifact.get("artifact_path") or "")
                        declared_exists = bool(raw_artifact.get("exists", raw_artifact.get("artifact_exists", False)))
                    else:
                        artifact_path = str(raw_artifact or "")
                        declared_exists = False
                    path_exists = Path(artifact_path).exists() if artifact_path else False
                    artifacts.append(
                        {
                            "name": str(name),
                            "path": artifact_path,
                            "exists": bool(declared_exists or path_exists),
                        }
                    )

                component_rows = status.get("components") or []
                if isinstance(component_rows, dict):
                    component_rows = [
                        {"component": key, **(value if isinstance(value, dict) else {})}
                        for key, value in component_rows.items()
                    ]
                component_feature_counts: dict[str, Any] = {}
                feature_set_version_id = ""
                feature_store_path = ""
                for component in component_rows if isinstance(component_rows, list) else []:
                    if not isinstance(component, dict):
                        continue
                    component_name = str(component.get("component") or component.get("name") or "")
                    if component_name:
                        component_feature_counts[component_name] = {
                            "status": component.get("status", ""),
                            "feature_count": int(_safe_float(component.get("feature_count"), 0.0)),
                            "sample_count": int(_safe_float(component.get("sample_count"), 0.0)),
                        }
                    metrics = component.get("metrics") if isinstance(component.get("metrics"), dict) else {}
                    if not feature_set_version_id:
                        feature_set_version_id = str(metrics.get("feature_set_version_id") or component.get("feature_set_version_id") or "")
                    if not feature_store_path:
                        report_path = str(component.get("report_path") or "")
                        if report_path and Path(report_path).name.startswith("fs_"):
                            feature_store_path = report_path

                if feature_set_version_id and not feature_store_path:
                    feature_store_path = str(self.project_root / "features" / "store" / "versions" / f"{feature_set_version_id}.json")
                feature_store = _read_json(Path(feature_store_path), {}) if feature_store_path else {}
                trained_features = list(feature_store.get("feature_columns", []) or []) if isinstance(feature_store, dict) else []

                catalog_matches.append(
                    {
                        "status_file": resolved_status_path,
                        "summary_status": status.get("summary_status", ""),
                        "scenario": status.get("selected_stack_scenario", ""),
                        "layer_preset": status.get("selected_layer_preset", ""),
                        "trained_at": status.get("trained_at", ""),
                        "activated_at": status.get("activated_at", ""),
                        "runtime": status.get("external_foundation_runtime", ""),
                        "runtime_ready": bool((status.get("external_foundation_runtime_status") or {}).get("ready", False)),
                        "has_core_stack": bool(status.get("has_core_stack", False)),
                        "has_any_model": bool(status.get("has_any_model", False)),
                        "artifacts": artifacts,
                        "component_feature_counts": component_feature_counts,
                        "feature_set_version_id": feature_set_version_id,
                        "feature_store_path": feature_store_path,
                        "trained_feature_count": int(len(trained_features) or _safe_float(feature_store.get("feature_count") if isinstance(feature_store, dict) else 0, 0.0)),
                        "trained_feature_preview": trained_features[:30],
                    }
                )

        if not matches and not catalog_matches:
            issues.append(
                {
                    "severity": "high",
                    "issue": "No matching model registry/catalog entry for active symbol/timeframe/family.",
                    "action": "Train or import a model for the currently selected setup before trusting backtest/live.",
                }
            )
        elif catalog_matches and not matches:
            issues.append(
                {
                    "severity": "low",
                    "issue": "Model exists in the modern catalog, but not in the legacy training registry.",
                    "action": "Use catalog status as source of truth; registry-only checks should not block this model.",
                }
            )
        for match in matches:
            if not match.get("artifact_exists"):
                issues.append(
                    {
                        "severity": "high",
                        "issue": f"Registered model artifact is missing: {match.get('artifact_path')}",
                        "action": "Re-import the model package or retrain; do not use this registry entry.",
                    }
                )

        active_feature_count = 0
        active_features: list[str] = []
        active_feature_preview: list[str] = []
        try:
            from features.feature_pipeline import FeaturePipeline

            pipeline = FeaturePipeline(
                layer_toggles=self.config.layer_toggles,
                feature_selection=self.config.feature_selection,
                gann_config=self.config.gann,
            )
            active_features = pipeline.active_feature_columns
            active_feature_count = len(active_features)
            active_feature_preview = active_features[:30]
        except Exception as exc:
            issues.append({"severity": "medium", "issue": f"Cannot compute active feature profile: {exc}", "action": "Inspect feature pipeline import/runtime."})

        relevant_reports = []
        for report in snapshot.get("latest_training_reports", []):
            text = str(report.get("name", "")) + " " + str(report.get("model_path", ""))
            if timeframe and timeframe not in text:
                continue
            if any(symbol.replace(".r", "") in text or symbol in text for symbol in symbols):
                relevant_reports.append(report)
        for report in relevant_reports[:5]:
            report_feature_count = int(_safe_float(report.get("feature_count"), 0.0))
            if active_feature_count and report_feature_count and abs(report_feature_count - active_feature_count) >= 5:
                issues.append(
                    {
                        "severity": "medium",
                        "issue": f"Feature count mismatch: latest report has {report_feature_count}, active pipeline expects {active_feature_count}.",
                        "action": "Retrain after changing layers/features, or switch back to the same preset used during training.",
                    }
                )
        if active_features and catalog_matches:
            active_set = set(active_features)
            for catalog_match in catalog_matches[:5]:
                feature_store = _read_json(Path(str(catalog_match.get("feature_store_path") or "")), {})
                trained_features = list(feature_store.get("feature_columns", []) or []) if isinstance(feature_store, dict) else []
                if not trained_features:
                    continue
                trained_set = set(trained_features)
                missing_from_active = [column for column in trained_features if column not in active_set]
                extra_in_active = [column for column in active_features if column not in trained_set]
                catalog_match["feature_alignment"] = {
                    "active_feature_count": active_feature_count,
                    "trained_feature_count": len(trained_features),
                    "missing_from_active_count": len(missing_from_active),
                    "extra_in_active_count": len(extra_in_active),
                    "missing_from_active_preview": missing_from_active[:30],
                    "extra_in_active_preview": extra_in_active[:30],
                }
                if missing_from_active:
                    issues.append(
                        {
                            "severity": "medium",
                            "issue": f"Catalog model was trained with {len(trained_features)} features, but active pipeline provides {active_feature_count}; {len(missing_from_active)} trained features are currently absent.",
                            "action": "Retrain a new model version on the current feature profile, or re-enable the layers used by the old training profile before comparing results.",
                        }
                    )

        wsl_audit_rows = _read_jsonl(self.project_root / "outputs" / "mamba2_wsl" / "audit" / "mamba2_sidecar_usage.jsonl", limit=80)
        recent_wsl_errors = [
            {
                "timestamp": row.get("timestamp", ""),
                "status": row.get("status", ""),
                "message": str(row.get("message", ""))[-500:],
                "artifact_path": row.get("artifact_path", ""),
                "blend_weight": row.get("blend_weight", ""),
            }
            for row in wsl_audit_rows
            if str(row.get("status", "")).lower() in {"error", "missing_artifact", "bridge_start_failed"}
        ][-10:]
        if any("Prediction CSV is missing Mamba-2 features" in str(item.get("message", "")) for item in recent_wsl_errors):
            issues.append(
                {
                    "severity": "high",
                    "issue": "Recent Mamba-2 WSL inference failed because the prediction feature set did not match the trained artifact.",
                    "action": "Restart the bridge after compatibility patch; then retrain a clean Mamba-2 SSD model on the current feature profile for honest live/backtest comparison.",
                }
            )
        if any("sidecar artifact not found" in str(item.get("message", "")).lower() for item in recent_wsl_errors):
            issues.append(
                {
                    "severity": "medium",
                    "issue": "Recent Mamba-2 WSL calls pointed to a family without a sidecar artifact.",
                    "action": "Use an mamba2_ssd_lab model/artifact for Mamba-2 SSD runtime, or keep blend at 0 for non-SSD families.",
                }
            )

        deduped_issues: list[dict[str, Any]] = []
        seen_issues: set[tuple[str, str]] = set()
        for issue in issues:
            key = (str(issue.get("severity", "")), str(issue.get("issue", "")))
            if key in seen_issues:
                continue
            seen_issues.add(key)
            deduped_issues.append(issue)

        return {
            "active_setup": {
                "symbols": symbols,
                "timeframe": timeframe,
                "family": family,
                "scenario": config.get("selected_stack_scenario"),
                "layer_preset": config.get("selected_layer_preset"),
                "foundation_mode": config.get("foundation_mode"),
                "active_feature_count": active_feature_count,
                "active_feature_preview": active_feature_preview,
            },
            "matching_models": matches[:10],
            "catalog_models": catalog_matches[:10],
            "relevant_training_reports": relevant_reports[:8],
            "recent_wsl_sidecar_errors": recent_wsl_errors,
            "issues": deduped_issues,
            "status": "ok" if not deduped_issues else "needs_attention",
        }

    def _plan_experiments(
        self,
        *,
        snapshot: dict[str, Any],
        hypotheses: list[ResearchHypothesis],
        judgements: list[BacktestVerdict],
        no_trade_audit: dict[str, Any],
        model_lineage_audit: dict[str, Any],
    ) -> list[ExperimentPlan]:
        config = snapshot.get("config", {})
        best = (snapshot.get("leaderboard", {}).get("best_by_score") or [{}])[0]
        symbol = str(best.get("symbol") or (config.get("symbols") or ["XAUUSD"])[0])
        timeframe = str(best.get("timeframe") or config.get("timeframe") or "M15")
        family = str(best.get("family") or config.get("stack_family") or "mamba_style")
        scenario = str(best.get("scenario") or config.get("selected_stack_scenario") or "research")
        plans: list[ExperimentPlan] = []

        def add_plan(title: str, hypothesis: str, priority: int, setup: dict[str, Any], changes: list[dict[str, Any]], success: str, failure: str, safety: str) -> None:
            experiment_id = f"exp_{len(plans)+1:02d}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
            plans.append(
                ExperimentPlan(
                    experiment_id=experiment_id,
                    title=title,
                    hypothesis=hypothesis,
                    priority=priority,
                    symbol=str(setup.get("symbol", symbol)),
                    timeframe=str(setup.get("timeframe", timeframe)),
                    engine=str(setup.get("engine", "python_backtest_then_mt5")),
                    setup=setup,
                    control_changes=changes,
                    success_metric=success,
                    failure_metric=failure,
                    safety=safety,
                    command_hint="Run from GUI Backtest/Controls using the listed setup; keep live trading unchanged.",
                )
            )

        if no_trade_audit.get("zero_trade_runs", 0):
            add_plan(
                title="No-trade blocker isolation",
                hypothesis="One active filter blocks all entries; isolate it with single-variable A/B tests.",
                priority=1,
                setup={"symbol": symbol, "timeframe": timeframe, "family": family, "scenario": scenario, "period": "same as failed zero-trade run"},
                changes=[
                    {"variant": "baseline", "change": "current settings"},
                    {"variant": "ai_exit_off", "change": "disable AI Exit only"},
                    {"variant": "strict_risk_off", "change": "disable strict risk gate only"},
                    {"variant": "confidence_minus_005", "change": "lower entry confidence by 0.05 only"},
                ],
                success="Trades become > 0 while PF stays >= 1.10 and DD does not explode.",
                failure="Trades remain zero or appear only after destroying PF/DD.",
                safety="Do not promote any relaxed-filter result to live until MT5 parity confirms it.",
            )

        if model_lineage_audit.get("issues"):
            add_plan(
                title="Model lineage compatibility check",
                hypothesis="Backtest/live instability may come from model-feature/preset mismatch, not market edge.",
                priority=1,
                setup={"symbol": symbol, "timeframe": timeframe, "family": family, "scenario": scenario, "engine": "audit_then_retrain_if_needed"},
                changes=[
                    {"variant": "current_active_profile", "change": "record active layers, feature_count, foundation mode"},
                    {"variant": "trained_model_profile", "change": "record training report feature_count and model artifact"},
                    {"variant": "frozen_retest", "change": "backtest without changing layers/features"},
                ],
                success="Active feature profile matches training report, model artifact exists, frozen retest opens trades.",
                failure="Feature count mismatch, missing artifact, or frozen retest still has zero trades.",
                safety="If mismatch exists, retrain as a new model version; never overwrite the old model blindly.",
            )

        promising = [item for item in judgements if item.verdict == "promising"]
        if promising:
            row = promising[0].row
            add_plan(
                title="Forward replay validation of best candidate",
                hypothesis="A promising leaderboard result is useful only if it survives the next unseen period.",
                priority=2,
                setup={
                    "symbol": row.get("symbol") or symbol,
                    "timeframe": row.get("timeframe") or timeframe,
                    "family": row.get("family") or family,
                    "scenario": row.get("scenario") or scenario,
                    "engine": "python_backtest_then_mt5",
                },
                changes=[
                    {"variant": "same_settings_next_period", "change": "move test window forward, no parameter changes"},
                    {"variant": "mt5_parity", "change": "run MT5 tester replay after Python result"},
                ],
                success="PF >= 1.25, DD <= 20%, trades >= minimum, Python/MT5 parity delta remains small.",
                failure="PF collapses, DD expands, or MT5 does not match Python.",
                safety="No live promotion from one month only; require at least two adjacent periods.",
            )

        add_plan(
            title="LOV/Gann cycle feature A/B",
            hypothesis="New LOV-inspired cycle features may improve regime context, but can overfit if trusted blindly.",
            priority=3,
            setup={"symbol": symbol, "timeframe": timeframe, "family": family, "scenario": scenario, "engine": "train_new_model_then_backtest"},
            changes=[
                {"variant": "control_without_gann_cycles", "change": "Gann + Cycles Advanced OFF"},
                {"variant": "test_with_gann_cycles", "change": "Gann + Cycles Advanced ON and retrain as a new model version"},
            ],
            success="PF/win/PnL improve without reducing trades below threshold or increasing DD.",
            failure="Trades collapse, only one period improves, or DD grows faster than PnL.",
            safety="Retrain as a separate model; do not overwrite current stable model.",
        )

        top_hypothesis = hypotheses[0] if hypotheses else None
        if top_hypothesis:
            add_plan(
                title=f"Supervisor top hypothesis: {top_hypothesis.title}",
                hypothesis=top_hypothesis.rationale,
                priority=top_hypothesis.priority,
                setup={"symbol": symbol, "timeframe": timeframe, "family": family, "scenario": scenario, "engine": "controlled_ab_backtest"},
                changes=[{"variant": "planned_test", "change": top_hypothesis.experiment}],
                success=top_hypothesis.expected_metric,
                failure="Metric does not improve or safety warning triggers.",
                safety=f"Risk level from hypothesis: {top_hypothesis.risk}. Keep live unchanged.",
            )

        return sorted(plans, key=lambda item: item.priority)[:8]

    def _run_autoscientist_forum(
        self,
        *,
        snapshot: dict[str, Any],
        observations: list[str],
        hypotheses: list[ResearchHypothesis],
        judgements: list[BacktestVerdict],
        no_trade_audit: dict[str, Any],
        model_lineage_audit: dict[str, Any],
    ) -> list[ResearchAgentNote]:
        """AutoScientists-style role forum over one shared trading-research state.

        This is deliberately read-only: agents critique and propose work, but they do
        not edit code, train models, launch live trading, or spend compute themselves.
        """
        leaderboard = snapshot.get("leaderboard", {})
        best = (leaderboard.get("best_by_score") or [{}])[0]
        memory = _read_json(self.memory_path, {"cycles": [], "idea_scores": {}})
        prior_cycles = memory.get("cycles", []) if isinstance(memory, dict) else []
        repeated_ideas = []
        idea_scores = memory.get("idea_scores", {}) if isinstance(memory, dict) else {}
        if isinstance(idea_scores, dict):
            repeated_ideas = sorted(
                ((str(key), int(value.get("seen", 0))) for key, value in idea_scores.items() if isinstance(value, dict)),
                key=lambda item: item[1],
                reverse=True,
            )[:5]
        blocked = [item for item in judgements if item.verdict in {"blocked", "weak_evidence"}]
        promising = [item for item in judgements if item.verdict == "promising"]

        notes = [
            ResearchAgentNote(
                role="Analyst",
                team="evidence",
                verdict="prioritize reproducible candidates over raw PnL",
                confidence=0.82 if best else 0.55,
                evidence=(
                    f"Best score row: {best.get('symbol', '-')} {best.get('timeframe', '-')} "
                    f"{best.get('family', '-')} {best.get('scenario', '-')} | "
                    f"PnL={best.get('net_pnl', '-')} PF={best.get('profit_factor', '-')} DD={best.get('drawdown', '-')}"
                    if best
                    else "Leaderboard has insufficient evidence."
                ),
                proposal="Promote only candidates that survive adjacent-period Python+MT5 replay with known trade count.",
                safety_gate="Reject any claim with unknown trades, zero trades, or one-period-only evidence.",
            ),
            ResearchAgentNote(
                role="Experimenter",
                team="queue",
                verdict="run controlled A/B batches instead of ad-hoc single tests",
                confidence=0.78,
                evidence=f"Current experiment queue has {len(hypotheses)} hypotheses; promising={len(promising)}; blocked_or_weak={len(blocked)}.",
                proposal="Convert top hypotheses into small queued A/B experiments with one changed variable per run.",
                safety_gate="Freeze live settings; write every run to leaderboard with model_id, risk, blend, engine, and trade count.",
            ),
            ResearchAgentNote(
                role="Skeptic",
                team="risk",
                verdict="block self-improvement unless validation is measurable",
                confidence=0.86,
                evidence=(
                    f"Lineage status={model_lineage_audit.get('status', '')}; "
                    f"zero_trade_runs={no_trade_audit.get('zero_trade_runs', 0)}; "
                    f"warnings={len(snapshot.get('latest_logs', []))} log tails inspected."
                ),
                proposal="Require before/after metrics and rollback path for every patch proposal.",
                safety_gate="No automatic code write, live promotion, or model overwrite from the researcher.",
            ),
            ResearchAgentNote(
                role="Code Steward",
                team="implementation",
                verdict="make the researcher produce patch-ready Codex requests",
                confidence=0.8,
                evidence="The current system already writes assistant_context.md and latest_codex_request.md.",
                proposal="Add self_improvement_plan.md and improvement_proposals.json so Codex receives concrete files, tests, and safety constraints.",
                safety_gate="Codex/user review remains the approval gate; Researcher is a planner, not a committer.",
            ),
            ResearchAgentNote(
                role="Memory Keeper",
                team="learning",
                verdict="track dead ends and repeated ideas to avoid wasting compute",
                confidence=0.74,
                evidence=f"Prior cycles={len(prior_cycles)}; repeated ideas={', '.join(f'{name}({seen})' for name, seen in repeated_ideas[:3]) or 'none yet'}.",
                proposal="Persist a learning journal with accepted, rejected, repeated, and dead-end ideas after every cycle.",
                safety_gate="Dead-end registry should downgrade repeated failed ideas instead of deleting them.",
            ),
        ]
        return notes

    def _build_improvement_proposals(
        self,
        *,
        snapshot: dict[str, Any],
        hypotheses: list[ResearchHypothesis],
        judgements: list[BacktestVerdict],
        no_trade_audit: dict[str, Any],
        model_lineage_audit: dict[str, Any],
        agent_forum: list[ResearchAgentNote],
    ) -> list[ImprovementProposal]:
        proposals: list[ImprovementProposal] = []

        def add(
            title: str,
            category: str,
            priority: int,
            expected_gain: str,
            risk: str,
            rationale: str,
            affected_files: list[str],
            validation: list[str],
            safety_gate: str,
        ) -> None:
            proposal_id = f"patch_{len(proposals)+1:02d}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
            proposals.append(
                ImprovementProposal(
                    proposal_id=proposal_id,
                    title=title,
                    category=category,
                    priority=priority,
                    expected_gain=expected_gain,
                    risk=risk,
                    rationale=rationale,
                    affected_files=affected_files,
                    validation=validation,
                    safety_gate=safety_gate,
                )
            )

        zero_trade_runs = int(_safe_float(no_trade_audit.get("zero_trade_runs", 0), 0.0)) if isinstance(no_trade_audit, dict) else 0
        lineage_issues = model_lineage_audit.get("issues", []) if isinstance(model_lineage_audit, dict) else []
        blocked_count = sum(1 for item in judgements if item.verdict in {"blocked", "weak_evidence"})
        active_layers = set(snapshot.get("config", {}).get("active_layers", []) or [])

        add(
            title="AutoScientists shared-state researcher",
            category="researcher_core",
            priority=1,
            expected_gain="Better long-running learning: fewer repeated bad experiments, clearer Codex requests, faster iteration.",
            risk="low",
            rationale="AutoScientists emphasizes shared state, agent discussion, cross-agent feedback, and dead-end registries. The bot needs the same loop for trading experiments.",
            affected_files=["research/supervisor.py", "ui.py", "BOT_GUIDE.md"],
            validation=[
                "Run `python research\\supervisor.py` and verify autoscientist_cycle.json is created.",
                "Open Researcher tab and confirm new artifacts can be opened.",
                "Confirm no live trading settings changed.",
            ],
            safety_gate="Researcher may write proposals and queues only; it cannot apply patches, start live, or overwrite models.",
        )
        if zero_trade_runs or blocked_count:
            add(
                title="No-trade and weak-evidence auto-auditor",
                category="backtest_quality",
                priority=1,
                expected_gain="Stop wasting nights on scenarios that silently produce zero or too few trades.",
                risk="low",
                rationale=f"Found zero_trade_runs={zero_trade_runs} and blocked/weak verdicts={blocked_count}; this should become a first-class quality gate.",
                affected_files=["research/supervisor.py", "main.py", "ui.py"],
                validation=[
                    "Run a known zero-trade backtest and verify the audit recommends exactly one blocker to test.",
                    "Run a healthy backtest and verify it is not marked blocked.",
                ],
                safety_gate="Never relax filters automatically; only propose A/B runs.",
            )
        if lineage_issues:
            add(
                title="Model lineage compatibility gate",
                category="model_safety",
                priority=1,
                expected_gain="Reduce false backtests caused by model-feature or scenario mismatch.",
                risk="low-medium",
                rationale=f"Model lineage audit reports {len(lineage_issues)} issue(s). Backtest/live should know when selected model and active layers diverge.",
                affected_files=["research/supervisor.py", "ui.py", "main.py", "training/"],
                validation=[
                    "Select an old model and verify warning appears if feature/profile mismatch exists.",
                    "Select a compatible model and verify warning clears.",
                ],
                safety_gate="Warn and block promotion, but do not delete or modify old models.",
            )
        if "mamba2_ssd_bridge" in active_layers or str(snapshot.get("config", {}).get("experimental_runtime", "")).lower() == "mamba2_ssd_wsl":
            add(
                title="Mamba-2 SSD bridge evidence gate",
                category="external_runtime",
                priority=2,
                expected_gain="Confidence that Mamba-2 SSD was actually used in train/backtest/live, not only selected in GUI.",
                risk="medium",
                rationale="External WSL runtime requires proof: bridge READY, CUDA/device recorded, sidecar prediction blended, and report contains `trained@cuda` or sidecar metrics.",
                affected_files=["research/supervisor.py", "mamba2_wsl_bridge.py", "main.py", "ui.py"],
                validation=[
                    "Smoke predict through WSL bridge.",
                    "Train 1-day/1-epoch test and verify report records WSL sidecar + device.",
                    "Backtest with blend > 0 and verify blend/model_id are written to leaderboard.",
                ],
                safety_gate="Fallback to blend=0 or disabled runtime if bridge health is not READY.",
            )
        add(
            title="Researcher-driven experiment queue scoring",
            category="experiment_design",
            priority=2,
            expected_gain="Better prioritization by expected edge, novelty, cost, risk, and reproducibility.",
            risk="low",
            rationale="Top hypotheses should not be chosen only by priority; they need novelty and validation-cost scoring.",
            affected_files=["research/supervisor.py", "ui.py"],
            validation=[
                "Run supervisor twice and verify repeated stale ideas are downgraded.",
                "Verify new high-evidence hypotheses remain ranked above speculative ones.",
            ],
            safety_gate="Scoring changes queue order only; it cannot start compute automatically.",
        )
        add(
            title="Python-vs-MT5 parity referee",
            category="backtest_quality",
            priority=2,
            expected_gain="Higher trust in leaderboard by separating fast research backtests from realistic MT5 evidence.",
            risk="low",
            rationale="User repeatedly observed Python/MT5 differences; the researcher should flag candidates without MT5 confirmation.",
            affected_files=["research/supervisor.py", "training/experiment_leaderboard.py", "ui.py"],
            validation=[
                "Find same model/period in Python and MT5 rows.",
                "Compute parity delta for PnL, trades, win rate, drawdown.",
                "Mark large mismatch as `needs_mt5_validation`.",
            ],
            safety_gate="Do not promote Python-only results above MT5-confirmed results for live.",
        )
        return sorted(proposals, key=lambda item: item.priority)[:8]

    def _build_autoscientist_payload(
        self,
        *,
        objective: str,
        snapshot: dict[str, Any],
        hypotheses: list[ResearchHypothesis],
        experiment_queue: list[ExperimentPlan],
        agent_forum: list[ResearchAgentNote],
        improvement_proposals: list[ImprovementProposal],
    ) -> dict[str, Any]:
        memory = _read_json(self.memory_path, {"cycles": [], "idea_scores": {}})
        dead_ends: list[dict[str, Any]] = []
        for item in snapshot.get("leaderboard_rows_recent", [])[:80]:
            trades = item.get("trades")
            pnl = _safe_float(item.get("net_pnl"), 0.0)
            if trades == 0 or (_safe_float(trades, 1.0) <= 2 and pnl <= 0.0):
                dead_ends.append(
                    {
                        "symbol": item.get("symbol"),
                        "timeframe": item.get("timeframe"),
                        "family": item.get("family"),
                        "scenario": item.get("scenario"),
                        "reason": "zero_or_tiny_trade_result",
                    }
                )
        novelty_scores: list[dict[str, Any]] = []
        idea_scores = memory.get("idea_scores", {}) if isinstance(memory, dict) else {}
        for hypothesis in hypotheses:
            seen = int((idea_scores.get(hypothesis.title, {}) if isinstance(idea_scores, dict) else {}).get("seen", 0) or 0)
            novelty = max(0.1, 1.0 - min(seen, 8) * 0.1)
            novelty_scores.append(
                {
                    "title": hypothesis.title,
                    "priority": hypothesis.priority,
                    "seen_before": seen,
                    "novelty": round(novelty, 3),
                    "combined_score": round((1.2 / max(hypothesis.priority, 1)) * novelty, 3),
                }
            )
        return {
            "created_at": _utc_now(),
            "objective": objective,
            "protocol": "AutoScientists-inspired decentralized forum: shared state -> discussion -> proposal queue -> safe Codex review -> experiment evidence -> memory update.",
            "shared_state": {
                "champion": (snapshot.get("leaderboard", {}).get("best_by_score") or [{}])[0],
                "hypotheses": [asdict(item) for item in hypotheses[:8]],
                "experiment_queue": [asdict(item) for item in experiment_queue[:8]],
                "dead_end_registry": dead_ends[:20],
                "latest_codex_response": snapshot.get("codex_dialogue", {}).get("latest_response_preview", ""),
            },
            "agent_forum": [asdict(item) for item in agent_forum],
            "novelty_scores": novelty_scores,
            "improvement_proposals": [asdict(item) for item in improvement_proposals],
            "rules": [
                "No live trading changes without user/Codex review.",
                "No model overwrite; every retrain must create a new model version.",
                "No promotion from Python-only backtest; require MT5 or explicit research label.",
                "Every accepted improvement needs before/after metrics and rollback notes.",
            ],
        }

    def _build_master_roadmap_stages(
        self,
        *,
        snapshot: dict[str, Any],
        backtest_quality_gate: dict[str, Any],
        model_lineage_audit: dict[str, Any],
    ) -> dict[str, Any]:
        leaderboard = snapshot.get("leaderboard", {}) if isinstance(snapshot, dict) else {}
        counts = backtest_quality_gate.get("counts", {}) if isinstance(backtest_quality_gate, dict) else {}
        quality_status = str(backtest_quality_gate.get("status", "unknown") if isinstance(backtest_quality_gate, dict) else "unknown")
        lineage_status = str(model_lineage_audit.get("status", "unknown") if isinstance(model_lineage_audit, dict) else "unknown")
        top_score = None
        try:
            top_score = (leaderboard.get("best_by_score") or [{}])[0].get("ai_score")
        except Exception:
            top_score = None

        phases: list[dict[str, Any]] = [
            {
                "id": "phase_0",
                "title": "Stabilize and explain",
                "status": "in_progress",
                "goal": "Make every model/backtest decision understandable before adding more complexity.",
                "evidence": [
                    "Feature Contract and Model Compatibility Gate are present.",
                    "Python-vs-MT5 parity deltas are written when matching runs exist.",
                    f"Backtest quality gate status: {quality_status}.",
                    f"Model lineage status: {lineage_status}.",
                ],
                "tasks": [
                    {
                        "id": "0.1",
                        "task": "Backtest/Live Decision Chain",
                        "status": "partial",
                        "priority": 1,
                        "why": "Show how raw signal, meta-label, AI Exit, risk gate and execution gate formed the final BUY/SELL/HOLD.",
                        "safe_next_action": "Decision chain is written for Python backtests; next add the same live-cycle decision log.",
                    },
                    {
                        "id": "0.2",
                        "task": "Skipped Signals Report",
                        "status": "partial",
                        "priority": 2,
                        "why": "Explain no-trade periods and blocked entries without guessing from logs.",
                        "safe_next_action": "Python backtests now write decision_reports; next aggregate skip reasons by model, scenario, symbol and timeframe.",
                    },
                    {
                        "id": "0.3",
                        "task": "Feature Contract in every model",
                        "status": "done",
                        "priority": 3,
                        "why": "Prevent old models from being used with a different feature profile by accident.",
                        "safe_next_action": "Keep compatibility warnings visible in Model Details.",
                    },
                    {
                        "id": "0.4",
                        "task": "Python/MT5 parity score",
                        "status": "partial",
                        "priority": 4,
                        "why": "Separate fast research evidence from broker-realistic evidence.",
                        "safe_next_action": "Promote parity delta into the Leaderboard/Backtest Details UI.",
                    },
                    {
                        "id": "0.5",
                        "task": "Training early-stop explanation",
                        "status": "todo",
                        "priority": 5,
                        "why": "When training stops before requested epochs, the user needs to know if it was early stopping, fallback or crash.",
                        "safe_next_action": "Persist epoch target, completed epoch count and stop reason in the model report.",
                    },
                ],
            },
            {
                "id": "phase_1",
                "title": "Stronger metrics",
                "status": "in_progress",
                "goal": "Rank models by risk-adjusted profitability instead of headline profit only.",
                "evidence": [
                    f"Leaderboard top score: {top_score if top_score is not None else '-'}",
                    f"Backtest counts: {counts}",
                ],
                "tasks": [
                    {
                        "id": "1.1",
                        "task": "Sortino, Calmar and expectancy",
                        "status": "done",
                        "priority": 1,
                        "why": "Sharpe alone is not enough for asymmetric trading systems.",
                        "safe_next_action": "Keep these metrics visible in Backtest Details and use them in model ranking.",
                    },
                    {
                        "id": "1.2",
                        "task": "Regime PnL report",
                        "status": "todo",
                        "priority": 2,
                        "why": "A model can be profitable only in trend, panic or mean-reversion regimes.",
                        "safe_next_action": "Group trades by GMM/HMM/Hurst regime after each backtest.",
                    },
                    {
                        "id": "1.3",
                        "task": "Risk-adjusted monthly score",
                        "status": "partial",
                        "priority": 3,
                        "why": "The ranking should prefer stable monthly profit, low drawdown and enough trades.",
                        "safe_next_action": "Keep using monthly profit, win rate, drawdown and profit factor in AI Top models.",
                    },
                    {
                        "id": "1.4",
                        "task": "VaR/CVaR pressure meter",
                        "status": "todo",
                        "priority": 4,
                        "why": "Live risk should react before drawdown becomes visible.",
                        "safe_next_action": "Add read-only VaR estimate in backtest details before using it as a gate.",
                    },
                ],
            },
            {
                "id": "phase_2",
                "title": "Research discipline",
                "status": "planned",
                "goal": "Stop promoting complex models unless they beat simple baselines and survive feature audits.",
                "tasks": [
                    {
                        "id": "2.1",
                        "task": "Baseline comparison pack",
                        "status": "todo",
                        "priority": 1,
                        "why": "Every new model must beat simple momentum, ATR/MA and current active model.",
                        "safe_next_action": "Generate baseline rows automatically after a model backtest.",
                    },
                    {
                        "id": "2.2",
                        "task": "Feature-noise audit",
                        "status": "todo",
                        "priority": 2,
                        "why": "Too many indicators can reduce edge through noise and multicollinearity.",
                        "safe_next_action": "Researcher runs ablations: full profile, scenario profile, minimal returns, remove-one-group.",
                    },
                    {
                        "id": "2.3",
                        "task": "Active learning experiment queue",
                        "status": "partial",
                        "priority": 3,
                        "why": "The researcher should propose experiments from evidence, not random ideas.",
                        "safe_next_action": "Use existing experiment_queue.json and add stale-idea penalties.",
                    },
                    {
                        "id": "2.4",
                        "task": "Bayesian AutoBacktest optimizer",
                        "status": "todo",
                        "priority": 4,
                        "why": "Confidence/risk/blend search should be systematic and reproducible.",
                        "safe_next_action": "Start with safe parameter suggestions; do not change live settings automatically.",
                    },
                ],
            },
            {
                "id": "phase_3",
                "title": "Scenario intelligence",
                "status": "planned",
                "goal": "Make scenario selection the main mechanism that controls stack, layers, runtime and risk profile.",
                "tasks": [
                    {
                        "id": "3.1",
                        "task": "Scenario-first control contract",
                        "status": "partial",
                        "priority": 1,
                        "why": "The user should choose the strategy idea first; technical controls should follow it.",
                        "safe_next_action": "Store full scenario presets for family, layers, runtime, router, foundation and risk gate.",
                    },
                    {
                        "id": "3.2",
                        "task": "Scenario-specific feature profiles",
                        "status": "partial",
                        "priority": 2,
                        "why": "Scalping, SMC, meta-label and Mamba-2 scenarios should not all use the same features.",
                        "safe_next_action": "Bind feature profiles to scenario IDs and include them in Feature Contract.",
                    },
                    {
                        "id": "3.3",
                        "task": "Mamba-2 SSD contribution proof",
                        "status": "todo",
                        "priority": 3,
                        "why": "Every Mamba-2 backtest/live decision should prove whether the WSL sidecar actually contributed.",
                        "safe_next_action": "Log bridge status, device, latency, blend and sidecar score per decision.",
                    },
                    {
                        "id": "3.4",
                        "task": "Precision 80-92 presets validation",
                        "status": "partial",
                        "priority": 4,
                        "why": "High win-rate presets must keep PF > 1.8, low drawdown and enough monthly trades.",
                        "safe_next_action": "Run AutoBacktest grids and mark over-filtered presets.",
                    },
                ],
            },
            {
                "id": "phase_4",
                "title": "Advanced research",
                "status": "planned",
                "goal": "Add hedge-fund-grade validation and research-only models without destabilizing live trading.",
                "tasks": [
                    {
                        "id": "4.1",
                        "task": "CPCV and Deflated Sharpe",
                        "status": "todo",
                        "priority": 1,
                        "why": "Punish multiple testing and optimistic backtests.",
                        "safe_next_action": "Implement as Researcher-only report first.",
                    },
                    {
                        "id": "4.2",
                        "task": "Cross-asset graph features",
                        "status": "todo",
                        "priority": 2,
                        "why": "Gold, DXY, yields, BTC and indices often move through cross-market pressure.",
                        "safe_next_action": "Add optional read-only features and compare with/without them.",
                    },
                    {
                        "id": "4.3",
                        "task": "Constrained RL execution lab",
                        "status": "partial",
                        "priority": 3,
                        "why": "RL should manage sizing/execution only under hard risk rules, not invent trades freely.",
                        "safe_next_action": "Keep PPO/SAC/Dreamer experiments research-only until MT5 replay proof exists.",
                    },
                    {
                        "id": "4.4",
                        "task": "World model and multi-agent labs",
                        "status": "research_only",
                        "priority": 4,
                        "why": "Useful for scenario generation, but too speculative for live promotion today.",
                        "safe_next_action": "Require baseline and MT5 parity before any live candidate label.",
                    },
                ],
            },
            {
                "id": "phase_5",
                "title": "Production hardening",
                "status": "planned",
                "goal": "Make live operation safe, recoverable, observable and portable.",
                "tasks": [
                    {
                        "id": "5.1",
                        "task": "Frozen-model live checklist",
                        "status": "partial",
                        "priority": 1,
                        "why": "Live trading should use validated model artifacts, not accidental retraining or changed features.",
                        "safe_next_action": "Block live if compatibility gate is critical unless user explicitly overrides.",
                    },
                    {
                        "id": "5.2",
                        "task": "Live decision logging",
                        "status": "partial",
                        "priority": 2,
                        "why": "Every skipped/opened/managed trade should be auditable after the fact.",
                        "safe_next_action": "Write compact JSONL per cycle with signal, gates, spread and chosen action.",
                    },
                    {
                        "id": "5.3",
                        "task": "Crash/reconnect/resource guard",
                        "status": "partial",
                        "priority": 3,
                        "why": "MT5, WSL bridge and GPU processes can hang or duplicate; the app needs safe recovery.",
                        "safe_next_action": "Show process status and enforce one WSL bridge per port.",
                    },
                    {
                        "id": "5.4",
                        "task": "Server/VPS deployment checklist",
                        "status": "partial",
                        "priority": 4,
                        "why": "The bot must be portable without leaking credentials or relying on hidden local paths.",
                        "safe_next_action": "Keep export/import manifests complete and document CPU-only live limitations.",
                    },
                ],
            },
        ]

        next_order: list[dict[str, Any]] = []
        for phase in phases:
            for task in phase.get("tasks", []):
                if task.get("status") in {"done", "research_only"}:
                    continue
                next_order.append(
                    {
                        "priority": task.get("priority", 99),
                        "phase": phase.get("id"),
                        "task_id": task.get("id"),
                        "task": task.get("task"),
                        "status": task.get("status"),
                        "safe_next_action": task.get("safe_next_action"),
                    }
                )
        next_order.sort(key=lambda item: (int(item.get("priority", 99) or 99), str(item.get("phase", "")), str(item.get("task_id", ""))))

        return {
            "created_at": _utc_now(),
            "source": "research/AI_QUANT_PLATFORM_MASTER_ROADMAP.md",
            "principle": "Controlled quant platform: clean data, meaningful labels, leakage-safe validation, baseline comparisons, explainable decisions, visible risk and frozen-model live trading.",
            "active_phase": {
                "id": "phase_0",
                "title": "Stabilize and explain",
                "reason": "The safest next work is explainability and auditability before adding more model complexity.",
            },
            "status_legend": {
                "done": "implemented enough to rely on",
                "partial": "exists but needs UI/reporting or stronger validation",
                "in_progress": "currently being built",
                "planned": "not started as a full feature",
                "todo": "next implementation candidate",
                "research_only": "allowed for experiments, not live promotion",
            },
            "phases": phases,
            "next_implementation_order": next_order[:12],
            "highest_impact_next_10": [
                "Live Decision Chain",
                "Skipped Signals Aggregator by model/scenario/symbol",
                "Regime PnL by HMM/GMM/Hurst state",
                "Feature-noise audit in Researcher",
                "Baseline comparison pack for every new model",
                "Early-stopping explanation in Training Monitor",
                "Python/MT5 parity score in Leaderboard",
                "Bayesian AutoBacktest optimizer",
                "Mamba-2 SSD contribution proof in every Mamba-2 decision",
            ],
        }

    def _build_next_best_actions(self, *, snapshot: dict[str, Any], analysis: dict[str, Any]) -> list[dict[str, Any]]:
        """Build a compact Codex-ready action list from the research state.

        This is a planning layer only. It must not edit code, launch live trading,
        overwrite models, or spend compute without a reviewed Codex/user step.
        """
        actions: list[dict[str, Any]] = []
        config = snapshot.get("config", {}) if isinstance(snapshot, dict) else {}
        quality_gate = analysis.get("backtest_quality_gate", {}) if isinstance(analysis, dict) else {}
        lineage = analysis.get("model_lineage_audit", {}) if isinstance(analysis, dict) else {}
        proposals = analysis.get("improvement_proposals", []) if isinstance(analysis, dict) else []
        experiments = analysis.get("experiment_queue", []) if isinstance(analysis, dict) else []
        autoscientist = analysis.get("autoscientist", {}) if isinstance(analysis, dict) else {}

        def proposal_by_category(category: str) -> dict[str, Any]:
            for proposal in proposals:
                if isinstance(proposal, dict) and proposal.get("category") == category:
                    return proposal
            return {}

        def add(
            *,
            title: str,
            priority: int,
            reason: str,
            action: str,
            files: list[str],
            validation: list[str],
            safety: str,
            source: str,
        ) -> None:
            actions.append(
                {
                    "action_id": f"next_{len(actions)+1:02d}",
                    "created_at": _utc_now(),
                    "priority": priority,
                    "title": title,
                    "reason": reason,
                    "recommended_action": action,
                    "files_to_check": files,
                    "validation": validation,
                    "safety_gate": safety,
                    "source": source,
                    "status": "queued_for_codex_review",
                }
            )

        lineage_status = str(lineage.get("status", "")).lower() if isinstance(lineage, dict) else ""
        if lineage_status and lineage_status not in {"ok", "clean", "healthy"}:
            proposal = proposal_by_category("model_safety")
            add(
                title="Перевірити сумісність активної моделі зі сценарієм і фічами",
                priority=1,
                reason=f"Model lineage auditor status: {lineage.get('status', 'unknown')}. Це може давати фальшиві backtest/live результати.",
                action="Знайти mismatch між active model, feature contract, layers і scenario; підсилити warning перед backtest/live.",
                files=["research/supervisor.py", "ui.py", "main.py", "training/"],
                validation=[
                    "Run `python research\\supervisor.py`.",
                    "Open `research/supervisor/model_lineage_audit.json` and confirm issue count is clear.",
                    "Select one compatible model and one old model; warning should differ.",
                ],
                safety="Не видаляти і не перетирати старі моделі; тільки попереджати або блокувати live promotion.",
                source=str(proposal.get("proposal_id") or "model_lineage_audit"),
            )

        quality_status = str(quality_gate.get("status", "")).lower() if isinstance(quality_gate, dict) else ""
        if quality_status and quality_status not in {"ok", "clean", "validated"}:
            proposal = proposal_by_category("backtest_quality")
            add(
                title="Зробити parity referee для Python vs MT5 кандидатів",
                priority=1,
                reason=f"Backtest quality gate: {quality_gate.get('status', 'unknown')}; next={quality_gate.get('next_action', '')}",
                action="Для топових моделей порівняти Python і MT5 на однакових датах/ризику/model_id/blend; позначити розбіжності як needs_mt5_validation.",
                files=["research/supervisor.py", "training/experiment_leaderboard.py", "ui.py"],
                validation=[
                    "Find paired Python/MT5 rows for same model_id, symbol, timeframe, period.",
                    "Compute PnL/trades/win/DD deltas.",
                    "Confirm leaderboard keeps MT5-confirmed candidates above Python-only claims for live decisions.",
                ],
                safety="Не змінювати торгову логіку; це тільки аудит довіри до результатів.",
                source=str(proposal.get("proposal_id") or "backtest_quality_gate"),
            )

        runtime = str(config.get("experimental_runtime") or config.get("experimental_foundation_runtime") or "").lower()
        active_layers = {str(item).lower() for item in (config.get("active_layers") or [])}
        if "mamba2_ssd" in runtime or "mamba2_ssd_bridge" in active_layers:
            proposal = proposal_by_category("external_runtime")
            add(
                title="Додати evidence gate для Mamba-2 SSD bridge",
                priority=2,
                reason="Mamba-2 SSD має бути доведена артефактами: bridge READY, CUDA/device, sidecar metrics, blend у leaderboard.",
                action="У train/backtest/live звіти додати короткий доказ: bridge_status, device, sidecar_artifact, blend, fallback_reason.",
                files=["mamba2_wsl_bridge.py", "main.py", "ui.py", "research/supervisor.py"],
                validation=[
                    "Run bridge smoke predict.",
                    "Run tiny backtest with blend > 0.",
                    "Confirm report and leaderboard show Mamba blend/device evidence.",
                ],
                safety="Якщо bridge не READY, fallback має бути явним і видимим, а не тихим.",
                source=str(proposal.get("proposal_id") or "mamba2_ssd_bridge"),
            )

        if experiments:
            top_experiment = experiments[0] if isinstance(experiments[0], dict) else {}
            add(
                title=f"A/B перевірка: {top_experiment.get('title', 'top supervisor experiment')}",
                priority=2,
                reason=str(top_experiment.get("hypothesis") or "Supervisor selected this as the highest-priority controlled experiment."),
                action=str(top_experiment.get("command_hint") or "Run controlled A/B backtest with one changed variable at a time."),
                files=["research/supervisor.py", "main.py", "ui.py", "research/leaderboards/experiment_leaderboard.csv"],
                validation=[
                    str(top_experiment.get("success_metric") or "Metric improves without trade collapse."),
                    str(top_experiment.get("failure_metric") or "Stop if DD expands or trades collapse."),
                ],
                safety=str(top_experiment.get("safety") or "Do not change live settings from one experiment."),
                source=str(top_experiment.get("experiment_id") or "experiment_queue"),
            )

        if isinstance(autoscientist, dict) and len(actions) < 7:
            add(
                title="Не повторювати dead-end ідеї без нової причини",
                priority=3,
                reason="Research memory tracks repeated ideas and zero/tiny-trade dead ends.",
                action="Перед новою нічною чергою порівняти planned scenarios із `dead_end_registry` і понизити повторні слабкі ідеї.",
                files=["research/supervisor/autoscientist_cycle.json", "research/supervisor/learning_journal.jsonl"],
                validation=[
                    "Run two supervisor cycles and confirm stale repeated hypotheses are not promoted above stronger evidence.",
                    "Confirm dead-end records stay visible instead of being silently deleted.",
                ],
                safety="Не видаляти історичні експерименти; тільки тегувати і ранжувати нижче.",
                source="autoscientist_memory",
            )

        return sorted(actions, key=lambda item: int(item.get("priority", 99)))[:7]

    def _render_codex_research_brief(self, *, cycle: ResearchCycle, snapshot: dict[str, Any], analysis: dict[str, Any]) -> str:
        config = snapshot.get("config", {}) if isinstance(snapshot, dict) else {}
        leaderboard = snapshot.get("leaderboard", {}) if isinstance(snapshot, dict) else {}
        top_rows = leaderboard.get("best_by_score", []) if isinstance(leaderboard, dict) else []
        proposals = analysis.get("improvement_proposals", []) if isinstance(analysis, dict) else []
        next_actions = analysis.get("next_best_actions", []) if isinstance(analysis, dict) else []
        quality_gate = analysis.get("backtest_quality_gate", {}) if isinstance(analysis, dict) else {}
        lineage = analysis.get("model_lineage_audit", {}) if isinstance(analysis, dict) else {}
        autoscientist = analysis.get("autoscientist", {}) if isinstance(analysis, dict) else {}

        lines = [
            "# Codex Research Brief",
            "",
            f"Created: {cycle.created_at}",
            f"Objective: {cycle.objective}",
            "",
            "## Короткий висновок агента",
            "",
            (
                "Research Agent працює як read-only дослідник: збирає факти з leaderboard, моделей, сценаріїв, "
                "логів і конфігурації, після чого формує гіпотези, пропозиції та безпечні наступні кроки для Codex."
            ),
            "",
            "## Поточний стан",
            "",
            f"- Active scenario: `{config.get('scenario', '-')}`",
            f"- Stack family: `{config.get('stack_family', '-')}`",
            f"- Runtime: `{config.get('experimental_runtime', config.get('experimental_foundation_runtime', '-'))}`",
            f"- Backtest quality gate: `{quality_gate.get('status', '-')}`",
            f"- Model lineage status: `{lineage.get('status', '-')}`",
            f"- Hypotheses generated: {len(cycle.hypotheses)}",
            f"- Improvement proposals: {len(proposals)}",
            "",
            "## Найсильніші кандидати з історії",
            "",
        ]
        if top_rows:
            for index, row in enumerate(top_rows[:5], start=1):
                if not isinstance(row, dict):
                    continue
                lines.append(
                    f"{index}. `{row.get('symbol', '-')}` `{row.get('timeframe', '-')}` "
                    f"`{row.get('family', '-')}/{row.get('scenario', '-')}` | "
                    f"PnL={row.get('net_pnl', '-')} | PF={row.get('profit_factor', '-')} | "
                    f"Win={row.get('win_rate', '-')} | DD={row.get('drawdown', '-')}"
                )
        else:
            lines.append("- Немає достатніх leaderboard-даних.")

        lines.extend(["", "## Що робити далі", ""])
        if next_actions:
            for action in next_actions:
                if not isinstance(action, dict):
                    continue
                lines.extend(
                    [
                        f"### {action.get('action_id', '-')}. {action.get('title', '-')}",
                        "",
                        f"- Priority: {action.get('priority', '-')}",
                        f"- Why: {action.get('reason', '-')}",
                        f"- Action: {action.get('recommended_action', '-')}",
                        f"- Files: {', '.join(str(item) for item in action.get('files_to_check', []))}",
                        f"- Validation: {'; '.join(str(item) for item in action.get('validation', []))}",
                        f"- Safety: {action.get('safety_gate', '-')}",
                        f"- Source: {action.get('source', '-')}",
                        "",
                    ]
                )
        else:
            lines.append("- Агент не знайшов достатньо доказів для безпечної дії. Спочатку запусти новий research cycle.")

        dead_ends = 0
        novelty = 0
        protocol = "-"
        if isinstance(autoscientist, dict):
            protocol = str(autoscientist.get("protocol", "-"))
            shared = autoscientist.get("shared_state", {})
            if isinstance(shared, dict):
                dead_ends = len(shared.get("dead_end_registry", []) or [])
            novelty = len(autoscientist.get("novelty_scores", []) or [])

        lines.extend(
            [
                "## Що не робити автоматично",
                "",
                "- Не змінювати live-трейдинг без окремого підтвердження.",
                "- Не перетирати старі моделі: кожне навчання має створювати нову версію.",
                "- Не вірити Python-only backtest без MT5 або явної позначки `research only`.",
                "- Не вважати Mamba-2 SSD використаною, якщо у звіті немає bridge/device/blend evidence.",
                "",
                "## AutoScientists memory",
                "",
                f"- Protocol: {protocol}",
                f"- Dead ends tracked: {dead_ends}",
                f"- Novelty scores: {novelty}",
                "",
                "## Files",
                "",
                f"- Full context: `{self.latest_context_path.resolve()}`",
                f"- Latest Codex request: `{self.latest_codex_request_path.resolve()}`",
                f"- Next actions JSON: `{self.next_actions_path.resolve()}`",
                f"- Latest report JSON: `{self.latest_report_path.resolve()}`",
                f"- Learning journal: `{self.learning_journal_path.resolve()}`",
            ]
        )
        return "\n".join(lines) + "\n"

    def _append_learning_journal(
        self,
        cycle: ResearchCycle,
        autoscientist_payload: dict[str, Any],
        improvement_proposals: list[ImprovementProposal],
    ) -> None:
        entry = {
            "created_at": _utc_now(),
            "cycle_at": cycle.created_at,
            "objective": cycle.objective,
            "hypotheses": [item.title for item in cycle.hypotheses[:8]],
            "top_proposals": [item.title for item in improvement_proposals[:5]],
            "dead_ends": autoscientist_payload.get("shared_state", {}).get("dead_end_registry", [])[:10],
            "lesson": "Prefer reproducible, MT5-confirmed improvements; downgrade repeated ideas without new evidence.",
        }
        _append_jsonl(self.learning_journal_path, entry)

    def _render_self_improvement_plan(
        self,
        proposals: list[ImprovementProposal],
        forum: list[ResearchAgentNote],
        autoscientist_payload: dict[str, Any],
    ) -> str:
        lines = [
            "# Research Supervisor Self-Improvement Plan",
            "",
            f"Generated: {_utc_now()}",
            "",
            "## Design Principle",
            "",
            "This module follows an AutoScientists-inspired loop: shared state, agent discussion, proposal filtering, safe Codex review, experiment evidence, and memory update. It is not allowed to edit live trading or overwrite models by itself.",
            "",
            "## Agent Forum",
            "",
        ]
        for note in forum:
            lines.extend(
                [
                    f"### {note.role} / {note.team}",
                    "",
                    f"- Verdict: {note.verdict}",
                    f"- Confidence: {note.confidence:.2f}",
                    f"- Evidence: {note.evidence}",
                    f"- Proposal: {note.proposal}",
                    f"- Safety gate: {note.safety_gate}",
                    "",
                ]
            )
        lines.extend(["## Patch Proposals", ""])
        for item in proposals:
            lines.extend(
                [
                    f"### {item.proposal_id}: {item.title}",
                    "",
                    f"- Category: {item.category}",
                    f"- Priority: {item.priority}",
                    f"- Expected gain: {item.expected_gain}",
                    f"- Risk: {item.risk}",
                    f"- Rationale: {item.rationale}",
                    f"- Affected files: {', '.join(item.affected_files)}",
                    f"- Validation: {'; '.join(item.validation)}",
                    f"- Safety gate: {item.safety_gate}",
                    "",
                ]
            )
        lines.extend(
            [
                "## Shared State Snapshot",
                "",
                "```json",
                json.dumps(
                    {
                        "champion": autoscientist_payload.get("shared_state", {}).get("champion", {}),
                        "dead_ends": autoscientist_payload.get("shared_state", {}).get("dead_end_registry", [])[:8],
                        "novelty_scores": autoscientist_payload.get("novelty_scores", [])[:8],
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                "```",
            ]
        )
        return "\n".join(lines) + "\n"

    def _update_dialogue_state(self, **updates: Any) -> None:
        state = _read_json(self.dialogue_state_path, {"created_at": _utc_now()})
        state.update(updates)
        state["updated_at"] = _utc_now()
        state["paths"] = {
            "latest_codex_request": str(self.latest_codex_request_path.resolve()),
            "latest_codex_response": str(self.latest_codex_response_path.resolve()),
            "codex_requests": str(self.codex_requests_path.resolve()),
            "codex_responses": str(self.codex_responses_path.resolve()),
        }
        _write_json(self.dialogue_state_path, state)

    def _render_codex_request_markdown(
        self,
        cycle: ResearchCycle,
        snapshot: dict[str, Any],
        question: str | None = None,
    ) -> str:
        top_hypotheses = cycle.hypotheses[:3]
        latest_report = _read_json(self.latest_report_path, {})
        analysis = latest_report.get("analysis", {}) if isinstance(latest_report, dict) else {}
        experiment_queue = analysis.get("experiment_queue", []) if isinstance(analysis, dict) else []
        result_judgements = analysis.get("result_judgements", []) if isinstance(analysis, dict) else []
        no_trade_audit = analysis.get("no_trade_audit", {}) if isinstance(analysis, dict) else {}
        backtest_quality_gate = analysis.get("backtest_quality_gate", {}) if isinstance(analysis, dict) else {}
        model_lineage_audit = analysis.get("model_lineage_audit", {}) if isinstance(analysis, dict) else {}
        improvement_proposals = analysis.get("improvement_proposals", []) if isinstance(analysis, dict) else []
        autoscientist = analysis.get("autoscientist", {}) if isinstance(analysis, dict) else {}
        implementation_stages = analysis.get("implementation_stages", {}) if isinstance(analysis, dict) else {}
        lines = [
            "# Message From AI Research Supervisor To Codex",
            "",
            f"Created: {_utc_now()}",
            f"Linked research cycle: {cycle.created_at}",
            f"Objective: {cycle.objective}",
            "",
            "## Request",
            "",
            question
            or (
                "Codex, read `research/supervisor/assistant_context.md`, choose the best 1-2 hypotheses, "
                "and propose the safest next implementation or A/B backtest step. Do not change live trading automatically."
            ),
            "",
            "## Current observations",
            "",
        ]
        lines.extend(f"- {item}" for item in cycle.observations)
        if cycle.warnings:
            lines.extend(["", "## Safety warnings", ""])
            lines.extend(f"- {item}" for item in cycle.warnings)
        lines.extend(["", "## Top hypotheses to evaluate", ""])
        for index, hypothesis in enumerate(top_hypotheses, start=1):
            lines.extend(
                [
                    f"### {index}. {hypothesis.title}",
                    "",
                    f"- Priority: {hypothesis.priority}",
                    f"- Risk: {hypothesis.risk}",
                    f"- Rationale: {hypothesis.rationale}",
                    f"- Experiment: {hypothesis.experiment}",
                    f"- Expected metric: {hypothesis.expected_metric}",
                    "",
                ]
            )
        if experiment_queue:
            lines.extend(["", "## Supervisor experiment queue", ""])
            for index, plan in enumerate(experiment_queue[:3], start=1):
                lines.extend(
                    [
                        f"### {index}. {plan.get('title', '')}",
                        "",
                        f"- Priority: {plan.get('priority', '')}",
                        f"- Hypothesis: {plan.get('hypothesis', '')}",
                        f"- Success: {plan.get('success_metric', '')}",
                        f"- Safety: {plan.get('safety', '')}",
                        "",
                    ]
                )
        if result_judgements or no_trade_audit or model_lineage_audit:
            lines.extend(
                [
                    "## Automated diagnostics",
                    "",
                    f"- Result judgements: {len(result_judgements)}",
                    f"- Zero-trade runs: {no_trade_audit.get('zero_trade_runs', 0) if isinstance(no_trade_audit, dict) else 0}",
                    f"- Backtest quality gate: {backtest_quality_gate.get('status', '') if isinstance(backtest_quality_gate, dict) else ''}",
                    f"- Next quality action: {backtest_quality_gate.get('next_action', '') if isinstance(backtest_quality_gate, dict) else ''}",
                    f"- Model lineage status: {model_lineage_audit.get('status', '') if isinstance(model_lineage_audit, dict) else ''}",
                    "",
                ]
            )
        if improvement_proposals:
            lines.extend(["## AutoScientists-style patch proposals", ""])
            for index, proposal in enumerate(improvement_proposals[:4], start=1):
                lines.extend(
                    [
                        f"### {index}. {proposal.get('title', '')}",
                        "",
                        f"- Category: {proposal.get('category', '')}",
                        f"- Priority: {proposal.get('priority', '')}",
                        f"- Expected gain: {proposal.get('expected_gain', '')}",
                        f"- Risk: {proposal.get('risk', '')}",
                        f"- Validation: {'; '.join(str(item) for item in proposal.get('validation', [])[:3])}",
                        f"- Safety: {proposal.get('safety_gate', '')}",
                        "",
                    ]
                )
        if isinstance(autoscientist, dict) and autoscientist.get("protocol"):
            lines.extend(
                [
                    "## AutoScientists protocol",
                    "",
                    f"- Protocol: {autoscientist.get('protocol')}",
                    f"- Agent notes: {len(autoscientist.get('agent_forum', []))}",
                    f"- Dead ends tracked: {len(autoscientist.get('shared_state', {}).get('dead_end_registry', []))}",
                    "",
                ]
            )
        if isinstance(implementation_stages, dict):
            active_phase = implementation_stages.get("active_phase", {})
            next_steps = implementation_stages.get("next_implementation_order", [])
            lines.extend(
                [
                    "## Master roadmap stages",
                    "",
                    f"- Active phase: {active_phase.get('id', '-') if isinstance(active_phase, dict) else '-'} | {active_phase.get('title', '-') if isinstance(active_phase, dict) else '-'}",
                    f"- Next steps queued: {len(next_steps) if isinstance(next_steps, list) else 0}",
                    "",
                ]
            )
            if isinstance(next_steps, list):
                for item in next_steps[:5]:
                    if not isinstance(item, dict):
                        continue
                    lines.append(
                        f"- {item.get('priority', '-')}. {item.get('task', '-')} | phase={item.get('phase', '-')} | status={item.get('status', '-')}"
                    )
                lines.append("")
        lines.extend(
            [
                "## Evidence paths",
                "",
                f"- Supervisor context: `{self.latest_context_path.resolve()}`",
                f"- Latest report: `{self.latest_report_path.resolve()}`",
                f"- Hypotheses queue: `{self.hypotheses_path.resolve()}`",
                f"- Experiment queue: `{self.experiment_queue_path.resolve()}`",
                f"- Result judgement: `{self.result_judgement_path.resolve()}`",
                f"- No-trade audit: `{self.no_trade_audit_path.resolve()}`",
                f"- Backtest quality gate: `{self.backtest_quality_gate_path.resolve()}`",
                f"- Model lineage audit: `{self.model_lineage_audit_path.resolve()}`",
                f"- AutoScientists cycle: `{self.autoscientist_cycle_path.resolve()}`",
                f"- Agent forum: `{self.agent_forum_path.resolve()}`",
                f"- Improvement proposals: `{self.improvement_proposals_path.resolve()}`",
                f"- Implementation stages: `{self.implementation_stages_path.resolve()}`",
                f"- Learning journal: `{self.learning_journal_path.resolve()}`",
                f"- Self-improvement plan: `{self.self_improvement_plan_path.resolve()}`",
                f"- Leaderboard: `{snapshot.get('paths', {}).get('leaderboard_csv', '')}`",
                "",
                "## Response format for Codex",
                "",
                "Please answer with:",
                "",
                "1. Chosen hypothesis",
                "2. Why it has the best reward/risk",
                "3. Exact next action",
                "4. Files/functions to inspect or edit",
                "5. Tests/backtests to run",
                "6. Safety constraints",
                "7. If code changes are needed, reference the exact proposal_id from `improvement_proposals.json`",
                "",
                "After Codex answers, save the response into `research/supervisor/latest_codex_response.md` or ask the GUI to record it, so the supervisor can learn from it in the next cycle.",
            ]
        )
        return "\n".join(lines) + "\n"

    def _update_memory(self, cycle: ResearchCycle) -> None:
        memory = _read_json(self.memory_path, {"cycles": [], "idea_scores": {}})
        cycles = memory.setdefault("cycles", [])
        cycles.append(
            {
                "created_at": cycle.created_at,
                "objective": cycle.objective,
                "observations": cycle.observations,
                "hypotheses": [asdict(item) for item in cycle.hypotheses],
                "warnings": cycle.warnings,
            }
        )
        memory["cycles"] = cycles[-50:]
        idea_scores = memory.setdefault("idea_scores", {})
        for hypothesis in cycle.hypotheses:
            item = idea_scores.setdefault(hypothesis.title, {"seen": 0, "priority": hypothesis.priority, "last_seen": ""})
            item["seen"] = int(item.get("seen", 0)) + 1
            item["priority"] = min(int(item.get("priority", hypothesis.priority)), hypothesis.priority)
            item["last_seen"] = cycle.created_at
        _write_json(self.memory_path, memory)

    def _render_context_markdown(self, cycle: ResearchCycle, snapshot: dict[str, Any], analysis: dict[str, Any]) -> str:
        lines = [
            "# AI Research Supervisor Context",
            "",
            f"Generated: {cycle.created_at}",
            f"Objective: {cycle.objective}",
            "",
            "## What this supervisor does",
            "",
            "It reads bot evidence, tracks local research memory, creates trading hypotheses, and proposes safe experiments. It does not place trades and does not change live settings automatically.",
            "",
            "## Observations",
            "",
        ]
        lines.extend(f"- {item}" for item in cycle.observations)
        if cycle.warnings:
            lines.extend(["", "## Warnings", ""])
            lines.extend(f"- {item}" for item in cycle.warnings)
        lines.extend(["", "## Ranked Hypotheses", ""])
        for index, hypothesis in enumerate(cycle.hypotheses, start=1):
            lines.extend(
                [
                    f"### {index}. {hypothesis.title}",
                    "",
                    f"- Priority: {hypothesis.priority}",
                    f"- Risk: {hypothesis.risk}",
                    f"- Source: {hypothesis.source}",
                    f"- Rationale: {hypothesis.rationale}",
                    f"- Experiment: {hypothesis.experiment}",
                    f"- Expected metric: {hypothesis.expected_metric}",
                    "",
                ]
            )
        result_judgements = analysis.get("result_judgements", [])
        if result_judgements:
            lines.extend(["", "## Backtest Result Judge", ""])
            for index, item in enumerate(result_judgements[:8], start=1):
                lines.extend(
                    [
                        f"### {index}. {item.get('title', '')}",
                        "",
                        f"- Verdict: {item.get('verdict', '')}",
                        f"- Severity: {item.get('severity', '')}",
                        f"- Evidence: {item.get('evidence', '')}",
                        f"- Recommended action: {item.get('recommended_action', '')}",
                        "",
                    ]
                )
        no_trade_audit = analysis.get("no_trade_audit", {})
        backtest_quality_gate = analysis.get("backtest_quality_gate", {})
        lines.extend(
            [
                "",
                "## No-Trade Debugger",
                "",
                f"- Zero-trade runs found: {no_trade_audit.get('zero_trade_runs', 0)}",
                f"- Single next test: {no_trade_audit.get('single_next_test', '-')}",
                f"- Log keyword counts: `{json.dumps(no_trade_audit.get('log_keyword_counts', {}), ensure_ascii=False)}`",
                "",
            ]
        )
        for blocker in no_trade_audit.get("likely_blockers", [])[:8]:
            lines.append(f"- Possible blocker: {blocker.get('blocker')} | why: {blocker.get('why')} | test: {blocker.get('test')}")

        lines.extend(
            [
                "",
                "## Backtest Quality Gate",
                "",
                f"- Status: {backtest_quality_gate.get('status', '')}",
                f"- Minimum trades for claim: {backtest_quality_gate.get('min_trades_for_claim', '')}",
                f"- Counts: `{json.dumps(backtest_quality_gate.get('counts', {}), ensure_ascii=False)}`",
                f"- Next action: {backtest_quality_gate.get('next_action', '')}",
                "",
            ]
        )
        for problem in backtest_quality_gate.get("problem_rows", [])[:8]:
            lines.append(
                "- Problem row: "
                f"{problem.get('symbol')} {problem.get('timeframe')} {problem.get('family')} {problem.get('scenario')} | "
                f"status={problem.get('quality_status')} | trades={problem.get('trades')} | next={problem.get('next_single_test')}"
            )

        lineage = analysis.get("model_lineage_audit", {})
        lines.extend(
            [
                "",
                "## Model Lineage Auditor",
                "",
                f"- Status: {lineage.get('status', '')}",
                f"- Matching models: {len(lineage.get('matching_models', []))}",
                f"- Active feature count: {lineage.get('active_setup', {}).get('active_feature_count', 0)}",
                "",
            ]
        )
        for issue in lineage.get("issues", [])[:8]:
            lines.append(f"- {issue.get('severity', '')}: {issue.get('issue', '')} Action: {issue.get('action', '')}")

        experiment_queue = analysis.get("experiment_queue", [])
        improvement_proposals = analysis.get("improvement_proposals", [])
        autoscientist = analysis.get("autoscientist", {})
        if experiment_queue:
            lines.extend(["", "## Experiment Queue", ""])
            for index, plan in enumerate(experiment_queue[:8], start=1):
                changes = "; ".join(f"{item.get('variant')}: {item.get('change')}" for item in plan.get("control_changes", [])[:5])
                lines.extend(
                    [
                        f"### {index}. {plan.get('title', '')}",
                        "",
                        f"- Priority: {plan.get('priority', '')}",
                        f"- Symbol/TF: {plan.get('symbol', '')} {plan.get('timeframe', '')}",
                        f"- Engine: {plan.get('engine', '')}",
                        f"- Hypothesis: {plan.get('hypothesis', '')}",
                        f"- Changes: {changes}",
                        f"- Success: {plan.get('success_metric', '')}",
                        f"- Safety: {plan.get('safety', '')}",
                        "",
                    ]
                )
        if improvement_proposals:
            lines.extend(["", "## AutoScientists-Style Self-Improvement Proposals", ""])
            for index, proposal in enumerate(improvement_proposals[:8], start=1):
                lines.extend(
                    [
                        f"### {index}. {proposal.get('title', '')}",
                        "",
                        f"- Proposal ID: {proposal.get('proposal_id', '')}",
                        f"- Category: {proposal.get('category', '')}",
                        f"- Priority: {proposal.get('priority', '')}",
                        f"- Expected gain: {proposal.get('expected_gain', '')}",
                        f"- Risk: {proposal.get('risk', '')}",
                        f"- Rationale: {proposal.get('rationale', '')}",
                        f"- Affected files: {', '.join(str(item) for item in proposal.get('affected_files', []))}",
                        f"- Validation: {'; '.join(str(item) for item in proposal.get('validation', []))}",
                        f"- Safety gate: {proposal.get('safety_gate', '')}",
                        "",
                    ]
                )
        if isinstance(autoscientist, dict) and autoscientist.get("agent_forum"):
            lines.extend(["", "## Research Agent Forum", ""])
            for note in autoscientist.get("agent_forum", [])[:8]:
                lines.extend(
                    [
                        f"### {note.get('role', '')} / {note.get('team', '')}",
                        "",
                        f"- Verdict: {note.get('verdict', '')}",
                        f"- Confidence: {note.get('confidence', '')}",
                        f"- Evidence: {note.get('evidence', '')}",
                        f"- Proposal: {note.get('proposal', '')}",
                        f"- Safety: {note.get('safety_gate', '')}",
                        "",
                    ]
                )
        implementation_stages = analysis.get("implementation_stages", {})
        if isinstance(implementation_stages, dict) and implementation_stages.get("phases"):
            active_phase = implementation_stages.get("active_phase", {})
            next_steps = implementation_stages.get("next_implementation_order", [])
            lines.extend(
                [
                    "",
                    "## Master Roadmap Implementation Stages",
                    "",
                    f"- Source: {implementation_stages.get('source', '')}",
                    f"- Active phase: {active_phase.get('id', '-') if isinstance(active_phase, dict) else '-'} | {active_phase.get('title', '-') if isinstance(active_phase, dict) else '-'}",
                    f"- Next queued implementation steps: {len(next_steps) if isinstance(next_steps, list) else 0}",
                    "",
                ]
            )
            for phase in implementation_stages.get("phases", [])[:6]:
                if not isinstance(phase, dict):
                    continue
                pending = [task for task in phase.get("tasks", []) if isinstance(task, dict) and task.get("status") not in {"done", "research_only"}]
                lines.append(
                    f"- {phase.get('id', '')}: {phase.get('title', '')} | status={phase.get('status', '')} | open_tasks={len(pending)}"
                )
            lines.append("")
            if isinstance(next_steps, list) and next_steps:
                lines.append("Top safe next steps:")
                for item in next_steps[:6]:
                    if isinstance(item, dict):
                        lines.append(
                            f"- {item.get('task_id', '-')}: {item.get('task', '-')} | phase={item.get('phase', '-')} | action={item.get('safe_next_action', '-')}"
                        )
                lines.append("")
        lines.extend(
            [
                "## Current Bot Snapshot",
                "",
                "```json",
                json.dumps(
                    {
                        "config": snapshot.get("config", {}),
                        "leaderboard": snapshot.get("leaderboard", {}),
                        "top_scenarios": snapshot.get("scenarios", [])[:10],
                        "counts": {
                            "experiments": snapshot.get("experiment_count", 0),
                            "model_registry": snapshot.get("model_registry_count", 0),
                            "model_versions": snapshot.get("model_version_count", 0),
                            "codex_requests": snapshot.get("codex_dialogue", {}).get("requests", 0),
                            "codex_responses": snapshot.get("codex_dialogue", {}).get("responses", 0),
                            "experiment_queue": len(experiment_queue),
                            "lineage_issues": len(lineage.get("issues", [])),
                            "zero_trade_runs": no_trade_audit.get("zero_trade_runs", 0),
                            "backtest_quality_status": backtest_quality_gate.get("status", ""),
                            "improvement_proposals": len(improvement_proposals),
                            "agent_forum_notes": len(autoscientist.get("agent_forum", [])) if isinstance(autoscientist, dict) else 0,
                        },
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                "```",
                "",
                "## Suggested next prompt for Codex",
                "",
                "Проаналізуй `research/supervisor/assistant_context.md`, вибери 1-2 гіпотези з найкращим reward/risk, запусти або підготуй A/B backtest без зміни live-режиму.",
                "",
                "## Dialogue Bridge",
                "",
                f"- Latest request to Codex: `{self.latest_codex_request_path.resolve()}`",
                f"- Latest response from Codex: `{self.latest_codex_response_path.resolve()}`",
                f"- Codex research brief: `{self.research_brief_path.resolve()}`",
                f"- Next best actions: `{self.next_actions_path.resolve()}`",
                f"- Request queue: `{self.codex_requests_path.resolve()}`",
                f"- Response queue: `{self.codex_responses_path.resolve()}`",
                f"- Experiment queue: `{self.experiment_queue_path.resolve()}`",
                f"- Result judgement: `{self.result_judgement_path.resolve()}`",
                f"- No-trade audit: `{self.no_trade_audit_path.resolve()}`",
                f"- Backtest quality gate: `{self.backtest_quality_gate_path.resolve()}`",
                f"- Model lineage audit: `{self.model_lineage_audit_path.resolve()}`",
                f"- AutoScientists cycle: `{self.autoscientist_cycle_path.resolve()}`",
                f"- Agent forum: `{self.agent_forum_path.resolve()}`",
                f"- Improvement proposals: `{self.improvement_proposals_path.resolve()}`",
                f"- Implementation stages: `{self.implementation_stages_path.resolve()}`",
                f"- Learning journal: `{self.learning_journal_path.resolve()}`",
                f"- Self-improvement plan: `{self.self_improvement_plan_path.resolve()}`",
            ]
        )
        return "\n".join(lines) + "\n"


def main() -> None:
    supervisor = TradingResearchSupervisor(Path.cwd())
    cycle = supervisor.run_cycle()
    print(f"Research Supervisor finished: {len(cycle.hypotheses)} hypotheses")
    print(f"Report: {cycle.report_path}")
    print(f"Context: {cycle.context_path}")


if __name__ == "__main__":
    main()
