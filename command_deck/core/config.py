"""Command configuration, validation, migration, and persistent storage."""

from __future__ import annotations

import json
import tempfile
import tomllib
from pathlib import Path

import tomli_w

from command_deck.core.theme import THEME_TABLE, validate_colors
from command_deck.core.variables import validate_variables

LAYOUT_TABLE = "__layout__"
PREVIEW_WIDGET_IDS = ("description", "command")
DEFAULT_LAYOUT = {
    "banner_height": 16,
    "animation_columns": 32,
    "animation_rotation_seconds": 60,
    "workspace_shell_percent": 70,
    "workspace_browser_percent": 50,
    "browser_padding_x": 0,
    "browser_padding_y": 0,
    "preview_padding_x": 1,
    "preview_padding_y": 0,
    "preview_widgets": list(PREVIEW_WIDGET_IDS),
}


def validate_layout(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{LAYOUT_TABLE} must be a table")
    for key, padding in value.items():
        if key == "preview_widgets":
            if not isinstance(padding, list) or not all(
                isinstance(widget, str) for widget in padding
            ):
                raise ValueError("preview_widgets must be a list of widget IDs")
            if len(padding) != len(set(padding)):
                raise ValueError("preview_widgets cannot contain duplicates")
            unknown = set(padding) - set(PREVIEW_WIDGET_IDS)
            if unknown:
                raise ValueError(f"Unknown preview widget IDs: {sorted(unknown)!r}")
            continue
        if key not in DEFAULT_LAYOUT:
            raise ValueError(f"Unknown layout setting: {key!r}")
        minimum, maximum = {
            "banner_height": (8, 20),
            "animation_columns": (16, 80),
            "animation_rotation_seconds": (5, 600),
            "workspace_shell_percent": (20, 70),
            "workspace_browser_percent": (20, 70),
        }.get(key, (0, 3 if key.endswith("_x") else 1))
        if type(padding) is not int or not minimum <= padding <= maximum:
            raise ValueError(f"{key} must be an integer from {minimum} to {maximum}")
    return dict(value)


def load_layout() -> dict[str, object]:
    try:
        data = (
            tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if CONFIG_PATH.exists()
            else {}
        )
        return DEFAULT_LAYOUT | validate_layout(data.get(LAYOUT_TABLE, {}))
    except (OSError, ValueError) as error:
        raise RuntimeError(
            f"Could not read layout from {CONFIG_PATH}: {error}"
        ) from error


CONFIG_VERSION = "# command-deck-schema: 2"
SEED_CONFIG_PATH = Path(__file__).resolve().parents[2] / "command_lists.toml"
CONFIG_PATH = SEED_CONFIG_PATH
DEFAULT_LISTS = {
    "Development": {
        "Foundry Cost Report": {
            "description": "Generate the Azure AI Foundry cost report.",
            "commands": [
                "source /Users/bidoof/Documents/Development/HelperScripts/azure/venv/bin/activate && python3 /Users/bidoof/Documents/Development/HelperScripts/azure/foundry_cost_report.py"
            ],
            "starting_path": "",
        }
    }
}

last_config_mtime = CONFIG_PATH.stat().st_mtime_ns if CONFIG_PATH.exists() else None


def load_theme() -> dict[str, str]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return validate_colors(data.get(THEME_TABLE, {}))
    except (OSError, ValueError) as error:
        raise RuntimeError(
            f"Could not read theme from {CONFIG_PATH}: {error}"
        ) from error


def save_theme(colors: object, *, layout: object = None) -> None:
    overrides = validate_colors(colors)
    spacing = validate_layout(layout) if layout is not None else None
    categories = load_lists()
    saved_layout = load_layout() if spacing is None else DEFAULT_LAYOUT | spacing
    layout_overrides = {
        key: value
        for key, value in saved_layout.items()
        if value != DEFAULT_LAYOUT[key]
    }
    _write_config(
        {
            THEME_TABLE: overrides,
            **({LAYOUT_TABLE: layout_overrides} if layout_overrides else {}),
            **categories,
        }
    )


def save_lists(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    if THEME_TABLE in categories or LAYOUT_TABLE in categories:
        raise ValueError(
            "__theme__ and __layout__ are reserved for appearance settings, not categories"
        )
    normalized = normalize_categories(categories)
    if CONFIG_PATH.exists():
        existing = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if THEME_TABLE in existing:
            normalized = {
                THEME_TABLE: validate_colors(existing[THEME_TABLE]),
                **normalized,
            }
        if LAYOUT_TABLE in existing:
            normalized = {
                LAYOUT_TABLE: validate_layout(existing[LAYOUT_TABLE]),
                **normalized,
            }
    _write_config(normalized)


def save_variable_values(category, title, values):
    categories = load_lists()
    details = categories[category][title]
    from command_deck.core.variables import resolve_variables

    resolve_variables(details, values)
    for name, value in values.items():
        details["variables"][name]["value"] = value
    save_lists(categories)


def _write_config(data: dict) -> None:
    global last_config_mtime
    contents = f"{CONFIG_VERSION}\n\n" + tomli_w.dumps(data)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=CONFIG_PATH.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(contents)
        temporary_path.replace(CONFIG_PATH)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    last_config_mtime = CONFIG_PATH.stat().st_mtime_ns


def normalize_categories(data: object) -> dict[str, dict[str, dict[str, object]]]:
    if not isinstance(data, dict):
        raise ValueError("expected an object containing categories")

    data = dict(data)
    if THEME_TABLE in data:
        validate_colors(data.pop(THEME_TABLE))
    if LAYOUT_TABLE in data:
        validate_layout(data.pop(LAYOUT_TABLE))

    if data and all(
        isinstance(commands, list)
        and all(isinstance(command, str) for command in commands)
        for commands in data.values()
    ):
        data = {
            "Development": {
                name: {"description": "", "commands": commands}
                for name, commands in data.items()
            }
        }

    if not isinstance(data, dict):
        raise ValueError("expected categories to be an object")

    categories: dict[str, dict[str, dict[str, object]]] = {}
    for category, entries in data.items():
        if (
            not isinstance(category, str)
            or not category.strip()
            or not isinstance(entries, dict)
        ):
            raise ValueError(
                "each category must have a name and contain a command object"
            )
        categories[category] = {}
        for title, details in entries.items():
            if (
                not isinstance(title, str)
                or not title.strip()
                or not isinstance(details, dict)
            ):
                raise ValueError(f"commands in {category!r} must be named objects")
            description = details.get("description", "")
            starting_path = details.get("starting_path", "")
            commands = details.get("commands")
            confirm_before_run = details.get("confirm_before_run", False)
            status_popup = details.get("status_popup", False)
            if (
                not isinstance(description, str)
                or not isinstance(starting_path, str)
                or not isinstance(commands, list)
                or any(
                    not isinstance(command, str) or not command.strip()
                    for command in commands
                )
                or not isinstance(confirm_before_run, bool)
                or not isinstance(status_popup, bool)
            ):
                raise ValueError(
                    f"{title!r} needs text description and starting path, a commands list, and boolean launch settings"
                )
            validate_variables(details)
            if "\x00" in starting_path:
                raise ValueError(f"{title!r} starting path cannot contain a null byte")
            if "\n" in starting_path or "\r" in starting_path:
                raise ValueError(f"{title!r} starting path must be a single-line path")
            categories[category][title] = {
                **details,
                "description": description,
                "starting_path": starting_path,
                "commands": commands,
                "confirm_before_run": confirm_before_run,
                "status_popup": status_popup,
            }
            categories[category][title].pop("new_window", None)
            categories[category][title].pop("popup_success_text", None)
            categories[category][title].pop("popup_close_on_success", None)
    return categories


def load_lists() -> dict[str, dict[str, dict[str, object]]]:
    if not CONFIG_PATH.exists():
        legacy_path = CONFIG_PATH.with_suffix(".json")
        source = legacy_path if legacy_path.exists() else SEED_CONFIG_PATH
        if source.exists():
            try:
                contents = source.read_text(encoding="utf-8")
                raw_data = (
                    json.loads(contents)
                    if source == legacy_path
                    else tomllib.loads(contents)
                )
                categories = normalize_categories(raw_data)
                save_lists(categories)
                if THEME_TABLE in raw_data or LAYOUT_TABLE in raw_data:
                    save_theme(
                        raw_data.get(THEME_TABLE, {}),
                        layout=raw_data.get(LAYOUT_TABLE, {}),
                    )
            except (OSError, ValueError) as error:
                raise RuntimeError(
                    f"Could not migrate or seed {source}: {error}"
                ) from error
            return categories
        categories = normalize_categories(
            {
                category: {
                    title: {
                        "description": details["description"],
                        "starting_path": details.get("starting_path", ""),
                        "commands": details["commands"].copy(),
                    }
                    for title, details in entries.items()
                }
                for category, entries in DEFAULT_LISTS.items()
            }
        )
        save_lists(categories)
        return categories

    try:
        contents = CONFIG_PATH.read_text(encoding="utf-8")
        raw_data = tomllib.loads(contents)
        data = normalize_categories(raw_data)
        needs_upgrade = CONFIG_VERSION not in contents.splitlines()[:2]
        command_data = {
            key: value
            for key, value in raw_data.items()
            if key not in (THEME_TABLE, LAYOUT_TABLE)
        }
        if data != command_data or needs_upgrade:
            save_lists(data)
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Could not read {CONFIG_PATH}: {error}") from error

    return data
