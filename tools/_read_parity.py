
import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import json
from pathlib import Path

files = sorted(
    Path("outputs/parity").glob("python_backtest*XAUEUR*.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True,
)
for f in files[:5]:
    d = json.loads(f.read_text("utf-8"))
    s = d.get("stats", {})
    params = d.get("parameters", {})
    dep = 500.0
    try:
        dep = float(params.get("risk_per_trade") or 0) or 500.0
    except Exception:
        pass
    # actual initial deposit from backtest params
    init_dep = float(d.get("initial_deposit") or 500.0)

    trades       = s.get("trades", 0)
    win_rate     = float(s.get("win_rate") or 0)
    net_pnl      = float(s.get("net_pnl") or 0)
    max_dd       = float(s.get("max_drawdown") or 0)
    pf           = float(s.get("profit_factor") or 0)
    profit_pct   = net_pnl / init_dep if init_dep else 0

    print(f"=== {f.name} ===")
    print(f"  trades       = {trades}")
    print(f"  win_rate     = {win_rate:.4f}  ({win_rate*100:.1f}%)")
    print(f"  net_pnl      = {net_pnl:.2f}")
    print(f"  profit_pct   = {profit_pct*100:.1f}%")
    print(f"  max_drawdown = {max_dd:.4f}  ({max_dd*100:.1f}%)")
    print(f"  profit_factor= {pf:.3f}")
    print(f"  init_deposit = {init_dep}")
    print()
