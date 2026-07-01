#!/bin/bash
PY=~/.venvs/mamba2_bot/bin/python
echo "=== mamba_ssm version ==="
$PY -c "import mamba_ssm; print(getattr(mamba_ssm,'__version__','?'))" 2>&1 | head -2
echo "=== Mamba2 class? ==="
$PY -c "from mamba_ssm import Mamba2; print('Mamba2 OK')" 2>&1 | head -3
echo "=== Mamba3 class? (feasibility gate) ==="
$PY -c "from mamba_ssm import Mamba3; print('Mamba3 OK')" 2>&1 | head -3
$PY -c "import mamba_ssm.modules.mamba3" 2>&1 | head -2
echo "=== what IS exported by mamba_ssm ==="
$PY -c "import mamba_ssm; print([x for x in dir(mamba_ssm) if not x.startswith(chr(95))])" 2>&1 | head -3