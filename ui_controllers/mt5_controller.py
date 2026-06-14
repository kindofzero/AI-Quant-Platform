from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any


class Mt5Controller:
    """MT5 connection panel, credentials, and connection worker helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _has_saved_mt5_credentials(self) -> bool:
        try:
            login = int(str(getattr(self.config, "mt5_login", "") or "").strip())
        except ValueError:
            return False
        password = str(getattr(self.config, "mt5_password", "") or "").strip()
        server = str(getattr(self.config, "mt5_server", "") or "").strip()
        terminal_path = str(getattr(self.config, "terminal_path", "") or "").strip()
        return login > 0 and bool(password) and bool(server) and bool(terminal_path)

    def _set_mt5_runtime_state(self, state: str, detail: str | None = None) -> None:
        normalized = (state or "").strip().lower()
        text = (detail or "").strip()
        if normalized == "connected":
            self.mt5_runtime_state_var.set(text or "MT5 Connected")
            self.mt5_runtime_badge.configure(style="Mt5Connected.TLabel")
            return
        if normalized == "reconnecting":
            self.mt5_runtime_state_var.set(text or "MT5 Reconnecting")
            self.mt5_runtime_badge.configure(style="Mt5Reconnecting.TLabel")
            return
        if normalized == "recovered":
            self.mt5_runtime_state_var.set(text or "MT5 Recovered")
            self.mt5_runtime_badge.configure(style="Mt5Recovered.TLabel")
            return
        if normalized == "connecting":
            self.mt5_runtime_state_var.set(text or "MT5 Connecting")
            self.mt5_runtime_badge.configure(style="Mt5Connecting.TLabel")
            return
        if normalized == "error":
            self.mt5_runtime_state_var.set(text or "MT5 Error")
            self.mt5_runtime_badge.configure(style="Mt5Error.TLabel")
            return
        self.mt5_runtime_state_var.set(text or "MT5 Disconnected")
        self.mt5_runtime_badge.configure(style="Mt5Disconnected.TLabel")

    def _build_mt5_panel(self, parent: ttk.Frame) -> None:
        container = self._build_scrollable_panel(parent)
        for column in range(2):
            container.grid_columnconfigure(column, weight=1)

        ttk.Label(container, text="MT5 Connection", style="Heading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            container,
            text="Configure terminal path, server, login and password. Connect, refresh and inspect terminal/account/positions in one place.",
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 12))

        setup = ttk.Frame(container, style="Card.TFrame", padding=12)
        setup.grid(row=2, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        for column in range(4):
            setup.grid_columnconfigure(column, weight=1 if column % 2 == 1 else 0)
        ttk.Label(setup, text="Connection Settings", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(setup, text="Terminal path", style="Body.TLabel").grid(row=1, column=0, sticky="w", pady=(8, 6))
        terminal_entry = ttk.Entry(setup, textvariable=self.mt5_terminal_path_var)
        terminal_entry.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(8, 6))
        self._bind_entry_actions(terminal_entry)
        ttk.Label(setup, text="Tester path", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 6))
        tester_entry = ttk.Entry(setup, textvariable=self.mt5_tester_terminal_path_var)
        tester_entry.grid(row=2, column=1, columnspan=3, sticky="ew", pady=(0, 6))
        self._bind_entry_actions(tester_entry)
        ttk.Label(setup, text="Server", style="Body.TLabel").grid(row=3, column=0, sticky="w", pady=(0, 6))
        server_entry = ttk.Entry(setup, textvariable=self.mt5_server_var)
        server_entry.grid(row=3, column=1, sticky="ew", pady=(0, 6))
        self._bind_entry_actions(server_entry)
        ttk.Label(setup, text="Login", style="Body.TLabel").grid(row=3, column=2, sticky="w", padx=(12, 0), pady=(0, 6))
        login_entry = ttk.Entry(setup, textvariable=self.mt5_login_var)
        login_entry.grid(row=3, column=3, sticky="ew", pady=(0, 6))
        self._bind_entry_actions(login_entry)
        ttk.Label(setup, text="Password", style="Body.TLabel").grid(row=4, column=0, sticky="w", pady=(0, 6))
        password_entry = ttk.Entry(setup, textvariable=self.mt5_password_var, show="*")
        password_entry.grid(row=4, column=1, columnspan=3, sticky="ew", pady=(0, 6))
        self._bind_entry_actions(password_entry)

        actions = ttk.Frame(setup, style="CardInner.TFrame")
        actions.grid(row=5, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        for column in range(4):
            actions.grid_columnconfigure(column, weight=1)
        ttk.Button(actions, text=self._with_icon("✓", "Save credentials"), style="Accent.TButton", command=self._save_mt5_credentials).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Connect", style="Neutral.TButton", command=lambda: self._run_mt5_connection(refresh_only=False, silent=False)).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Refresh", style="Neutral.TButton", command=lambda: self._run_mt5_connection(refresh_only=True, silent=False)).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text=self._with_icon("■", "Disconnect"), style="Danger.TButton", command=self._disconnect_mt5).grid(row=0, column=3, sticky="ew")

        summary = ttk.Frame(container, style="Card.TFrame", padding=12)
        summary.grid(row=2, column=1, sticky="nsew", pady=(0, 10))
        summary.grid_columnconfigure(0, weight=1)
        ttk.Label(summary, text="Status", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(summary, textvariable=self.mt5_connection_status_var, style="CardValue.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Label(summary, textvariable=self.mt5_terminal_summary_var, style="Body.TLabel", wraplength=440, justify="left").grid(row=2, column=0, sticky="w", pady=(10, 0))
        ttk.Label(summary, textvariable=self.mt5_account_summary_var, style="Body.TLabel", wraplength=440, justify="left").grid(row=3, column=0, sticky="w", pady=(10, 0))
        ttk.Label(summary, textvariable=self.mt5_exposure_summary_var, style="Body.TLabel", wraplength=440, justify="left").grid(row=4, column=0, sticky="w", pady=(10, 0))
        ttk.Label(summary, textvariable=self.mt5_symbol_summary_var, style="Body.TLabel", wraplength=440, justify="left").grid(row=5, column=0, sticky="w", pady=(10, 0))

        positions_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        positions_card.grid(row=3, column=0, sticky="nsew", padx=(0, 10))
        positions_card.grid_columnconfigure(0, weight=1)
        positions_card.grid_rowconfigure(1, weight=1)
        ttk.Label(positions_card, text="Open Positions", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        positions_host = ttk.Frame(positions_card, style="Card.TFrame")
        positions_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.mt5_positions_tree = self._build_tree(
            positions_host,
            ["ticket", "symbol", "side", "volume", "open_price", "sl", "tp", "profit"],
            {"ticket": 110, "symbol": 100, "side": 80, "volume": 80, "open_price": 100, "sl": 100, "tp": 100, "profit": 100},
        )

        orders_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        orders_card.grid(row=3, column=1, sticky="nsew")
        orders_card.grid_columnconfigure(0, weight=1)
        orders_card.grid_rowconfigure(1, weight=1)
        ttk.Label(orders_card, text="Pending Orders", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        orders_host = ttk.Frame(orders_card, style="Card.TFrame")
        orders_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.mt5_orders_tree = self._build_tree(
            orders_host,
            ["ticket", "symbol", "type", "volume", "price_open", "sl", "tp", "state"],
            {"ticket": 110, "symbol": 100, "type": 110, "volume": 80, "price_open": 100, "sl": 100, "tp": 100, "state": 110},
        )

        log_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        log_card.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)
        header = ttk.Frame(log_card, style="CardInner.TFrame")
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ttk.Label(header, text="Connection Log", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(
            header,
            text=self._with_icon("⧉", "Copy connection log"),
            style="Neutral.TButton",
            command=lambda: self._copy_text_widget(self.mt5_log_text, all_text=True, label="mt5 log"),
        ).grid(row=0, column=1, sticky="e")
        log_host = ttk.Frame(log_card, style="Card.TFrame")
        log_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.mt5_log_text = tk.Text(
            log_host,
            wrap="word",
            bg="#fffdf9",
            fg="#203040",
            relief="flat",
            font=("Consolas", 10),
            padx=12,
            pady=12,
            height=12,
        )
        mt5_scroll = ttk.Scrollbar(log_host, orient="vertical", command=self.mt5_log_text.yview)
        self.mt5_log_text.configure(yscrollcommand=mt5_scroll.set)
        self.mt5_log_text.pack(side="left", fill="both", expand=True)
        mt5_scroll.pack(side="right", fill="y")
        self._bind_text_actions(self.mt5_log_text, "mt5 log")

    def _auto_connect_mt5(self) -> None:
        if self._is_worker_busy():
            self.root.after(800, self._auto_connect_mt5)
            return
        self._run_mt5_connection(refresh_only=False, silent=True)

    def _save_mt5_credentials(self) -> None:
        try:
            login = int(self.mt5_login_var.get().strip())
        except ValueError:
            messagebox.showerror("MT5 Connection", "Login must be an integer.")
            return
        password = self.mt5_password_var.get().strip()
        server = self.mt5_server_var.get().strip()
        terminal_path = self.mt5_terminal_path_var.get().strip()
        tester_path = self.mt5_tester_terminal_path_var.get().strip()
        if not password or not server or not terminal_path:
            messagebox.showerror("MT5 Connection", "Fill terminal path, server and password.")
            return
        try:
            saved = self.app.update_mt5_connection_settings(
                login=login,
                password=password,
                server=server,
                terminal_path=terminal_path,
                tester_terminal_path=tester_path,
                persist=True,
            )
            self.config.password_file = self.app.config.password_file
            self.config.terminal_path = self.app.config.terminal_path
            self.config.tester_terminal_path = self.app.config.tester_terminal_path
            self.config.mt5_login = self.app.config.mt5_login
            self.config.mt5_password = self.app.config.mt5_password
            self.config.mt5_server = self.app.config.mt5_server
            self._persist_session_settings(show_message=False)
            self._append_mt5_log(
                f"Saved MT5 credentials | login={saved['login']} | server={saved['server']} | terminal={saved['terminal_path']}"
            )
            messagebox.showinfo("MT5 Connection", "MT5 credentials saved.")
        except Exception as exc:
            messagebox.showerror("MT5 Connection", f"Cannot save MT5 credentials:\n{exc}")

    def _run_mt5_connection(self, *, refresh_only: bool, silent: bool) -> None:
        if self._is_worker_busy():
            return
        password = self.mt5_password_var.get().strip()
        server = self.mt5_server_var.get().strip()
        terminal_path = self.mt5_terminal_path_var.get().strip()
        tester_path = self.mt5_tester_terminal_path_var.get().strip()
        search = self.search_var.get().strip() or None
        try:
            login = int(self.mt5_login_var.get().strip())
        except ValueError:
            if not silent:
                messagebox.showerror("MT5 Connection", "Login must be an integer.")
            return
        if not password or not server or not terminal_path:
            if not silent:
                messagebox.showerror("MT5 Connection", "Fill terminal path, server and password.")
            return
        selected_symbols = self._selected_symbols()
        selected_symbol = selected_symbols[0] if selected_symbols else (self.config.symbols[0] if self.config.symbols else "")

        def job() -> None:
            try:
                self.app.update_mt5_connection_settings(
                    login=login,
                    password=password,
                    server=server,
                    terminal_path=terminal_path,
                    tester_terminal_path=tester_path,
                    persist=False,
                )
                snapshot = self.app.get_mt5_connection_snapshot(selected_symbol)
                snapshot["type"] = "mt5_snapshot"
                snapshot["message"] = "MT5 refreshed" if refresh_only else "MT5 connected"
                self.event_queue.put(snapshot)
                self.event_queue.put({"type": "status", "message": snapshot["message"]})
                if silent:
                    self.event_queue.put(
                        {
                            "type": "status",
                            "message": "MT5 connected. Symbol catalog will load after the interface is ready.",
                        }
                    )
                else:
                    self.event_queue.put({"type": "progress", "mode": "mt5_connection", "percent": 70, "message": "Loading symbol catalog", "indeterminate": False})
                    catalog = self.app.get_symbol_catalog(search=search)
                    self.event_queue.put({"type": "symbols", "catalog": catalog})
                    self.event_queue.put({"type": "status", "message": f"Loaded {len(catalog)} symbols"})
            except Exception as exc:
                self.event_queue.put({"type": "error", "message": f"MT5 connection failed: {exc}", "silent": bool(silent)})
            finally:
                self.event_queue.put({"type": "job_done", "mode": "mt5_connection"})

        self._launch_worker(job, mode="mt5_connection")
        self.mode_var.set("MT5 Connect")
        self.status_var.set("Connecting to MT5...")
        self._set_mt5_runtime_state("connecting", "MT5 Connecting")

    def _disconnect_mt5(self) -> None:
        try:
            payload = self.app.disconnect_mt5()
            self._handle_event({"type": "mt5_disconnected", **payload})
        except Exception as exc:
            messagebox.showerror("MT5 Connection", f"Cannot disconnect MT5:\n{exc}")

    def _append_mt5_log(self, message: str) -> None:
        if self.mt5_log_text is None:
            return
        self._append_text_line(self.mt5_log_text, message)
