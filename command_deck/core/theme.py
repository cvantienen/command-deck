"""Reusable color palettes; transparent surfaces use Textual's ``auto`` background."""

from __future__ import annotations

import re
from collections.abc import Mapping

from textual.theme import Theme

THEME_TABLE = "__theme__"
DEFAULT_COLORS = {
    "background": "#10141c",
    "text": "#e4e4e4",
    "primary": "#96cbd6",
    "secondary": "#c6a0d8",
    "accent": "#bdacdc",
    "success": "#afd1b5",
    "error": "#dfa9ad",
    "warning": "#ddbc98",
    "muted": "#a4b0c0",
    "banner_background": "#090910",
    "toolbar_background": "#111019",
    "selection_background": "#17313a",
    "selection_text": "#ffffff",
    "hover_background": "#111d24",
    "button_background": "#080808",
    "button_focus_background": "#26313a",
    "main_actions_background": "#10131b",
    "utility_actions_background": "#17131d",
    "actions_background": "#08080c",
    "shortcut_background": "#131018",
    "shortcut_focus_background": "#1c1723",
    "status_text": "#b59a48",
    "dialog_background": "#131016",
    "small_dialog_background": "#16130e",
    "small_dialog_border": "#ddb976",
    "new_button": "#9acfc6",
    "edit_button": "#acb7df",
    "category_button": "#9cc2df",
    "history_button": "#d4c89b",
    "preview_text": "#c6d7c8",
    "browser_background": "#10141c",
    "preview_background": "#10141c",
    "terminal_background": "#10141c",
    "terminal_text": "#e4e4e4",
    "status_background": "#111019",
    "browser_border": "#96cbd6",
    "preview_border": "#c6a0d8",
    "terminal_border": "#9acfc6",
    "terminal_focus_border": "#ddbc98",
    "editor_border": "#96cbd6",
}


def validate_colors(value: object) -> dict[str, str]:
    """Validate overrides without allowing arbitrary stylesheet injection."""
    if not isinstance(value, Mapping):
        raise ValueError(f"{THEME_TABLE} must be a table of colors")
    colors = {}
    for name, color in value.items():
        if name not in DEFAULT_COLORS:
            raise ValueError(f"Unknown theme color: {name!r}")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ValueError(f"Theme color {name!r} must be a #RRGGBB value")
        colors[name] = color.lower()
    return colors


def palette(overrides: object = None) -> dict[str, str]:
    return DEFAULT_COLORS | validate_colors({} if overrides is None else overrides)


def textual_theme(colors: dict[str, str], name: str = "command-deck") -> Theme:
    """Build a theme usable by any Textual app with deck-* CSS variables."""
    return Theme(
        name=name,
        primary=colors["primary"],
        secondary=colors["secondary"],
        accent=colors["accent"],
        foreground=colors["text"],
        background=colors["background"],
        surface=colors["dialog_background"],
        panel=colors["toolbar_background"],
        success=colors["success"],
        error=colors["error"],
        warning=colors["warning"],
        variables={
            "deck-" + key.replace("_", "-"): value for key, value in colors.items()
        },
    )
