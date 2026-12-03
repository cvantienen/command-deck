"""Command editing, confirmation, history, and theme dialogs for Command Deck."""

from __future__ import annotations

import asyncio
import os
import signal
import sys
import tomllib
import tomli_w
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, Select, Static, TextArea

from command_deck.core import config
from command_deck.shell import history
from command_deck.core.theme import DEFAULT_COLORS, palette
from command_deck.interface.widgets import FormField
from command_deck.core.variables import (
    resolve_variables,
    variable_values,
    validate_variables,
)


class CommandVariables(ModalScreen):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, title, details):
        super().__init__()
        self.command_title = title
        self.details = details
        self.values = variable_values(details)

    def compose(self):
        with Vertical(id="variables-dialog"):
            yield Label(Text(f"Run {self.command_title}"))
            yield Static(
                "Last submitted values are remembered in TOML. Do not enter secrets."
            )
            with VerticalScroll(id="variables-fields"):
                for index, (name, value) in enumerate(self.values.items()):
                    yield Label(
                        Text(self.details["variables"][name].get("label", name))
                    )
                    yield Input(value, id=f"variable-{index}")
            yield Static("", id="variables-error")
            with Horizontal(classes="buttons"):
                yield Button("Continue", variant="success", id="variables-run")
                yield Button("Cancel", id="variables-cancel")

    @on(Button.Pressed)
    def pressed(self, event):
        event.stop()
        if event.button.id == "variables-cancel":
            self.action_cancel()
            return
        values = {
            name: self.query_one(f"#variable-{index}", Input).value
            for index, name in enumerate(self.values)
        }
        try:
            resolve_variables(self.details, values)
        except ValueError as error:
            self.query_one("#variables-error", Static).update(str(error))
            return
        self.dismiss(values)

    def action_cancel(self):
        self.dismiss(None)


class CommandEditor(ModalScreen):
    """Edit an option without changing configuration until Save is pressed."""

    def __init__(self, categories, category="", title=""):
        super().__init__()
        self.categories = categories
        self.original = (category, title)
        self.initial_category = category
        self.details = categories.get(category, {}).get(title, {})

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(
                "✧ Edit command option" if self.details else "✧ New command option"
            )
            available_categories = [
                name for name in self.categories if name != history.POPULAR_CATEGORY
            ]
            yield FormField(
                "Category",
                Select(
                    [(name, name) for name in available_categories],
                    value=self.initial_category
                    or (next(iter(available_categories), Select.BLANK)),
                    prompt="Choose a category",
                    id="category-name",
                    allow_blank=False,
                ),
            )
            yield FormField(
                "Title",
                Input(
                    self.original[1],
                    placeholder="e.g. Start development server",
                    id="command-title",
                ),
            )
            yield FormField(
                "Description",
                Input(
                    self.details.get("description", ""),
                    placeholder="Short description shown in the preview",
                    id="description",
                ),
            )
            yield FormField(
                "Starting path · optional",
                Input(
                    self.details.get("starting_path", ""),
                    placeholder="Blank keeps current directory · /path/to/start/in",
                    id="starting-path",
                ),
            )
            yield Label("Shell commands")
            yield TextArea("\n".join(self.details.get("commands", [])), id="commands")
            yield Checkbox(
                "Confirm before running this command",
                value=self.details.get("confirm_before_run", False),
                id="confirm-before-run",
            )
            yield Checkbox(
                "Run in background · notification and live output, no Terminal",
                value=self.details.get("status_popup", False),
                id="status-popup",
            )
            yield Label(
                "Variables · optional TOML: [ip_address] then label/default/value"
            )
            yield TextArea(
                tomli_w.dumps(self.details.get("variables", {})), id="command-variables"
            )
            yield Static("", id="form-error")
            with Horizontal(classes="buttons"):
                yield Button("Save", variant="success", id="save")
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        if event.button.id == "cancel":
            self.dismiss(None)
            return
        category = self.query_one("#category-name", Select).value
        title = self.query_one("#command-title", Input).value.strip()
        commands = [
            line.strip()
            for line in self.query_one("#commands", TextArea).text.splitlines()
            if line.strip()
        ]
        starting_path = self.query_one("#starting-path", Input).value.strip()
        if "\x00" in starting_path or "\n" in starting_path or "\r" in starting_path:
            self.query_one("#form-error", Static).update(
                "Starting path must be a single-line path."
            )
            return
        if not category or not title or not commands:
            self.query_one("#form-error", Static).update(
                "Category, title, and at least one command are required."
            )
            return
        if (category, title) != self.original and title in self.categories.get(
            category, {}
        ):
            self.query_one("#form-error", Static).update(
                "That command title already exists in this category."
            )
            return
        try:
            variables = tomllib.loads(
                self.query_one("#command-variables", TextArea).text
            )
            validate_variables({"variables": variables, "commands": commands})
        except (ValueError, tomllib.TOMLDecodeError) as error:
            self.query_one("#form-error", Static).update(str(error))
            return
        self.dismiss(
            (
                category,
                title,
                {
                    **({"variables": variables} if variables else {}),
                    "description": self.query_one("#description", Input).value.strip(),
                    "starting_path": starting_path,
                    "commands": commands,
                    "confirm_before_run": self.query_one(
                        "#confirm-before-run", Checkbox
                    ).value,
                    "status_popup": self.query_one("#status-popup", Checkbox).value,
                },
            )
        )


class HistoryViewer(ModalScreen):
    def __init__(self, title, lines):
        super().__init__()
        self.title = title
        self.lines = lines

    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label(Text(self.title))
            yield Static(Text("\n".join(self.lines) or "No terminal history found."))
            with Horizontal(classes="buttons"):
                yield Button("Close", id="close")

    @on(Button.Pressed, "#close")
    def close(self):
        self.dismiss()


class CategoryEditor(ModalScreen):
    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label("✧ New category")
            yield Input(placeholder="Category name", id="category-name")
            with Horizontal(classes="buttons"):
                yield Button("Create", variant="success", id="save")
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        self.dismiss(
            self.query_one(Input).value.strip() if event.button.id == "save" else None
        )


class ConfirmRun(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "cancel", "Cancel")]

    def __init__(self, title, command):
        super().__init__()
        self.command_title = title
        self.command = command

    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label(f"Run {self.command_title}?")
            yield Static(self.command, id="run-confirm-command")
            with Horizontal(classes="buttons"):
                yield Button("Run", variant="success", id="confirm-run")
                yield Button("Cancel", id="cancel-run")

    @on(Button.Pressed)
    def handle_button(self, event):
        event.stop()
        self.dismiss(event.button.id == "confirm-run")

    def action_cancel(self):
        self.dismiss(False)


class CommandStatus(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = []

    SUCCESS_MARKER = b"COMMAND_DECK_SUCCESS"
    FAIL_MARKER = b"COMMAND_DECK_FAIL"
    SUCCESS_DELAY = 2

    def __init__(self, title, command, starting_path=""):
        super().__init__()
        self.command_title = title
        self.command = command
        self.starting_path = starting_path
        self.process = None
        self.worker = None
        self.output = bytearray()
        self.output_limit = 1024 * 1024
        self.success_found = False
        self.fail_found = False
        self.marker_line = bytearray()
        self.marker_line_overflow = False
        self.background = False
        self.status_text = f"🟡 Running {title}…"
        self.output_text = "Waiting for command output…"
        self.finished = False
        self.successful = False
        self.on_update = None

    def update_status(self, status, output):
        self.status_text = status
        self.output_text = output
        if self.is_mounted and self.query("#command-status"):
            self.query_one("#command-status", Label).update(status)
            self.query_one("#command-result", Static).update(output)
            self.call_after_refresh(
                self.query_one("#command-output-scroll").scroll_end, animate=False
            )
        if self.on_update is not None:
            self.on_update(self)

    def compose(self) -> ComposeResult:
        with Vertical(id="status-dialog"):
            yield Label(Text(f"🟡 Running {self.command_title}…"), id="command-status")
            with VerticalScroll(id="command-output-scroll"):
                yield Static(
                    "Waiting for command output…", id="command-result", markup=False
                )
            with Horizontal(classes="buttons"):
                yield Button("Close", id="close-status", disabled=True)

    def on_mount(self):
        if getattr(self, "background", False):
            self.call_after_refresh(self.refresh_output)
        else:
            self.worker = self.run_worker(self.run_command(), exclusive=True)

    def refresh_output(self):
        if not self.is_mounted:
            return
        self.query_one("#command-status", Label).update(self.status_text)
        self.query_one("#command-result", Static).update(self.output_text)
        self.query_one("#close-status", Button).disabled = False
        self.call_after_refresh(
            self.query_one("#command-output-scroll").scroll_end, animate=False
        )

    async def run_command(self):
        try:
            if sys.platform == "win32":
                shell_command = [
                    os.environ.get("COMSPEC", "cmd.exe"),
                    "/c",
                    self.command,
                ]
            else:
                shell_command = [
                    os.environ.get("SHELL", "/bin/sh"),
                    "-lc",
                    self.command,
                ]
            self.process = await asyncio.create_subprocess_exec(
                *shell_command,
                cwd=self.starting_path or None,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env={**os.environ, "TERM": "dumb"},
                start_new_session=sys.platform != "win32",
            )
            await self._read_output()
            text = self.output.decode("utf-8", errors="replace").strip()
            successful = (
                self.process.returncode == 0
                and self.success_found
                and not self.fail_found
            )
            self.finished = True
            self.successful = successful
            if successful:
                self.update_status(
                    f"🟢 {self.command_title} completed successfully",
                    text or "Command finished successfully.",
                )
                if self.is_mounted and self.query("#close-status"):
                    self.query_one("#close-status", Button).disabled = False
                    if not self.background:
                        self.set_timer(self.SUCCESS_DELAY, self._close_success)
                return
            else:
                reason = (
                    f"Command exited with status {self.process.returncode}."
                    if self.process.returncode != 0
                    else (
                        "Script reported COMMAND_DECK_FAIL."
                        if self.fail_found
                        else "Script did not report COMMAND_DECK_SUCCESS."
                    )
                )
                self.update_status(
                    f"🔴 {self.command_title} failed",
                    f"{reason}\n\n{text}" if text else reason,
                )
        except (OSError, ValueError) as error:
            if self.process is not None and self.process.returncode is None:
                self.process.kill()
                await self.process.wait()
            self.finished = True
            self.update_status(f"🔴 {self.command_title} failed", str(error))
        if self.is_mounted and self.query("#close-status"):
            self.query_one("#close-status", Button).disabled = False

    async def _read_output(self):
        while True:
            chunk = await self.process.stdout.read(4096)
            if not chunk:
                break
            self._scan_markers(chunk)
            self.output.extend(chunk)
            if len(self.output) > self.output_limit:
                del self.output[: len(self.output) - self.output_limit]
            preview = self.output.decode("utf-8", errors="replace").strip()
            self.update_status(self.status_text, preview or "Command is running…")
        self._finish_marker_line()
        await self.process.wait()

    def _scan_markers(self, chunk):
        for part in chunk.splitlines(keepends=True):
            if not self.marker_line_overflow:
                self.marker_line.extend(part)
                if len(self.marker_line) > len(self.SUCCESS_MARKER) + 2:
                    self.marker_line.clear()
                    self.marker_line_overflow = True
            if part.endswith(b"\n"):
                self._finish_marker_line()

    def _finish_marker_line(self):
        if not self.marker_line_overflow:
            line = bytes(self.marker_line).rstrip(b"\r\n")
            self.success_found |= line == self.SUCCESS_MARKER
            self.fail_found |= line == self.FAIL_MARKER
        self.marker_line.clear()
        self.marker_line_overflow = False

    async def on_unmount(self):
        if getattr(self, "background", False):
            return
        await self.stop_process()

    async def stop_process(self):
        if self.process is not None and self.process.returncode is None:
            try:
                if sys.platform == "win32":
                    self.process.terminate()
                else:
                    os.killpg(self.process.pid, signal.SIGTERM)
                await asyncio.wait_for(self.process.wait(), timeout=1)
            except asyncio.TimeoutError:
                if sys.platform == "win32":
                    self.process.kill()
                else:
                    os.killpg(self.process.pid, signal.SIGKILL)
                await self.process.wait()
            except ProcessLookupError:
                pass

    def _close_success(self):
        self.dismiss(True)

    @on(Button.Pressed, "#close-status")
    def close(self):
        self.dismiss(self.successful)


class ConfirmDelete(ModalScreen):
    def __init__(self, label):
        super().__init__()
        self.label = label

    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Static(Text(f"Delete {self.label}? This cannot be undone."))
            with Horizontal(classes="buttons"):
                yield Button("Delete", variant="error", id="confirm")
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        self.dismiss(event.button.id == "confirm")


class ActionMenu(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "cancel", "Close")]

    def __init__(self, title, actions):
        super().__init__()
        self.menu_title = title
        self.actions = actions

    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label(self.menu_title)
            with Vertical(id="menu-options"):
                for action in self.actions:
                    yield Button(action.label, id=action.id, variant=action.variant)
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        event.stop()
        self.dismiss(None if event.button.id == "cancel" else event.button.id)

    def action_cancel(self):
        self.dismiss(None)


class ThemeSettings(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "close", "Close")]
    GROUPS: ClassVar[dict[str, tuple[str, ...]]] = {
        "Core": (
            "background",
            "text",
            "primary",
            "secondary",
            "accent",
            "success",
            "error",
            "warning",
            "muted",
        ),
        "Panels and borders": (
            "browser_background",
            "browser_border",
            "preview_background",
            "preview_text",
            "preview_border",
            "editor_border",
            "small_dialog_border",
        ),
        "Selection and focus": (
            "terminal_focus_border",
            "selection_background",
            "selection_text",
            "hover_background",
            "button_background",
            "button_focus_background",
        ),
        "Buttons and status": (
            "new_button",
            "edit_button",
            "category_button",
            "history_button",
            "status_text",
        ),
        "Compatibility colors": (
            "dialog_background",
            "small_dialog_background",
            "terminal_text",
            "terminal_border",
            "terminal_background",
            "banner_background",
            "toolbar_background",
            "main_actions_background",
            "utility_actions_background",
            "actions_background",
            "shortcut_background",
            "shortcut_focus_background",
            "status_background",
        ),
    }

    PRESETS: ClassVar[dict[str, dict[str, str]]] = {
        "Default pastel": {},
        "Ocean": {
            "primary": "#7dcfff",
            "secondary": "#89ddff",
            "accent": "#82aaff",
            "browser_border": "#7dcfff",
            "preview_border": "#82aaff",
            "terminal_border": "#73daca",
        },
        "Warm dusk": {
            "primary": "#e5c890",
            "secondary": "#f2cdcd",
            "accent": "#ca9ee6",
            "browser_border": "#e5c890",
            "preview_border": "#ca9ee6",
            "terminal_border": "#a6d189",
        },
        "High contrast": {
            "text": "#ffffff",
            "preview_text": "#ffffff",
            "terminal_text": "#ffffff",
            "primary": "#00ffff",
            "secondary": "#ffff00",
            "muted": "#b0b0b0",
            "browser_border": "#ffffff",
            "preview_border": "#ffffff",
            "terminal_border": "#ffffff",
        },
    }

    COLOR_PALETTES: ClassVar[dict[str, tuple[str, ...]]] = {
        "Pastel": (
            "#f2cdcd", "#f5c2e7", "#cba6f7", "#b4befe", "#89b4fa", "#89dceb",
            "#94e2d5", "#a6e3a1", "#f9e2af", "#fab387", "#eba0ac", "#cdd6f4",
        ),
        "Vivid": (
            "#ef4444", "#ec4899", "#a855f7", "#6366f1", "#3b82f6", "#06b6d4",
            "#14b8a6", "#22c55e", "#eab308", "#f97316", "#f43f5e", "#ffffff",
        ),
        "Neutral": (
            "#ffffff", "#e2e8f0", "#cbd5e1", "#94a3b8", "#64748b", "#475569",
            "#334155", "#1e293b", "#0f172a", "#18181b", "#09090b", "#000000",
        ),
    }

    SECTION_HELP: ClassVar[dict[str, str]] = {
        "Core": "Base colors, accents, and feedback shared across the interface.",
        "Panels and borders": "Command browser and description colors; popup surfaces are transparent.",
        "Selection and focus": "Keep selected rows and keyboard focus easy to distinguish.",
        "Buttons and status": "Action accents and the configuration status line.",
        "Compatibility colors": "Retained color keys for existing TOML files; surfaces remain transparent and cannot tint tmux.",
    }

    def __init__(self, colors, layout=None):
        super().__init__()
        self.original_layout = config.DEFAULT_LAYOUT | config.validate_layout({} if layout is None else layout)
        self.draft_layout = dict(self.original_layout)
        self.original_colors = palette(colors)
        self.draft_colors = dict(self.original_colors)
        self.saved = False
        self.selected_color = "primary"
        self.syncing = False

    def compose(self) -> ComposeResult:
        with Vertical(id="settings-dialog"):
            yield Label("Appearance", id="settings-heading")
            yield Static(
                "Live preview · Save to keep changes · Esc to discard",
                id="settings-instructions",
            )
            with Horizontal(id="settings-pickers"):
                with Vertical(classes="settings-picker"):
                    yield Label("Theme preset", classes="settings-field-label")
                    yield Select(
                        [("Custom / current", "custom")]
                        + [(name, name) for name in self.PRESETS],
                        value="custom",
                        allow_blank=False,
                        id="settings-preset",
                        tooltip="Presets replace the draft palette, not your saved settings.",
                    )
                with Vertical(classes="settings-picker"):
                    yield Label("Customize section", classes="settings-field-label")
                    yield Select(
                        [(name, name) for name in self.GROUPS] + [("Panel padding", "Panel padding")],
                        value="Core",
                        allow_blank=False,
                        id="settings-section",
                    )
            yield Static(self.SECTION_HELP["Core"], id="settings-section-help")
            with Horizontal(id="settings-body"):
                with VerticalScroll(id="settings-content"):
                    with Vertical(id="settings-padding", classes="settings-group"):
                        yield Label("Panel padding", classes="settings-group-title")
                        for prefix, label in (("browser", "Command list"), ("preview", "Description")):
                            for axis, direction in (("x", "Horizontal"), ("y", "Vertical")):
                                key = f"{prefix}_padding_{axis}"
                                with Horizontal(classes="settings-padding-row"):
                                    yield Label(f"{label} · {direction}")
                                    yield Select(
                                        [(str(value), value) for value in range(4 if axis == "x" else 2)],
                                        value=self.draft_layout[key],
                                        allow_blank=False,
                                        id=f"layout-{key.replace('_', '-')}",
                                        classes="settings-padding-value",
                                    )
                        yield Button("Reset padding", id="layout-reset", compact=True)
                    for group, keys in self.GROUPS.items():
                        with Vertical(
                            id=f"settings-group-{list(self.GROUPS).index(group)}",
                            classes="settings-group",
                        ):
                            yield Label(group, classes="settings-group-title")
                            for key in keys:
                                with Horizontal(classes="settings-color-row"):
                                    yield Button(
                                        key.replace("_", " ").title(),
                                        id=f"pick-{key.replace('_', '-')}",
                                        classes="settings-color-name",
                                        compact=True,
                                        tooltip=f"Edit {key.replace('_', ' ')}",
                                    )
                                    yield Button(
                                        "██",
                                        id=f"swatch-{key.replace('_', '-')}",
                                        classes="settings-swatch",
                                        compact=True,
                                        tooltip=f"Choose a color for {key.replace('_', ' ')}",
                                    )
                                    yield Input(
                                        self.draft_colors[key],
                                        id=f"theme-{key.replace('_', '-')}",
                                        classes="settings-color-value",
                                        max_length=7,
                                        tooltip=f"{key}: six-digit #RRGGBB color",
                                    )
                with Vertical(id="settings-editor"):
                    with Vertical(id="settings-color-picker"):
                        yield Static("Primary", id="settings-selected")
                        yield Select(
                            [(name, name) for name in self.COLOR_PALETTES],
                            value="Pastel",
                            allow_blank=False,
                            id="settings-palette",
                            tooltip="Choose a swatch palette; this does not change your theme.",
                        )
                        with Grid(id="settings-swatches"):
                            for index in range(12):
                                yield Button(
                                    "",
                                    id=f"palette-color-{index}",
                                    classes="settings-palette-swatch",
                                    compact=True,
                                )
                        with Horizontal(id="settings-color-tools"):
                            yield Button(
                                "Reset color", id="theme-reset-color", compact=True
                            )
                            yield Input(
                                self.draft_colors[self.selected_color],
                                id="settings-selected-hex",
                                max_length=7,
                                tooltip="Exact color · six-digit #RRGGBB",
                            )
                    yield Static("Preview", classes="settings-field-label")
                    yield Static("", id="settings-preview")
            yield Static("No unsaved changes", id="settings-state")
            yield Static("", id="settings-contrast")
            yield Static("", id="settings-error")
            with Horizontal(id="settings-buttons"):
                yield Button("Save", variant="success", id="theme-save")
                yield Button("Reset defaults", id="theme-reset")
                yield Button("Cancel", id="theme-cancel")

    def on_mount(self):
        self.update_layout()
        self.show_section("Core")
        self.apply_preview()

    def on_resize(self):
        self.update_layout()

    def update_layout(self):
        self.query_one("#settings-body").set_class(self.size.width < 100, "compact")

    def show_section(self, group):
        for index, name in enumerate(self.GROUPS):
            self.query_one(f"#settings-group-{index}").display = name == group
        self.query_one("#settings-padding").display = group == "Panel padding"
        self.query_one("#settings-editor").display = group != "Panel padding"
        self.query_one("#settings-content").scroll_home(animate=False)
        self.query_one("#settings-section-help", Static).update(
            "Live panel spacing · horizontal 0–3 columns, vertical 0–1 rows" if group == "Panel padding" else self.SECTION_HELP[group]
        )

    def sync_editor(self):
        color = self.draft_colors[self.selected_color]
        self.syncing = True
        with self.prevent(Input.Changed):
            self.query_one("#settings-selected-hex", Input).value = self.query_one(
                f"#theme-{self.selected_color.replace('_', '-')}", Input
            ).value
        palette_name = self.query_one("#settings-palette", Select).value
        for index, value in enumerate(self.COLOR_PALETTES[palette_name]):
            swatch = self.query_one(f"#palette-color-{index}", Button)
            swatch.label = "✓" if value == color else " "
            swatch.styles.background = value
            red, green, blue = (int(value[offset : offset + 2], 16) for offset in (1, 3, 5))
            swatch.styles.color = (
                "#000000" if red * 299 + green * 587 + blue * 114 > 128000 else "#ffffff"
            )
            swatch.tooltip = f"Use {value.upper()} for {self.selected_color.replace('_', ' ')}"
        self.query_one("#settings-selected", Static).update(
            self.selected_color.replace("_", " ").title()
        )
        for key in DEFAULT_COLORS:
            swatch = self.query_one(f"#swatch-{key.replace('_', '-')}")
            swatch.styles.color = self.draft_colors[key]
            self.query_one(f"#pick-{key.replace('_', '-')}").set_class(
                key == self.selected_color, "selected-color"
            )
        self.syncing = False

    @on(Select.Changed, "#settings-section")
    def section_changed(self, event):
        if isinstance(event.value, str):
            self.show_section(event.value)
            if event.value == "Panel padding":
                return
            self.selected_color = (
                "primary" if event.value == "Core" else self.GROUPS[event.value][0]
            )
            self.sync_editor()

    @on(Select.Changed, ".settings-padding-value")
    def padding_changed(self, event):
        if type(event.value) is int:
            key = event.select.id.removeprefix("layout-").replace("-", "_")
            self.draft_layout[key] = event.value
            self.app.apply_layout_settings(self.draft_layout)
            self.apply_preview()

    @on(Select.Changed, "#settings-preset")
    def preset_changed(self, event):
        if event.value in self.PRESETS:
            self.set_colors(palette(self.PRESETS[event.value]))

    def set_colors(self, colors):
        with self.prevent(Input.Changed):
            for key, value in colors.items():
                self.query_one(f"#theme-{key.replace('_', '-')}", Input).value = value
        self.apply_preview()

    @on(Select.Changed, "#settings-palette")
    def palette_changed(self, event):
        if event.value in self.COLOR_PALETTES:
            self.sync_editor()

    @on(Input.Changed, "#settings-selected-hex")
    def selected_hex_changed(self, event):
        if not self.syncing:
            self.query_one(
                f"#theme-{self.selected_color.replace('_', '-')}", Input
            ).value = event.value

    def apply_preview(self):
        values = {}
        for key in DEFAULT_COLORS:
            value = self.query_one(
                f"#theme-{key.replace('_', '-')}", Input
            ).value.strip()
            values[key] = value
        try:
            colors = palette(values)
        except ValueError as error:
            self.query_one("#settings-error", Static).update(str(error))
            self.query_one("#theme-save", Button).disabled = True
            self.query_one("#settings-state", Static).update(
                "Fix the invalid color to save"
            )
            return
        self.query_one("#settings-error", Static).update("")
        self.query_one("#theme-save", Button).disabled = False
        self.query_one("#settings-state", Static).update(
            "Unsaved changes · preview only"
            if colors != self.original_colors or self.draft_layout != self.original_layout
            else "No unsaved changes"
        )
        self.query_one("#settings-contrast", Static).update(
            self.contrast_warning(colors)
        )
        self.draft_colors = colors
        self.sync_editor()
        self.app.apply_theme_colors(colors)
        preview = self.query_one("#settings-preview", Static)
        preview.styles.color = colors["preview_text"]
        preview.styles.border = ("round", colors["preview_border"])
        sample = Text()
        sample.append(
            " Command ",
            style=colors["preview_text"],
        )
        sample.append(
            " Selected ",
            style=f"{colors['selection_text']} on {colors['selection_background']}",
        )
        sample.append(" Run ", style=colors["success"])
        sample.append(" Error ", style=colors["error"])
        preview.update(sample)

    @staticmethod
    def contrast_warning(colors):
        def luminance(hex_color):
            channels = [
                int(hex_color[index : index + 2], 16) / 255 for index in (1, 3, 5)
            ]
            linear = [
                value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                for value in channels
            ]
            return sum(
                channel * weight
                for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722))
            )

        surfaces = ("dialog_background", "small_dialog_background")
        foregrounds = ("text", "preview_text", "primary", "secondary", "muted")
        ratios = [
            (max(luminance(colors[surface]), luminance(colors[foreground])) + 0.05)
            / (min(luminance(colors[surface]), luminance(colors[foreground])) + 0.05)
            for surface in surfaces
            for foreground in foregrounds
        ]
        return (
            "Low contrast in popups · adjust text colors or popup surface colors"
            if min(ratios) < 4.5
            else "Text contrast preview looks good · terminal wallpaper can still affect legibility"
        )

    @on(Input.Changed, ".settings-color-value")
    def color_changed(self):
        self.apply_preview()

    @on(Button.Pressed)
    def handle_button(self, event):
        event.stop()
        button_id = event.button.id or ""
        if button_id.startswith(("pick-", "swatch-")):
            prefix = "pick-" if button_id.startswith("pick-") else "swatch-"
            self.selected_color = button_id[len(prefix):].replace("-", "_")
            self.sync_editor()
        elif button_id.startswith("palette-color-"):
            palette_name = self.query_one("#settings-palette", Select).value
            color = self.COLOR_PALETTES[palette_name][int(button_id.rsplit("-", 1)[1])]
            self.query_one(
                f"#theme-{self.selected_color.replace('_', '-')}", Input
            ).value = color
        elif button_id == "theme-reset-color":
            self.query_one(
                f"#theme-{self.selected_color.replace('_', '-')}", Input
            ).value = DEFAULT_COLORS[self.selected_color]
        elif button_id == "layout-reset":
            with self.prevent(Select.Changed):
                for key, value in config.DEFAULT_LAYOUT.items():
                    if not key.endswith(("_padding_x", "_padding_y")):
                        continue
                    self.query_one(f"#layout-{key.replace('_', '-')}", Select).value = value
            self.draft_layout = {
                **self.draft_layout,
                **{
                    key: value
                    for key, value in config.DEFAULT_LAYOUT.items()
                    if key.endswith(("_padding_x", "_padding_y"))
                },
            }
            self.app.apply_layout_settings(self.draft_layout)
            self.apply_preview()
        elif event.button.id == "theme-cancel":
            self.app.apply_layout_settings(self.original_layout)
            self.app.apply_theme_colors(self.original_colors)
            self.dismiss(False)
        elif event.button.id == "theme-reset":
            self.set_colors(DEFAULT_COLORS)
        elif event.button.id == "theme-save":
            try:
                colors = palette(
                    {
                        key: self.query_one(
                            f"#theme-{key.replace('_', '-')}", Input
                        ).value.strip()
                        for key in DEFAULT_COLORS
                    }
                )
                config.save_theme(
                    {
                        key: value
                        for key, value in colors.items()
                        if value != DEFAULT_COLORS[key]
                    },
                    layout=self.draft_layout,
                )
            except (OSError, RuntimeError, ValueError) as error:
                self.query_one("#settings-error", Static).update(str(error))
                return
            self.app.apply_theme_colors(colors)
            self.saved = True
            self.dismiss(True)

    def action_close(self):
        self.app.apply_layout_settings(self.original_layout)
        self.app.apply_theme_colors(self.original_colors)
        self.dismiss(False)


class RecentCommands(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "close", "Close")]

    def __init__(self, commands):
        super().__init__()
        self.commands = list(reversed(commands))

    def compose(self) -> ComposeResult:
        with Vertical(id="recent-dialog"):
            yield Label("Recent shell commands · newest first", id="recent-title")
            with Vertical(id="recent-list"):
                if not self.commands:
                    yield Static("No saved shell history found.")
                for index, command in enumerate(self.commands):
                    with Horizontal(classes="recent-row"):
                        yield Static(Text(command), classes="recent-command")
                        yield Button("Copy", id=f"recent-copy-{index}")
                        yield Button("Paste", id=f"recent-paste-{index}")
            yield Button("Close", id="recent-close")

    @on(Button.Pressed)
    def handle_button(self, event):
        event.stop()
        button_id = event.button.id
        if button_id == "recent-close":
            self.action_close()
            return
        _, action, index = button_id.split("-")
        command = self.commands[int(index)]
        if action == "copy":
            self.app.copy_to_clipboard(command)
            if self.app._clipboard_copy_succeeded:
                self.notify("Command copied to clipboard.")
        else:
            self.dismiss(command)

    def action_close(self):
        self.dismiss(None)
