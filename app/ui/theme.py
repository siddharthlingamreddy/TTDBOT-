"""Tirumala-inspired modern color palette and typography tokens."""

from __future__ import annotations

# (light_hex, dark_hex) pairs supported natively by CustomTkinter
COLORS = {
    # Surfaces
    "bg_app": ("#F6F3EE", "#141112"),
    "bg_sidebar": ("#5B1419", "#240B0E"),
    "bg_card": ("#FFFFFF", "#1F1B1C"),
    "bg_card_alt": ("#FAF7F2", "#282224"),
    "bg_hero": ("#6E1A20", "#380E12"),
    "bg_hero_tile": ("#521116", "#23080A"),
    "bg_input": ("#FFFFFF", "#2A2426"),
    "border": ("#E5DDD0", "#3B3234"),
    "border_strong": ("#D4C6B0", "#4E4144"),

    # Brand Accents (Temple Maroon + Sacred Gold)
    "primary": ("#7A1E24", "#A4333B"),
    "primary_hover": ("#61161B", "#BE3F48"),
    "gold": ("#C8922B", "#E0AC48"),
    "gold_hover": ("#B07D1E", "#EFC062"),
    "gold_soft_bg": ("#FDF4E1", "#332712"),
    "gold_soft_text": ("#8A5A00", "#F0C56A"),

    # Text
    "text_main": ("#211A1B", "#F3EDE8"),
    "text_muted": ("#64595A", "#B5A9A5"),
    "text_subtle": ("#857878", "#8F837F"),
    "text_on_dark": ("#FFFFFF", "#FFFFFF"),
    "text_on_maroon": ("#F7E9D6", "#F7E9D6"),
    "text_on_gold": ("#241600", "#241600"),

    # Sidebar items
    "nav_hover": ("#722026", "#3A1318"),
    "nav_active": ("#8A282E", "#4F1A20"),

    # Semantic Status
    "success_bg": ("#E7F6EE", "#132D20"),
    "success_text": ("#15663E", "#6CE0A3"),
    "success_bar": ("#1E824C", "#39B977"),

    "warning_bg": ("#FFF4E0", "#34240B"),
    "warning_text": ("#9A5600", "#F6BC5C"),

    "info_bg": ("#EAF2FA", "#142436"),
    "info_text": ("#1E4F7D", "#7DB8F0"),

    "danger_bg": ("#FDECEC", "#3A1517"),
    "danger_text": ("#A6211A", "#F58982"),

    "neutral_bg": ("#F0EBE2", "#2C2628"),
    "neutral_text": ("#574E4E", "#CEC4C0"),
}

FONT_FAMILY = "Segoe UI"


def font(size: int = 13, weight: str = "normal") -> tuple[str, int, str]:
    """Return a clean Windows Segoe UI font tuple."""
    return (FONT_FAMILY, size, weight)
