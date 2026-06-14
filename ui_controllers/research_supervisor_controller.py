from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from config import save_config
from research.supervisor import TradingResearchSupervisor


class ResearchSupervisorController:
    """AI Research Supervisor panel, cycle runner, and artifact actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_research_supervisor_panel(self, parent: ttk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(3, weight=1)

        ttk.Label(parent, text="AI Research Supervisor", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            parent,
            text=(
                "Окремий read-only дослідник у стилі AutoScientists: збирає leaderboard, registry моделей, сценарії, логи і config; "
                "веде пам'ять, форум ролей, dead-end registry, гіпотези, experiment queue і patch-proposals для Codex. "
                "Він не відкриває угоди і не змінює live самостійно."
            ),
            style="SubHeading.TLabel",
            wraplength=1180,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(4, 12))

        controls = ttk.Frame(parent, style="Card.TFrame", padding=14)
        controls.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        controls.grid_columnconfigure(1, weight=1)
        controls.grid_columnconfigure(4, weight=1)

        ttk.Checkbutton(controls, text="Enable supervisor", variable=self.research_supervisor_enabled_var).grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Checkbutton(controls, text="Auto on startup", variable=self.research_supervisor_auto_var).grid(row=0, column=1, sticky="w", padx=(0, 12))
        ttk.Checkbutton(controls, text="Dialogue bridge", variable=self.research_supervisor_dialogue_var).grid(row=0, column=2, sticky="w", padx=(0, 12))
        ttk.Checkbutton(controls, text="Auto message to Codex", variable=self.research_supervisor_auto_request_var).grid(row=0, column=3, sticky="w", padx=(0, 12))
        ttk.Label(controls, text="Objective", style="Body.TLabel").grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Entry(controls, textvariable=self.research_supervisor_objective_var).grid(row=1, column=1, columnspan=4, sticky="ew", pady=(10, 0))

        buttons = ttk.Frame(controls, style="CardInner.TFrame")
        buttons.grid(row=2, column=0, columnspan=5, sticky="ew", pady=(12, 0))
        for index in range(5):
            buttons.grid_columnconfigure(index, weight=1)
        ttk.Button(buttons, text=self._with_icon("◇", "Run research cycle"), style="Accent.TButton", command=self._run_research_supervisor_cycle).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text=self._with_icon("✓", "Save settings"), style="Neutral.TButton", command=self._save_research_supervisor_settings).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text=self._with_icon("↗", "Create Codex request"), style="Neutral.TButton", command=self._create_research_supervisor_codex_request).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text=self._with_icon("⧉", "Open request"), style="Neutral.TButton", command=self._open_research_supervisor_codex_request).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text=self._with_icon("▣", "Open folder"), style="Neutral.TButton", command=self._open_research_supervisor_folder).grid(row=0, column=4, sticky="ew")

        second_buttons = ttk.Frame(controls, style="CardInner.TFrame")
        second_buttons.grid(row=3, column=0, columnspan=5, sticky="ew", pady=(8, 0))
        for index in range(6):
            second_buttons.grid_columnconfigure(index, weight=1)
        ttk.Button(second_buttons, text=self._with_icon("⧉", "Open context"), style="Neutral.TButton", command=self._open_research_supervisor_context).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(second_buttons, text=self._with_icon("↙", "Open latest response"), style="Neutral.TButton", command=self._open_research_supervisor_codex_response).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(second_buttons, text=self._with_icon("◇", "Open AI cycle"), style="Neutral.TButton", command=self._open_research_supervisor_autoscientist_cycle).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(second_buttons, text=self._with_icon("▤", "Open proposals"), style="Neutral.TButton", command=self._open_research_supervisor_improvement_proposals).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(second_buttons, text=self._with_icon("≡", "Open learning"), style="Neutral.TButton", command=self._open_research_supervisor_learning_journal).grid(row=0, column=4, sticky="ew", padx=(0, 8))
        ttk.Button(second_buttons, text=self._with_icon("?", "Open info"), style="Neutral.TButton", command=lambda: self._show_info(section_title="25. AI Research Supervisor")).grid(row=0, column=5, sticky="ew")

        third_buttons = ttk.Frame(controls, style="CardInner.TFrame")
        third_buttons.grid(row=4, column=0, columnspan=5, sticky="ew", pady=(8, 0))
        for index in range(2):
            third_buttons.grid_columnconfigure(index, weight=1)
        ttk.Button(third_buttons, text=self._with_icon("◆", "Open agent brief"), style="Neutral.TButton", command=self._open_research_supervisor_brief).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(third_buttons, text=self._with_icon("▦", "Open next actions"), style="Neutral.TButton", command=self._open_research_supervisor_next_actions).grid(row=0, column=1, sticky="ew")

        ttk.Label(parent, textvariable=self.research_supervisor_status_var, style="CardTitle.TLabel").grid(row=3, column=0, sticky="nw", pady=(0, 4))

        text_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        text_card.grid(row=4, column=0, sticky="nsew")
        text_card.grid_columnconfigure(0, weight=1)
        text_card.grid_rowconfigure(0, weight=1)
        self.research_supervisor_text = tk.Text(
            text_card,
            wrap="word",
            bg="#fffdf9",
            fg="#203040",
            relief="flat",
            font=("Consolas", 10),
            padx=12,
            pady=12,
            height=22,
        )
        scroll = ttk.Scrollbar(text_card, orient="vertical", command=self.research_supervisor_text.yview)
        self.research_supervisor_text.configure(yscrollcommand=scroll.set)
        self.research_supervisor_text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._bind_text_actions(self.research_supervisor_text, "research supervisor")
        self._refresh_research_supervisor_preview()
        self._refresh_scalper_status()

    def _research_supervisor_dir(self) -> Path:
        raw = str(getattr(self.config, "research_supervisor_output_dir", "research/supervisor") or "research/supervisor")
        path = Path(raw)
        if not path.is_absolute():
            path = Path(getattr(self.app, "root", Path.cwd())) / path
        return path

    def _refresh_research_supervisor_preview(self) -> None:
        if self.research_supervisor_text is None:
            return
        context_path = self._research_supervisor_dir() / "assistant_context.md"
        self.research_supervisor_context_path_var.set(str(context_path))
        self.research_supervisor_report_path_var.set(str(self._research_supervisor_dir() / "latest_report.json"))
        if context_path.exists():
            try:
                text = context_path.read_text(encoding="utf-8")
            except Exception as exc:
                text = f"Cannot read Research Supervisor context:\n{exc}"
            self.research_supervisor_status_var.set(f"Research Supervisor: latest context loaded from {context_path}")
        else:
            text = (
                "AI Research Supervisor ще не запускався.\n\n"
                "Натисни `Run research cycle`, і він збере leaderboard, registry, scenario ranking, config і logs, "
                "після чого створить:\n\n"
                "- research/supervisor/assistant_context.md\n"
                "- research/supervisor/latest_report.json\n"
                "- research/supervisor/hypotheses_queue.json\n"
                "- research/supervisor/experiment_queue.json\n"
                "- research/supervisor/result_judgement.json\n"
                "- research/supervisor/no_trade_audit.json\n"
                "- research/supervisor/backtest_quality_gate.json\n"
                "- research/supervisor/model_lineage_audit.json\n"
                "- research/supervisor/autoscientist_cycle.json\n"
                "- research/supervisor/agent_forum.json\n"
                "- research/supervisor/improvement_proposals.json\n"
                "- research/supervisor/learning_journal.jsonl\n"
                "- research/supervisor/self_improvement_plan.md\n"
                "- research/supervisor/research_supervisor_memory.json\n"
                "- research/supervisor/latest_codex_request.md\n"
                "- research/supervisor/codex_requests.jsonl\n"
                "- research/supervisor/codex_responses.jsonl\n"
            )
            self.research_supervisor_status_var.set("Research Supervisor: idle, no context yet")
        self.research_supervisor_text.configure(state="normal")
        self.research_supervisor_text.delete("1.0", "end")
        self.research_supervisor_text.insert("1.0", text)
        self.research_supervisor_text.configure(state="disabled")

    def _save_research_supervisor_settings(self) -> None:
        self.config.research_supervisor_enabled = bool(self.research_supervisor_enabled_var.get())
        self.config.research_supervisor_auto_on_startup = bool(self.research_supervisor_auto_var.get())
        self.config.research_supervisor_dialogue_enabled = bool(self.research_supervisor_dialogue_var.get())
        self.config.research_supervisor_auto_codex_request = bool(self.research_supervisor_auto_request_var.get())
        self.app.config.research_supervisor_enabled = self.config.research_supervisor_enabled
        self.app.config.research_supervisor_auto_on_startup = self.config.research_supervisor_auto_on_startup
        self.app.config.research_supervisor_dialogue_enabled = self.config.research_supervisor_dialogue_enabled
        self.app.config.research_supervisor_auto_codex_request = self.config.research_supervisor_auto_codex_request
        save_config(self.app.config, self.config_path)
        self._append_log("Research Supervisor settings saved to config.json")
        messagebox.showinfo("Research Supervisor", "Settings saved.")

    def _run_research_supervisor_cycle(self) -> None:
        if not self.research_supervisor_enabled_var.get():
            messagebox.showinfo("Research Supervisor", "Enable supervisor first.")
            return
        objective = self.research_supervisor_objective_var.get().strip() or "Improve trading scenarios safely"
        self._save_research_supervisor_settings()
        self.research_supervisor_status_var.set("Research Supervisor: collecting evidence and generating hypotheses...")
        self.status_var.set("Research Supervisor running...")

        def worker() -> None:
            try:
                supervisor = TradingResearchSupervisor(Path(getattr(self.app, "root", Path.cwd())), self.app.config)
                cycle = supervisor.run_cycle(objective=objective)
                self.root.after(0, lambda result=cycle: self._finish_research_supervisor_cycle(cycle=result, error=None))
            except Exception as exc:
                self.root.after(0, lambda err=exc: self._finish_research_supervisor_cycle(cycle=None, error=err))

        threading.Thread(target=worker, daemon=True).start()

    def _create_research_supervisor_codex_request(self) -> None:
        try:
            self._save_research_supervisor_settings()
            supervisor = TradingResearchSupervisor(Path(getattr(self.app, "root", Path.cwd())), self.app.config)
            message = supervisor.create_codex_request(question=None)
            self.research_supervisor_status_var.set(f"Research Supervisor: wrote message to Codex {message.message_id}")
            self._append_log(f"Research Supervisor wrote Codex request: {supervisor.latest_codex_request_path}")
            self._refresh_research_supervisor_preview()
        except Exception as exc:
            messagebox.showerror("Research Supervisor", f"Cannot create Codex request:\n{exc}")

    def _open_research_supervisor_codex_request(self) -> None:
        self._open_local_path(str(self._research_supervisor_dir() / "latest_codex_request.md"))

    def _open_research_supervisor_codex_response(self) -> None:
        response_path = self._research_supervisor_dir() / "latest_codex_response.md"
        if not response_path.exists():
            response_path.parent.mkdir(parents=True, exist_ok=True)
            response_path.write_text(
                "# Latest Codex Response\n\n"
                "Paste or save Codex answer here if you want the next Research Supervisor cycle to read it.\n",
                encoding="utf-8",
            )
        self._open_local_path(str(response_path))

    def _finish_research_supervisor_cycle(self, cycle: object | None, error: Exception | None) -> None:
        if error is not None:
            self.research_supervisor_status_var.set(f"Research Supervisor failed: {error}")
            self.status_var.set("Research Supervisor failed.")
            self._append_log(f"Research Supervisor failed: {error}")
            messagebox.showerror("Research Supervisor", f"Research cycle failed:\n{error}")
            return
        hypotheses_count = len(getattr(cycle, "hypotheses", []) or [])
        experiment_queue_path = str(getattr(cycle, "experiment_queue_path", "") or "")
        context_path = str(getattr(cycle, "context_path", "") or "")
        report_path = str(getattr(cycle, "report_path", "") or "")
        self.research_supervisor_context_path_var.set(context_path)
        self.research_supervisor_report_path_var.set(report_path)
        self.research_supervisor_status_var.set(f"Research Supervisor: generated {hypotheses_count} hypotheses and experiment queue")
        self.status_var.set("Research Supervisor finished.")
        self._append_log(f"Research Supervisor finished | hypotheses={hypotheses_count} | context={context_path} | experiments={experiment_queue_path}")
        self._refresh_research_supervisor_preview()

    def _open_research_supervisor_context(self) -> None:
        self._open_local_path(str(self._research_supervisor_dir() / "assistant_context.md"))

    def _open_research_supervisor_autoscientist_cycle(self) -> None:
        self._open_local_path(str(self._research_supervisor_dir() / "autoscientist_cycle.json"))

    def _open_research_supervisor_improvement_proposals(self) -> None:
        self._open_local_path(str(self._research_supervisor_dir() / "improvement_proposals.json"))

    def _open_research_supervisor_learning_journal(self) -> None:
        journal_path = self._research_supervisor_dir() / "learning_journal.jsonl"
        if not journal_path.exists():
            journal_path.parent.mkdir(parents=True, exist_ok=True)
            journal_path.write_text("", encoding="utf-8")
        self._open_local_path(str(journal_path))

    def _open_research_supervisor_brief(self) -> None:
        brief_path = self._research_supervisor_dir() / "codex_research_brief.md"
        if not brief_path.exists():
            brief_path.parent.mkdir(parents=True, exist_ok=True)
            brief_path.write_text(
                "# Codex Research Brief\n\nRun Research Supervisor cycle first.\n",
                encoding="utf-8",
            )
        self._open_local_path(str(brief_path))

    def _open_research_supervisor_next_actions(self) -> None:
        actions_path = self._research_supervisor_dir() / "next_best_actions.json"
        if not actions_path.exists():
            actions_path.parent.mkdir(parents=True, exist_ok=True)
            actions_path.write_text("[]\n", encoding="utf-8")
        self._open_local_path(str(actions_path))

    def _open_research_supervisor_folder(self) -> None:
        folder = self._research_supervisor_dir()
        folder.mkdir(parents=True, exist_ok=True)
        self._open_local_path(str(folder))
