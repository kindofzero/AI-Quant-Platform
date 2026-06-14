# Mamba2 Bridge Evidence

Verify Mamba2 WSL sidecar usage for `{symbol}` `{timeframe}`.

Required evidence:
- WSL distro and process status
- sidecar logs and audit jsonl
- produced Mamba2 artifacts/embeddings
- blend weight and freeze policy
- fallback flags
- Python/MT5 sidecar parity policy

Verdict:
- `real_mamba2`: sidecar evidence and artifacts exist
- `fallback`: training/backtest completed but sidecar was not actually used
- `broken`: sidecar requested but failed or artifacts missing

Never label a model as Mamba2-enhanced without audit evidence.
