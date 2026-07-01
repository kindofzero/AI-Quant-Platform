#!/bin/bash
echo "=== torch ==="
~/.venvs/mamba2_bot/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available())" 2>&1 | head -3
echo "=== mamba_ssm ==="
~/.venvs/mamba2_bot/bin/python -c "import mamba_ssm; print('mamba_ssm OK')" 2>&1 | head -3
echo "=== causal_conv1d ==="
~/.venvs/mamba2_bot/bin/python -c "import causal_conv1d; print('cc1d OK')" 2>&1 | head -3
echo "=== gpu ==="
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>&1 | head -2
echo "=== mamba3 venv ==="
test -d ~/.venvs/mamba3_bot && echo EXISTS || echo MISSING
echo "=== pip list mamba2 (grep) ==="
~/.venvs/mamba2_bot/bin/pip list 2>/dev/null | grep -iE "torch|mamba|causal|numpy" | head -10