from __future__ import annotations

import os
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any


class InfoController:
    """Root menu and structured guide/help center UI."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _show_info(self, section_title: str | None = None) -> None:
            if self.info_window is not None and self.info_window.winfo_exists():
                self._raise_auxiliary_window(self.info_window)
                if section_title:
                    self._set_info_section(section_title)
                    if self.info_sections_listbox is not None:
                        titles = list(self.info_section_lookup.keys())
                        if section_title in titles:
                            idx = titles.index(section_title)
                            self.info_sections_listbox.selection_clear(0, "end")
                            self.info_sections_listbox.selection_set(idx)
                            self.info_sections_listbox.activate(idx)
                            self.info_sections_listbox.see(idx)
                return

            self.info_window = tk.Toplevel(self.root)
            self.info_window.title("Структурований центр довідки")
            self._mark_auxiliary_window(self.info_window)
            self.info_window.geometry("1480x900")
            self.info_window.minsize(1120, 700)
            self.info_window.configure(bg="#f4f7fb")
            self._apply_app_icon(self.info_window)

            frame = ttk.Frame(self.info_window, style="Root.TFrame", padding=16)
            frame.pack(fill="both", expand=True)
            frame.grid_columnconfigure(0, weight=1)
            frame.grid_rowconfigure(2, weight=1)

            info_brand = ttk.Frame(frame, style="Root.TFrame")
            info_brand.grid(row=0, column=0, sticky="ew")
            info_brand.grid_columnconfigure(1, weight=1)
            self._build_logo_mark(info_brand, size=72, bg="#f4f7fb").grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 16))
            ttk.Label(info_brand, text="Центр довідки бота", style="Heading.TLabel").grid(row=0, column=1, sticky="w")
            ttk.Label(info_brand, text="AI Quant Platform: multi-model trading intelligence", style="SubHeading.TLabel").grid(row=1, column=1, sticky="w", pady=(2, 0))
            ttk.Label(
                frame,
                text=f"Структурована довідка, питання-відповіді та внутрішні меню. Повний markdown-гайд збережений тут: {self.guide_path}",
                style="SubHeading.TLabel",
            ).grid(row=1, column=0, sticky="w", pady=(10, 12))

            notebook = ttk.Notebook(frame)
            notebook.grid(row=2, column=0, sticky="nsew")

            sections_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
            questions_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
            menus_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
            notebook.add(sections_tab, text=self._with_icon("≡", "Секції довідки"))
            notebook.add(questions_tab, text=self._with_icon("?", "Питання"))
            notebook.add(menus_tab, text=self._with_icon("▣", "Внутрішні меню"))

            self._build_info_section_tab(sections_tab, initial_section=section_title)
            self._build_info_questions_tab(questions_tab)
            self._build_info_menus_tab(menus_tab)

            def on_close() -> None:
                if self.info_window is not None:
                    self.info_window.destroy()
                self.info_window = None
                self.info_sections_listbox = None
                self.info_section_text = None
                self.info_section_lookup = {}
                self.info_section_display_lookup = {}

            buttons = ttk.Frame(frame, style="Root.TFrame")
            buttons.grid(row=3, column=0, sticky="ew", pady=(12, 0))
            ttk.Button(buttons, text=self._with_icon("↗", "Відкрити файл довідки"), style="Neutral.TButton", command=self._open_guide_file).pack(side="left")
            ttk.Button(buttons, text=self._with_icon("⚙", "Відкрити Layers"), style="Neutral.TButton", command=lambda: self._focus_main_tab("Layers")).pack(side="left", padx=(8, 0))
            ttk.Button(buttons, text=self._with_icon("◬", "Відкрити Training"), style="Neutral.TButton", command=lambda: self._focus_main_tab("Training")).pack(side="left", padx=(8, 0))
            ttk.Button(buttons, text=self._with_icon("▤", "Відкрити Backtest"), style="Neutral.TButton", command=lambda: self._focus_main_tab("Backtest")).pack(side="left", padx=(8, 0))
            ttk.Button(buttons, text=self._with_icon("×", "Закрити"), style="Accent.TButton", command=on_close).pack(side="right")
            self.info_window.protocol("WM_DELETE_WINDOW", on_close)
            self._raise_auxiliary_window(self.info_window)
            self._append_log(f"Opened guide window from {self.guide_path}")

    def _build_root_menu(self) -> None:
        menubar = tk.Menu(self.root)

        program_menu = tk.Menu(menubar, tearoff=False)
        program_menu.add_command(label=self._with_icon("?", "Відкрити довідку"), command=self._show_info)
        program_menu.add_command(label=self._with_icon("↗", "Відкрити файл довідки"), command=self._open_guide_file)
        program_menu.add_separator()
        program_menu.add_command(label=self._with_icon("×", "Вихід"), command=self._on_close)
        menubar.add_cascade(label="Програма", menu=program_menu)

        navigate_menu = tk.Menu(menubar, tearoff=False)
        tab_icons = {
            "Signals": "○",
            "Controls": "◉",
            "MT5": "◇",
            "Scanner": "⌕",
            "Scalper": "◍",
            "HUD": "□",
            "Model Health": "◌",
            "Positions": "▭",
            "Backtest": "≣",
            "Leaderboard": "▤",
            "Researcher": "◇",
            "Training": "△",
            "Layers": "⚙",
            "Log": "☰",
        }
        for title in ["Signals", "Controls", "MT5", "Scanner", "Scalper", "HUD", "Model Health", "Positions", "Backtest", "Leaderboard", "Researcher", "Training", "Auto Trainer", "Layers", "Log"]:
            navigate_menu.add_command(label=self._with_icon(tab_icons.get(title, ""), title), command=lambda value=title: self._focus_main_tab(value))
        menubar.add_cascade(label="Навігація", menu=navigate_menu)

        actions_menu = tk.Menu(menubar, tearoff=False)
        actions_menu.add_command(label=self._with_icon("▤", "Запустити Python backtest"), command=self._run_backtest)
        actions_menu.add_command(label=self._with_icon("◈", "Запустити MT5 backtest"), command=self._run_mt5_backtest)
        actions_menu.add_command(label=self._with_icon("▶", "Запустити live"), command=self._start_live)
        actions_menu.add_command(label=self._with_icon("■", "Зупинити live"), command=self._stop_live)
        actions_menu.add_separator()
        actions_menu.add_command(label=self._with_icon("↻", "Оновити натреновані моделі"), command=self._refresh_trained_models_catalog)
        actions_menu.add_command(label=self._with_icon("↻", "Оновити лідерборд"), command=lambda: self._refresh_leaderboard(silent=False))
        menubar.add_cascade(label="Дії", menu=actions_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label=self._with_icon("▣", "Пояснення блоку Current Stack Summary"), command=lambda: self._show_info(section_title="3.3.1. Як читати блок `Current Stack Summary`"))
        help_menu.add_command(label=self._with_icon("◌", "Карта AI layer-ів"), command=lambda: self._show_info(section_title="12.5. Які AI layer-и реально керують виходом"))
        help_menu.add_command(label=self._with_icon("★", "Нові сценарії стеків"), command=lambda: self._show_info(section_title="3.2.6. Найкращі нові сценарії по нових стеках"))
        help_menu.add_separator()
        help_menu.add_command(label=self._with_icon("?", "Відкрити всю довідку"), command=self._show_info)
        menubar.add_cascade(label="Довідка", menu=help_menu)

        self.root.configure(menu=menubar)
    def _load_guide_sections(self) -> list[tuple[str, str]]:
        raw = self._load_guide_text()
        pattern = re.compile(r"^##\s+(.+)$", re.MULTILINE)
        matches = list(pattern.finditer(raw))
        sections: list[tuple[str, str]] = []
        if not matches:
            return [("Огляд", raw)]
        lead = raw[: matches[0].start()].strip()
        if lead:
            sections.append(("Огляд", lead))
        for index, match in enumerate(matches):
            title = match.group(1).strip()
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
            content = raw[start:end].strip()
            sections.append((title, content))
        return sections
    def _set_info_section(self, title: str) -> None:
        if self.info_section_text is None:
            return
        content = self.info_section_lookup.get(title, "")
        self.info_section_text.configure(state="normal")
        self.info_section_text.delete("1.0", "end")
        self.info_section_text.insert("end", f"{title}\n", "info_title")
        self.info_section_text.insert("end", "\n")
        in_code_block = False
        for raw_line in content.splitlines():
            line = raw_line.rstrip("\n")
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code_block = not in_code_block
                self.info_section_text.insert("end", "\n")
                continue
            if in_code_block:
                self.info_section_text.insert("end", f"{line}\n", "info_code")
                continue
            if stripped.startswith("#### "):
                self.info_section_text.insert("end", f"{stripped[5:]}\n", "info_h4")
                continue
            if stripped.startswith("### "):
                self.info_section_text.insert("end", f"{stripped[4:]}\n", "info_h3")
                continue
            if stripped.startswith("## "):
                self.info_section_text.insert("end", f"{stripped[3:]}\n", "info_h2")
                continue
            if stripped.startswith("- "):
                self.info_section_text.insert("end", f"• {stripped[2:]}\n", "info_bullet")
                continue
            if not stripped:
                self.info_section_text.insert("end", "\n")
                continue
            self.info_section_text.insert("end", f"{line}\n", "info_body")
        self.info_section_text.configure(state="disabled")
    def _format_info_nav_title(self, title: str, *, limit: int = 44) -> str:
        raw = str(title or "").strip()
        if not raw:
            return "Розділ"
        if raw == "Огляд":
            return "Огляд"
        match = re.match(r"^(\d+(?:\.\d+)*)\.\s*(.+)$", raw)
        if match:
            prefix = f"{match.group(1)}. "
            body = match.group(2).strip()
        else:
            prefix = ""
            body = raw
        compact = re.sub(r"\s+", " ", body).strip()
        available = max(16, limit - len(prefix))
        if len(compact) > available:
            compact = compact[: available - 1].rstrip() + "…"
        return f"{prefix}{compact}"
    def _build_info_section_tab(self, parent: ttk.Frame, *, initial_section: str | None = None) -> None:
        shell = ttk.Frame(parent, style="Root.TFrame")
        shell.pack(fill="both", expand=True)
        shell.grid_columnconfigure(0, weight=0, minsize=360)
        shell.grid_columnconfigure(1, weight=1)
        shell.grid_rowconfigure(0, weight=1)

        nav_card = ttk.Frame(shell, style="Card.TFrame", padding=12)
        nav_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        nav_card.grid_columnconfigure(0, weight=1, minsize=300)
        nav_card.grid_rowconfigure(2, weight=1)
        ttk.Label(nav_card, text="Розділи довідки", style="CardSubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            nav_card,
            text="Обери розділ у списку. Зліва тепер короткі й читабельні назви, а повний текст відкривається справа.",
            style="CardBody.TLabel",
            wraplength=320,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 8))

        listbox = tk.Listbox(
            nav_card,
            activestyle="none",
            bg="#fffdf9",
            fg="#203040",
            selectbackground="#dce9f9",
            selectforeground="#102847",
            highlightthickness=0,
            relief="flat",
            width=54,
            font=("Segoe UI", 10),
            exportselection=False,
        )
        listbox.grid(row=2, column=0, sticky="nsew")
        nav_scroll = ttk.Scrollbar(nav_card, orient="vertical", command=listbox.yview)
        nav_scroll.grid(row=2, column=1, sticky="ns")
        listbox.configure(yscrollcommand=nav_scroll.set)
        self.info_sections_listbox = listbox

        content_card = ttk.Frame(shell, style="Card.TFrame", padding=12)
        content_card.grid(row=0, column=1, sticky="nsew")
        content_card.grid_columnconfigure(0, weight=1)
        content_card.grid_rowconfigure(2, weight=1)
        ttk.Label(content_card, text="Вміст розділу", style="CardSubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            content_card,
            text="Повний заголовок і весь зміст вибраного розділу показуються тут.",
            style="CardBody.TLabel",
            wraplength=900,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 8))

        text = tk.Text(
            content_card,
            wrap="word",
            bg="#fffdf9",
            fg="#203040",
            relief="flat",
            font=("Segoe UI", 10),
            padx=14,
            pady=14,
        )
        text.grid(row=2, column=0, sticky="nsew")
        text_scroll = ttk.Scrollbar(content_card, orient="vertical", command=text.yview)
        text_scroll.grid(row=2, column=1, sticky="ns")
        text.configure(yscrollcommand=text_scroll.set, state="disabled")
        text.tag_configure("info_title", font=("Segoe UI Semibold", 16), foreground="#102847", spacing1=4, spacing3=12)
        text.tag_configure("info_h2", font=("Segoe UI Semibold", 13), foreground="#173a63", spacing1=10, spacing3=6)
        text.tag_configure("info_h3", font=("Segoe UI Semibold", 12), foreground="#214b7a", spacing1=8, spacing3=4)
        text.tag_configure("info_h4", font=("Segoe UI Semibold", 11), foreground="#2e5b8d", spacing1=6, spacing3=2)
        text.tag_configure("info_body", font=("Segoe UI", 10), foreground="#203040", spacing1=1, spacing3=2)
        text.tag_configure("info_bullet", lmargin1=18, lmargin2=34, font=("Segoe UI", 10), foreground="#203040", spacing1=1, spacing3=1)
        text.tag_configure("info_code", font=("Consolas", 9), background="#f3f6fa", foreground="#16324f", lmargin1=22, lmargin2=22, spacing1=2, spacing3=4)
        self.info_section_text = text
        self._bind_text_actions(text, "розділ довідки")

        self.info_section_lookup = {title: content for title, content in self._load_guide_sections()}
        section_titles = list(self.info_section_lookup.keys())
        self.info_section_display_lookup = {}
        for index, title in enumerate(section_titles):
            display = self._format_info_nav_title(title)
            candidate = display
            duplicate_counter = 2
            while candidate in self.info_section_display_lookup:
                candidate = f"{display} ({duplicate_counter})"
                duplicate_counter += 1
            self.info_section_display_lookup[candidate] = title
            listbox.insert("end", candidate)

        def on_select(_event: object) -> None:
            selected = listbox.curselection()
            if not selected:
                return
            display_title = str(listbox.get(selected[0]))
            title = self.info_section_display_lookup.get(display_title, display_title)
            self._set_info_section(title)

        listbox.bind("<<ListboxSelect>>", on_select)
        target = initial_section if initial_section in self.info_section_lookup else (section_titles[0] if section_titles else "Огляд")
        if target in section_titles:
            idx = section_titles.index(target)
            listbox.selection_set(idx)
            listbox.activate(idx)
            listbox.see(idx)
            self._set_info_section(target)
    def _build_info_question_item(self, parent: ttk.Frame, question: str, answer: str, *, open_default: bool = False) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.pack(fill="x", pady=(0, 10))
        body_var = tk.BooleanVar(value=open_default)
        indicator_var = tk.StringVar(value="−" if open_default else "+")
        header = ttk.Frame(card, style="CardInner.TFrame")
        header.pack(fill="x")

        answer_frame = ttk.Frame(card, style="CardInner.TFrame")
        answer_label = ttk.Label(answer_frame, text=answer, style="CardBody.TLabel", wraplength=860, justify="left")
        answer_label.pack(fill="x")

        def toggle() -> None:
            expanded = not body_var.get()
            body_var.set(expanded)
            indicator_var.set("−" if expanded else "+")
            if expanded:
                answer_frame.pack(fill="x", pady=(8, 0))
            else:
                answer_frame.pack_forget()

        ttk.Button(header, textvariable=indicator_var, style="TinyNeutral.TButton", command=toggle, width=3).pack(side="left")
        ttk.Button(header, text=question, style="Quiet.TButton", command=toggle).pack(side="left", fill="x", expand=True, padx=(8, 0))
        if open_default:
            answer_frame.pack(fill="x", pady=(8, 0))
    def _build_info_questions_tab(self, parent: ttk.Frame) -> None:
        container = self._build_scrollable_panel(parent, inner_style="Root.TFrame")
        ttk.Label(container, text="Питання та відповіді", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Відкрий питання, щоб побачити практичну відповідь. Тут зібрані найчастіші питання по навігації і роботі з ботом.",
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).pack(anchor="w", pady=(4, 12))

        faq_items = [
            ("З чого починати роботу з ботом?", "Найздоровіший порядок такий: 1. вибери символ, 2. вибери `Scenario`, 3. програма автоматично виставить Stack family, preset, layers, foundation, backend, router і runtime, 4. за потреби натренуй стек, 5. проганяй `Python Backtest`, 6. потім `MT5 Backtest`, 7. тільки після цього йди в live."),
            ("Що означає `Stack family`?", "Це головне сімейство архітектури: `current` — простий базовий стек, `next_gen` — просунутий practical-стек, `mamba_style` — Mamba-style research-гілка без заяви, що це справжня Mamba-2 SSD, `xlstm_chronos_lab` — Windows-friendly xLSTM/Chronos стек, `mamba2_ssd_lab` — окрема реальна Mamba-2 SSD WSL sidecar-гілка."),
            ("Що означає `Scenario`?", "`Scenario` це головний готовий механізм стеку. Він одразу виставляє family, `layer preset`, layer toggles, `foundation mode`, `sequence backend`, router, external runtime, bridge і ключові AI-налаштування. Якщо ти змінив `Scenario`, це майже завжди новий стек і його краще перевіряти як окрему модель."),
            ("Який сценарій зараз №1?", "`mamba2_nexus_tick_intelligence` — №1 за технологічністю: tick/order-flow -> real Mamba-2 SSD -> xLSTM memory -> attention/PatchTST/TFT -> XGBoost director -> RL/Risk/Regime/AI Exit. Для live не стартуй сліпо: спочатку train, frozen backtest, walk-forward і малий Blend."),
            ("Що вибрати для стабільного старту?", "Якщо хочеш обережно — `chronos_safe`. Якщо потрібен контрольний live-safe benchmark — `chronos_balanced` або `chronos2_balanced`. Якщо хочеш найкращий practical research/live кандидат — `hybrid_quant_smc_lab`. Якщо тестуєш Mamba-2 для реальної торгівлі — `mamba2_ssd_hybrid_systems`; якщо highest-tech research — `mamba2_nexus_tick_intelligence`."),
            ("Де керувати новим скальпером?", "Вибери `adaptive_ai_scalping_2026` у Layers, потім відкрий вкладку Scalper. Там є `Adaptive AI scoring 2026`, `Adaptive min score`, spread/session limits, ATR SL/TP/trailing і кнопка застосування scalper scenario."),
            ("Чому backtest може показати нуль угод?", "Найчастіше блокують: немає trained model для symbol/timeframe/family, scenario не збігається з моделлю, strict forward period, завищений Entry confidence, AI Exit, Strict risk gate, Adaptive min score, spread/session filter або Daily trade cap."),
            ("Що робити, якщо програма підвисає?", "Не запускай Training під час live, не вмикай усі heavy research layer-и одночасно, для live використовуй `chronos_safe`, `chronos_balanced`, `tcn_live` або перевірений `adaptive_ai_scalping_2026`, а foundation runtime став легший або `disabled`, якщо треба швидкість."),
            ("Що таке AI Research Supervisor?", "Це окремий read-only дослідник у вкладці Researcher. Він збирає leaderboard, registry моделей, сценарії, config і logs, формує гіпотези та створює `research/supervisor/assistant_context.md`, який Codex може читати для наступних A/B тестів."),
            ("Коли треба retrain?", "Retrain потрібен після будь-якої серйозної зміни стеку: зміна Scenario, Stack family, Layer preset, sequence architecture, foundation mode або важливих AI-layer-ів. Маленькі runtime-речі на кшталт start/end date retrain не вимагають."),
            ("Який сценарій найкращий для старту?", "Для обережного старту — `chronos_safe`. Для щоденного balanced testing і контролю — `chronos_balanced`. Для practical quant/SMC — `hybrid_quant_smc_lab`. Для Mamba-2 validation — `mamba2_ssd_hybrid_systems`. Для highest-tech research — `mamba2_nexus_tick_intelligence`. Для скальпера 2026 — `adaptive_ai_scalping_2026`."),
            ("Як працює FinBERT у боті?", "FinBERT живе в NLP Sentiment Service. Він читає новинний feed, формує sentiment direction, confidence і volatility impact, а потім цей сигнал зміщує ml_probability. Для реальної роботи потрібні локальна модель FinBERT і живий news ingest."),
            ("Які AI layer-и реально керують виходом?", "Direction формують CatBoost + sequence stack + director. Confidence коригують sentiment і regime layer-и. AI Exit Layer вирішує, чи варто входити та чи пора виходити. RL Risk Service визначає силу ризику. А SL/TP уже переважно веде RiskManager."),
            ("Як перенести модель на інший комп’ютер?", "У Training Workspace -> Trained Models вибери модель, натисни Export selected model, отримаєш portable bundle. На іншому ПК натисни Import model bundle — модель одразу стане готовою для backtest/live."),
            ("Де дивитися результати перевірки?", "Швидкий результат дивись у вкладці Backtest, порівняння наборів — у Leaderboard, якість по компонентах — у Model Health, часову структуру — у HUD, а покрокові технічні деталі — у Log."),
            ("Який порядок live-перевірки найбезпечніший?", "1. Dry run, 2. короткий Python Backtest, 3. короткий MT5 Backtest, 4. live на одному символі, 5. малий ризик, 6. лише потім масштабування на інші символи або нові layer-и."),
        ]
        for index, (question, answer) in enumerate(faq_items):
            self._build_info_question_item(container, question, answer, open_default=index == 0)
    def _build_info_menus_tab(self, parent: ttk.Frame) -> None:
        container = self._build_scrollable_panel(parent, inner_style="Root.TFrame")
        ttk.Label(container, text="Внутрішні меню", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Використовуй ці внутрішні меню і швидкі переходи, щоб швидше рухатись по програмі.",
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).pack(anchor="w", pady=(4, 12))

        quick_nav = ttk.Frame(container, style="Card.TFrame", padding=12)
        quick_nav.pack(fill="x", pady=(0, 12))
        ttk.Label(quick_nav, text="Швидка навігація", style="CardSubHeading.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        nav_titles = ["Signals", "Controls", "MT5", "Scanner", "Scalper", "HUD", "Model Health", "Positions", "Backtest", "Leaderboard", "Researcher", "Training", "Auto Trainer", "Layers", "Log"]
        for idx, title in enumerate(nav_titles, start=1):
            column = (idx - 1) % 4
            row = 1 + (idx - 1) // 4
            ttk.Button(quick_nav, text=title, style="Neutral.TButton", command=lambda value=title: self._focus_main_tab(value)).grid(row=row, column=column, sticky="ew", padx=(0, 8), pady=(8, 0))
            quick_nav.grid_columnconfigure(column, weight=1)

        menus_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        menus_card.pack(fill="x", pady=(0, 12))
        ttk.Label(menus_card, text="Верхнє меню", style="CardSubHeading.TLabel").pack(anchor="w")
        ttk.Label(
            menus_card,
            text="У програмі тепер є верхнє меню:\n\n"
            "Програма\n"
            "- Відкрити довідку\n"
            "- Відкрити файл довідки\n"
            "- Вихід\n\n"
            "Навігація\n"
            "- швидкий перехід по всіх головних вкладках\n\n"
            "Дії\n"
            "- Запустити Python backtest\n"
            "- Запустити MT5 backtest\n"
            "- Запустити live\n"
            "- Зупинити live\n"
            "- Оновити натреновані моделі\n"
            "- Оновити лідерборд\n\n"
            "Довідка\n"
            "- швидкий перехід до ключових секцій довідки",
            style="CardBody.TLabel",
            wraplength=920,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

        areas_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        areas_card.pack(fill="x")
        ttk.Label(areas_card, text="Для чого потрібна кожна головна зона", style="CardSubHeading.TLabel").pack(anchor="w")
        ttk.Label(
            areas_card,
            text="Signals — live сигнали і дії\n"
            "Controls — головні параметри AI-стеку, ризику, live і winrate-фільтрів\n"
            "MT5 — підключення до терміналу і стан рахунку\n"
            "Scanner — рейтинг символів і ручний вибір символів\n"
            "Scalper — окремий AI Scalper Workspace зі spread/session/RL constraints\n"
            "HUD — багатотаймфреймовий вигляд моделей\n"
            "Model Health — діагностика компонентів\n"
            "Positions — поточні відкриті позиції й ордери\n"
            "Backtest — останні результати Python/MT5 backtest\n"
            "Leaderboard — порівняння експериментальних запусків\n"
            "Researcher — AI Research Supervisor: збір доказів, гіпотези, test plan і context для Codex\n"
            "Training — навчання і керування dedicated stack-моделями\n"
            "Layers — архітектура, stack family, сценарії і layer-и\n"
            "Log — технічний runtime-лог",
            style="CardBody.TLabel",
            wraplength=920,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
    def _load_guide_text(self) -> str:
        if self.guide_path.exists():
            return self.guide_path.read_text(encoding="utf-8")
        return (
            "Guide file not found.\n\n"
            f"Expected path:\n{self.guide_path}"
        )
    def _open_guide_file(self) -> None:
        try:
            os.startfile(str(self.guide_path))
        except Exception as exc:
            messagebox.showerror("Guide", f"Cannot open guide file:\n{exc}")
