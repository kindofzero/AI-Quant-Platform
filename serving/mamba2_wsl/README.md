# Mamba-2 WSL Bridge

This is an autonomous local bridge between the Windows trading GUI and a Linux
WSL2 environment where `mamba-ssm` can run on CUDA.

Default state: disabled in `config.json`.

Manual start from Windows PowerShell:

```powershell
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/d/MT5_robot/017_CatBoost && source ~/.venvs/mamba2_bot/bin/activate && PYTHONPATH=$PWD python -m serving.mamba2_wsl.server --host 127.0.0.1 --port 8765"
```

Health check:

```powershell
python - <<'PY'
from serving.mamba2_wsl.client import Mamba2BridgeClient
print(Mamba2BridgeClient(workspace='D:/MT5_robot/017_CatBoost').health())
PY
```

Trading sidecar:

- `POST /train_trading` trains a real Mamba-2 BUY/HOLD/SELL classifier from a CSV.
- `POST /load_trading` loads the exported `.pt` artifact.
- `POST /predict_trading` returns sell/hold/buy probabilities for a CSV.

The bridge is still safe by default. It only affects Python backtest/live when:

1. `experimental_foundation_runtime = mamba2_ssd_wsl`
2. `wsl_mamba2_bridge_enabled = true`
3. a trained `*_mamba2_ssd_wsl.pt` artifact exists
4. `wsl_mamba2_blend_weight > 0`

With `wsl_mamba2_blend_weight = 0`, the sidecar can train and be inspected
without changing trading decisions.
