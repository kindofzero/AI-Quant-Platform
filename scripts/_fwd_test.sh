#!/bin/bash
PY=~/.venvs/mamba2_bot/bin/python
$PY - <<'EOF'
import torch
from mamba_ssm import Mamba2, Mamba3
dev = "cuda" if torch.cuda.is_available() else "cpu"
print("device:", dev, "| gpu:", torch.cuda.get_device_name(0) if dev=="cuda" else "-")
B,L,D = 2, 64, 256
x = torch.randn(B, L, D, device=dev, dtype=torch.float32)
for name, Cls in [("Mamba2", Mamba2), ("Mamba3", Mamba3)]:
    try:
        m = Cls(d_model=D, d_state=64, d_conv=4, expand=2).to(dev)
        with torch.no_grad():
            y = m(x)
        print(f"{name}: forward OK  out={tuple(y.shape)}  params={sum(p.numel() for p in m.parameters()):,}")
    except Exception as e:
        print(f"{name}: FAIL -> {type(e).__name__}: {e}")
EOF