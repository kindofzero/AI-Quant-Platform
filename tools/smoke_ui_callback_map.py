from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ui import (  # noqa: E402
    BacktestController,
    ComputeDeviceController,
    DiagnosticsController,
    InfoController,
    LayerHelpController,
    LayersPanelController,
    LazyTabController,
    LeaderboardController,
    LiveController,
    MainLayoutController,
    Mt5Controller,
    ProcessStatusController,
    ResearchSupervisorController,
    ScalperController,
    SequenceRuntimeController,
    SessionStateController,
    SettingsScenarioController,
    StartupController,
    SymbolScannerController,
    TaskMonitorController,
    TradingGUI,
    TrainingController,
    UiCommonController,
    UiStyleController,
    WidgetHelpersController,
    WindowController,
)


class FakeGui:
    pass


CONTROLLER_CLASSES = {
    "backtest_controller": BacktestController,
    "common_controller": UiCommonController,
    "compute_device_controller": ComputeDeviceController,
    "diagnostics_controller": DiagnosticsController,
    "info_controller": InfoController,
    "layer_help_controller": LayerHelpController,
    "layers_panel_controller": LayersPanelController,
    "lazy_tab_controller": LazyTabController,
    "leaderboard_controller": LeaderboardController,
    "live_controller": LiveController,
    "main_layout_controller": MainLayoutController,
    "mt5_controller": Mt5Controller,
    "process_status_controller": ProcessStatusController,
    "research_supervisor_controller": ResearchSupervisorController,
    "scalper_controller": ScalperController,
    "sequence_runtime_controller": SequenceRuntimeController,
    "session_state_controller": SessionStateController,
    "settings_scenario_controller": SettingsScenarioController,
    "startup_controller": StartupController,
    "style_controller": UiStyleController,
    "symbol_scanner_controller": SymbolScannerController,
    "task_monitor_controller": TaskMonitorController,
    "training_controller": TrainingController,
    "widget_helpers_controller": WidgetHelpersController,
    "window_controller": WindowController,
}


def main() -> None:
    gui = FakeGui()
    for attr_name, controller_class in CONTROLLER_CLASSES.items():
        setattr(gui, attr_name, controller_class(gui))
    missing_targets = sorted(set(TradingGUI._CONTROLLER_METHOD_MAP.values()) - set(CONTROLLER_CLASSES))
    assert not missing_targets, f"Unregistered controller targets: {missing_targets}"
    missing_methods: list[str] = []
    non_callable_methods: list[str] = []
    for method_name, controller_attr in sorted(TradingGUI._CONTROLLER_METHOD_MAP.items()):
        controller = getattr(gui, controller_attr, None)
        if controller is None:
            missing_methods.append(f"{method_name}->{controller_attr}:missing_controller")
            continue
        try:
            bound = TradingGUI._controller_class_attribute(controller, method_name)
        except AttributeError:
            missing_methods.append(f"{method_name}->{controller_attr}")
            continue
        if not callable(bound):
            non_callable_methods.append(f"{method_name}->{controller_attr}:{type(bound).__name__}")
    assert not missing_methods, "Missing mapped controller methods:\n" + "\n".join(missing_methods[:80])
    assert not non_callable_methods, "Mapped controller attributes are not callable:\n" + "\n".join(non_callable_methods[:80])
    print(f"ui callback map smoke tests: ok | mapped_methods={len(TradingGUI._CONTROLLER_METHOD_MAP)}")


if __name__ == "__main__":
    main()
