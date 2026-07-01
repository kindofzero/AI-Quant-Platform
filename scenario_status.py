# -*- coding: utf-8 -*-
"""
scenario_status.py -- Single source of truth for scenario implementation status.

Many stack scenarios advertise a technology (RL/SAC/PPO/TD3, DreamerV3, MuZero,
TimesNet, Time-MoE, TiRex, Chronos2/ChronosX, MIMO, multi-agent, news-sentiment)
that has NO real implementation wired into the pipeline -- they resolve to the
same underlying model + feature set as a generic stack family. Exposing them in
the UI creates a false impression of strategy diversification.

This module marks those scenarios as EXPERIMENTAL so the UI can hide them, while
the core registry (layer_presets.get_stack_scenarios / stack_scenario_map) keeps
ALL keys intact -- so existing configs and saved backtests still resolve.

FULLY REVERSIBLE: set the environment variable SHOW_EXPERIMENTAL_SCENARIOS=1
(or 'true'/'yes') to reveal every scenario again. No code changes needed.

Audited 2026-06-25. Edit DECORATIVE_SCENARIOS to change the visible set.
"""
from __future__ import annotations

import os
from typing import Iterable, List

# Keys hidden from the UI picker by default (advertised tech not implemented).
DECORATIVE_SCENARIOS = {
    "antigravity_quantum_multi_agent",
    "chronos2_balanced",
    "chronos2_btc_lab",
    "chronos2_research",
    "chronos2_safe",
    "chronos2_scalper_context",
    "chronosx_covariate_lab",
    "dreamerv3_world_model_lab",
    "mamba2_ssd_multi_agent",
    "mamba2_ssd_state_space_rl",
    "mamba2_ssd_world_models",
    "mimo_gold_trend_balanced",
    "mimo_mamba3_frontier_research",
    "mimo_mamba3_quality_production",
    "mimo_mamba3_ssm_linux",
    "mimo_precision_balanced_80",
    "mimo_renaissance_mamba1",
    "mimo_xlstm_chronos_balanced",
    "mimo_xlstm_chronos_safe",
    "muzero_roadmap_lab",
    "news_sentiment_alpha",
    "rl_dreamerv3_rllib_lab",
    "rl_ppo_sb3_lab",
    "rl_sac_sb3_lab",
    "rl_td3_sb3_lab",
    "timemoe_scale_lab",
    "timesnet_market_ai_lab",
    "tirex_xlstm_lab",
}

# Short rationale by category (for tooltips / docs).
DECORATIVE_REASONS = {
    "rl": "Reinforcement-learning label (SAC/PPO/TD3/DreamerV3): no RL env/reward/policy in pipeline.",
    "world_model": "World-model/MuZero label: no world model or planning/MCTS implemented.",
    "multi_agent": "Multi-agent label: no multi-agent system implemented.",
    "chronos": "Chronos2/ChronosX foundation model not integrated as live inference.",
    "foundation": "Foundation model (Time-MoE/TiRex/TimesNet) not integrated as a distinct head.",
    "mimo": "MIMO label maps to the same Mamba/xLSTM stack; no distinct MIMO architecture.",
    "news": "News-sentiment label: no news/sentiment feed integrated.",
}


def _truthy(val: str) -> bool:
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def show_experimental_scenarios() -> bool:
    """Reversible toggle. Default False (hide). Env SHOW_EXPERIMENTAL_SCENARIOS=1 reveals all."""
    return _truthy(os.environ.get("SHOW_EXPERIMENTAL_SCENARIOS", ""))


def is_experimental_scenario(key: str) -> bool:
    return str(key) in DECORATIVE_SCENARIOS


def scenario_status(key: str) -> str:
    return "experimental" if is_experimental_scenario(key) else "implemented"


def filter_visible(scenarios: Iterable, *, keep_keys: Iterable[str] = ()) -> List:
    """Filter an iterable of StackScenario-like objects (with a .key attribute).

    Hides experimental scenarios unless SHOW_EXPERIMENTAL_SCENARIOS is set.
    Always keeps any key in keep_keys (e.g. the currently-selected scenario) so
    the UI never loses the active selection.
    """
    if show_experimental_scenarios():
        return list(scenarios)
    keep = set(str(k) for k in keep_keys)
    out = []
    for s in scenarios:
        key = getattr(s, "key", s if isinstance(s, str) else "")
        if (not is_experimental_scenario(key)) or (str(key) in keep):
            out.append(s)
    return out
