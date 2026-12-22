"""TTDBOT 2.0 Design System — Dark-first obsidian + refined temple gold, crisp warm light theme."""

from __future__ import annotations

# (light_hex, dark_hex) pairs supported natively by CustomTkinter
COLORS = {
    # Surfaces
    "bg_app": ("#F5F3EF", "#0D0D10"),
    "bg_sidebar": ("#1C1315", "#131318"),
    "bg_card": ("#FFFFFF", "#18181E"),
    "bg_card_alt": ("#F8F6F2", "#1F1F27"),
    "bg_hero": ("#2B1418", "#1C1418"),
    "bg_hero_tile": ("#1A0B0E", "#110D10"),
    "bg_input": ("#FFFFFF", "#21212A"),
    "border": ("#E5E0D8", "#2B2B36"),
    "border_strong": ("#CFC7BA", "#3B3B4A"),

    # Brand Accents (Refined Crimson + Temple Gold)
    "primary": ("#8A2430", "#B53846"),
    "primary_hover": ("#6E1B25", "#CA4655"),
    "gold": ("#C9973A", "#E3B24E"),
    "gold_hover": ("#B2832D", "#F0C364"),
    "gold_soft_bg": ("#FBF2DF", "#2E2411"),
    "gold_soft_text": ("#7C5300", "#F3C96F"),

    # Text
    "text_main": ("#1A1718", "#F2EFEA"),
    "text_muted": ("#5B5456", "#AEA8A6"),
    "text_subtle": ("#787072", "#858086"),
    "text_on_dark": ("#FFFFFF", "#FFFFFF"),
    "text_on_maroon": ("#EADFD3", "#DDD4CA"),
    "text_on_gold": ("#1D1300", "#1D1300"),

    # Sidebar items
    "nav_hover": ("#2D1F22", "#22222B"),
    "nav_active": ("#402026", "#2E1C22"),

    # Semantic Status
    "success_bg": ("#E7F6EE", "#10281D"),
    "success_text": ("#145F39", "#69E0A2"),
    "success_bar": ("#1F8A52", "#35C078"),

    "warning_bg": ("#FEF3DC", "#2F220B"),
    "warning_text": ("#874F00", "#F6C162"),

    "info_bg": ("#EAF2FC", "#122336"),
    "info_text": ("#1B4E80", "#82BCFA"),

    "danger_bg": ("#FDECEA", "#351518"),
    "danger_text": ("#9E2019", "#F58B84"),

    "neutral_bg": ("#EFECE6", "#25252F"),
    "neutral_text": ("#4E484A", "#CBC7CE"),
}

FONT_FAMILY = "Segoe UI"


def font(size: int = 13, weight: str = "normal") -> tuple[str, int, str]:
    """Return a clean Windows Segoe UI font tuple."""
    return (FONT_FAMILY, size, weight)
