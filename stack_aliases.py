from __future__ import annotations

MAMBA_STYLE_FAMILY = "mamba_style"
LEGACY_MAMBA_STYLE_FAMILY = "mamba_style"
MAMBA_STYLE_SETTINGS_KEY = "mamba_style_settings"
LEGACY_MAMBA_STYLE_SETTINGS_KEY = f"{LEGACY_MAMBA_STYLE_FAMILY}_settings"

STACK_FAMILY_ALIASES = {
    LEGACY_MAMBA_STYLE_FAMILY: MAMBA_STYLE_FAMILY,
}

STACK_FAMILY_CHOICES = (
    "current",
    "next_gen",
    MAMBA_STYLE_FAMILY,
    "xlstm_chronos_lab",
    "mamba2_ssd_lab",
    "mamba3_lab",
)

ADVANCED_STACK_FAMILIES = {
    "next_gen",
    MAMBA_STYLE_FAMILY,
    "xlstm_chronos_lab",
    "mamba2_ssd_lab",
    "mamba3_lab",
}


def canonical_stack_family(stack_family: str | None, *, default: str = "current") -> str:
    family = str(stack_family or default or "current").strip().lower()
    family = STACK_FAMILY_ALIASES.get(family, family)
    return family if family in STACK_FAMILY_CHOICES else default


def stack_family_storage_name(stack_family: str | None) -> str:
    family = canonical_stack_family(stack_family)
    return family


def is_mamba_style_family(stack_family: str | None) -> bool:
    return canonical_stack_family(stack_family) == MAMBA_STYLE_FAMILY


def is_advanced_stack_family(stack_family: str | None) -> bool:
    return canonical_stack_family(stack_family) in ADVANCED_STACK_FAMILIES


def display_stack_family_name(stack_family: str | None) -> str:
    family = canonical_stack_family(stack_family)
    if family == "next_gen":
        return "Next Gen"
    if family == MAMBA_STYLE_FAMILY:
        return "Mamba Style"
    if family == "xlstm_chronos_lab":
        return "xLSTM + Chronos Lab"
    if family == "mamba2_ssd_lab":
        return "Mamba-2 SSD Lab"
    if family == "mamba3_lab":
        return "Mamba-3 Lab"
    return "Current"
