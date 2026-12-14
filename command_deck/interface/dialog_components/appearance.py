"""Appearance settings with live theme and layout previews."""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static

from command_deck.core import config
from command_deck.core.theme import DEFAULT_COLORS, palette


class ThemeSettings(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "close", "Close")]
    DEFAULT_CSS = """
    ThemeSettings #settings-workspace { height: auto; }
    ThemeSettings .settings-workspace-field { height: auto; margin-bottom: 1; }
    ThemeSettings .settings-workspace-field Label { height: auto; }
    ThemeSettings .settings-workspace-value { width: 100%; }
    ThemeSettings #settings-workspace-help { height: auto; margin-bottom: 1; }
    """
    WORKSPACE_FIELDS: ClassVar[dict[str, tuple[str, int, int, str]]] = {
        "animation_rotation_seconds": (
            "Animation rotation interval",
            5,
            600,
            "seconds",
        ),
        "workspace_shell_percent": ("Shell height", 20, 70, "% of workspace"),
    }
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
        "Midnight": {
            "background": "#10141c",
            "text": "#dce6f3",
            "muted": "#9aaec6",
            "primary": "#96cbd6",
            "secondary": "#a9b9ed",
            "accent": "#b4a7e8",
            "selection_background": "#253b56",
            "hover_background": "#1a283d",
            "button_focus_background": "#304664",
        },
        "Ocean": {
            "background": "#0b1825",
            "text": "#d9edf7",
            "muted": "#98b8cc",
            "primary": "#7dcfff",
            "secondary": "#89ddff",
            "accent": "#82aaff",
            "selection_background": "#20445e",
            "hover_background": "#152e42",
            "button_focus_background": "#2b526e",
        },
        "Slate": {
            "background": "#141923",
            "text": "#e0e7f2",
            "muted": "#a8b5cc",
            "primary": "#a5b9ef",
            "secondary": "#b8c8e4",
            "accent": "#c1b4ef",
            "selection_background": "#35425d",
            "hover_background": "#232d41",
            "button_focus_background": "#41506d",
        },
        "High contrast": {
            "background": "#080e18",
            "text": "#ffffff",
            "muted": "#c4d5ec",
            "primary": "#8edfff",
            "secondary": "#c6ceff",
            "accent": "#cbb8ff",
            "selection_background": "#304b70",
            "hover_background": "#1c304b",
            "button_focus_background": "#3b5b82",
        },
    }

    @classmethod
    def preset_colors(cls, name):
        colors = palette(cls.PRESETS[name])
        for key in (
            "browser_background",
            "preview_background",
            "terminal_background",
            "dialog_background",
            "small_dialog_background",
            "toolbar_background",
            "banner_background",
            "main_actions_background",
            "utility_actions_background",
            "actions_background",
            "shortcut_background",
            "status_background",
        ):
            colors[key] = colors["background"]
        for key in ("preview_text", "terminal_text", "selection_text"):
            colors[key] = colors["text"]
        for key in ("browser_border", "editor_border", "new_button"):
            colors[key] = colors["primary"]
        for key in ("preview_border", "small_dialog_border", "edit_button"):
            colors[key] = colors["accent"]
        for key in ("category_button", "history_button", "terminal_border"):
            colors[key] = colors["secondary"]
        colors["terminal_focus_border"] = colors["primary"]
        return colors

    COLOR_PALETTES: ClassVar[dict[str, tuple[str, ...]]] = {
        "Pastel": (
            "#f2cdcd",
            "#f5c2e7",
            "#cba6f7",
            "#b4befe",
            "#89b4fa",
            "#89dceb",
            "#94e2d5",
            "#a6e3a1",
            "#f9e2af",
            "#fab387",
            "#eba0ac",
            "#cdd6f4",
        ),
        "Vivid": (
            "#ef4444",
            "#ec4899",
            "#a855f7",
            "#6366f1",
            "#3b82f6",
            "#06b6d4",
            "#14b8a6",
            "#22c55e",
            "#eab308",
            "#f97316",
            "#f43f5e",
            "#ffffff",
        ),
        "Neutral": (
            "#ffffff",
            "#e2e8f0",
            "#cbd5e1",
            "#94a3b8",
            "#64748b",
            "#475569",
            "#334155",
            "#1e293b",
            "#0f172a",
            "#18181b",
            "#09090b",
            "#000000",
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
        self.original_layout = config.DEFAULT_LAYOUT | config.validate_layout(
            {} if layout is None else layout
        )
        self.draft_layout = dict(self.original_layout)
        self.original_colors = palette(colors)
        self.draft_colors = dict(self.original_colors)
        self.saved = False
        self.selected_color = "primary"
        self.syncing = False

    def compose(self) -> ComposeResult:
        with Vertical(id="settings-dialog"):
            yield Label("Settings", id="settings-heading")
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
                    yield Label("Settings section", classes="settings-field-label")
                    yield Select(
                        [
                            ("Appearance", "Core"),
                            ("Workspace", "Workspace"),
                            ("Panel padding", "Panel padding"),
                            ("Preview Sections", "Preview Sections"),
                            ("Tools", "Tools"),
                        ]
                        + [
                            (f"Colors · {name}", name)
                            for name in self.GROUPS
                            if name != "Core"
                        ],
                        value="Core",
                        allow_blank=False,
                        id="settings-section",
                    )
            yield Static(self.SECTION_HELP["Core"], id="settings-section-help")
            with Horizontal(id="settings-body"):
                with VerticalScroll(id="settings-content"):
                    with Vertical(id="settings-workspace", classes="settings-group"):
                        yield Label("Workspace", classes="settings-group-title")
                        yield Static(
                            "Pane sizes preview live; Save keeps them and Cancel restores them. "
                            "Animation rotation preferences update live. The upper panels stay equal width.",
                            id="settings-workspace-help",
                        )
                        for key, (
                            label,
                            minimum,
                            maximum,
                            unit,
                        ) in self.WORKSPACE_FIELDS.items():
                            with Vertical(classes="settings-workspace-field"):
                                yield Label(label, classes="settings-field-label")
                                yield Select(
                                    [
                                        (f"{value} {unit}", value)
                                        for value in range(minimum, maximum + 1)
                                    ],
                                    value=self.draft_layout[key],
                                    allow_blank=False,
                                    id=f"layout-{key.replace('_', '-')}",
                                    classes="settings-workspace-value",
                                )
                        yield Button(
                            "Reset workspace", id="workspace-reset", compact=True
                        )
                    with Vertical(id="settings-tools", classes="settings-group"):
                        yield Label("Tools", classes="settings-group-title")
                        yield Static(
                            "Help and configuration files. Config closes Settings and discards unsaved previews."
                        )
                        yield Button(
                            "Docs",
                            id="launch-docs",
                            tooltip="Open the local user guide in your browser",
                        )
                        yield Button(
                            "Config",
                            id="config",
                            tooltip="Open or reload the active TOML configuration",
                        )
                    with Vertical(id="settings-sections", classes="settings-group"):
                        yield Label("Preview Sections", classes="settings-group-title")
                        yield Static(
                            "Choose which sections appear in the description panel and their order. Save keeps changes; Cancel restores them."
                        )
                        for widget_id in config.PREVIEW_WIDGET_IDS:
                            with Vertical(classes="settings-preview-section"):
                                yield Static("", id=f"section-state-{widget_id}")
                                with Horizontal(classes="settings-section-buttons"):
                                    for operation, label in (
                                        ("add", "Add"),
                                        ("remove", "Remove"),
                                        ("up", "Move up"),
                                        ("down", "Move down"),
                                    ):
                                        yield Button(
                                            label,
                                            id=f"widget-{operation}-{widget_id}",
                                            compact=True,
                                        )
                        yield Button(
                            "Reset sections", id="sections-reset", compact=True
                        )
                    with Vertical(id="settings-padding", classes="settings-group"):
                        yield Label("Panel padding", classes="settings-group-title")
                        for prefix, label in (
                            ("browser", "Command list"),
                            ("preview", "Description"),
                        ):
                            for axis, direction in (
                                ("x", "Horizontal"),
                                ("y", "Vertical"),
                            ):
                                key = f"{prefix}_padding_{axis}"
                                with Horizontal(classes="settings-padding-row"):
                                    yield Label(f"{label} · {direction}")
                                    yield Select(
                                        [
                                            (str(value), value)
                                            for value in range(4 if axis == "x" else 2)
                                        ],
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
        self.update_sections()
        self.show_section("Core")
        self.apply_preview()

    def on_resize(self):
        if self.is_mounted:
            self.update_layout()

    def update_layout(self):
        self.query_one("#settings-body").set_class(self.size.width < 100, "compact")
        self.query_one("#settings-dialog").set_class(
            self.size.width < 100 or self.size.height < 30, "compact-settings"
        )

    def show_section(self, group):
        for index, name in enumerate(self.GROUPS):
            self.query_one(f"#settings-group-{index}").display = name == group
        self.query_one("#settings-tools").display = group == "Tools"
        self.query_one("#settings-sections").display = group == "Preview Sections"
        self.query_one("#settings-padding").display = group == "Panel padding"
        self.query_one("#settings-workspace").display = group == "Workspace"
        self.query_one("#settings-editor").display = group not in (
            "Panel padding",
            "Workspace",
            "Tools",
            "Preview Sections",
        )
        self.query_one("#settings-content").scroll_home(animate=False)
        self.query_one("#settings-section-help", Static).update(
            "Panel spacing for commands and descriptions"
            if group == "Panel padding"
            else (
                "Workspace proportions and animation preferences"
                if group == "Workspace"
                else self.SECTION_HELP.get(
                    group,
                    (
                        "Help and configuration"
                        if group == "Tools"
                        else "Visibility and order of description and command sections"
                    ),
                )
            )
        )

    def update_sections(self):
        widgets = self.draft_layout["preview_widgets"]
        for widget_id in config.PREVIEW_WIDGET_IDS:
            enabled = widget_id in widgets
            index = widgets.index(widget_id) if enabled else -1
            self.query_one(f"#section-state-{widget_id}", Static).update(
                f"{widget_id.title()} · {index + 1} in preview"
                if enabled
                else f"{widget_id.title()} · hidden"
            )
            for operation in ("add", "remove", "up", "down"):
                self.query_one(f"#widget-{operation}-{widget_id}", Button).disabled = {
                    "add": enabled,
                    "remove": not enabled,
                    "up": not enabled or index == 0,
                    "down": not enabled or index == len(widgets) - 1,
                }[operation]

    def preview_sections(self, button_id):
        widgets = list(self.draft_layout["preview_widgets"])
        if button_id == "sections-reset":
            widgets = list(config.DEFAULT_LAYOUT["preview_widgets"])
        else:
            operation, widget_id = button_id.removeprefix("widget-").split("-", 1)
            if widget_id not in config.PREVIEW_WIDGET_IDS:
                return
            if operation == "add" and widget_id not in widgets:
                widgets.append(widget_id)
            elif operation == "remove" and widget_id in widgets:
                widgets.remove(widget_id)
            elif operation in ("up", "down") and widget_id in widgets:
                index = widgets.index(widget_id)
                target = index + (-1 if operation == "up" else 1)
                if 0 <= target < len(widgets):
                    widgets[index], widgets[target] = widgets[target], widgets[index]
        self.draft_layout["preview_widgets"] = widgets
        self.app.apply_layout_settings(self.draft_layout)
        self.update_sections()
        self.apply_preview()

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
            red, green, blue = (
                int(value[offset : offset + 2], 16) for offset in (1, 3, 5)
            )
            swatch.styles.color = (
                "#000000"
                if red * 299 + green * 587 + blue * 114 > 128000
                else "#ffffff"
            )
            swatch.tooltip = (
                f"Use {value.upper()} for {self.selected_color.replace('_', ' ')}"
            )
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
            if event.value in (
                "Panel padding",
                "Workspace",
                "Tools",
                "Preview Sections",
            ):
                return
            self.selected_color = (
                "primary" if event.value == "Core" else self.GROUPS[event.value][0]
            )
            self.sync_editor()

    @on(Select.Changed, ".settings-padding-value")
    @on(Select.Changed, ".settings-workspace-value")
    def padding_changed(self, event):
        if type(event.value) is int:
            key = event.select.id.removeprefix("layout-").replace("-", "_")
            self.draft_layout[key] = event.value
            self.app.apply_layout_settings(self.draft_layout)
            self.apply_preview()

    @on(Select.Changed, "#settings-preset")
    def preset_changed(self, event):
        if event.value in self.PRESETS:
            self.set_colors(self.preset_colors(event.value))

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
            if colors != self.original_colors
            or self.draft_layout != self.original_layout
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
            "Low contrast in palette · adjust text colors; popup surfaces stay transparent"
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
        if button_id.startswith("widget-") or button_id == "sections-reset":
            self.preview_sections(button_id)
        elif button_id == "launch-docs":
            self.app.handle_action(button_id)
        elif button_id == "config":
            self.action_close()
            self.app.call_later(self.app.handle_action, button_id)
        elif button_id.startswith(("pick-", "swatch-")):
            prefix = "pick-" if button_id.startswith("pick-") else "swatch-"
            self.selected_color = button_id[len(prefix) :].replace("-", "_")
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
        elif button_id == "workspace-reset":
            with self.prevent(Select.Changed):
                for key in self.WORKSPACE_FIELDS:
                    value = config.DEFAULT_LAYOUT[key]
                    self.draft_layout[key] = value
                    self.query_one(f"#layout-{key.replace('_', '-')}", Select).value = (
                        value
                    )
            self.app.apply_layout_settings(self.draft_layout)
            self.apply_preview()
        elif button_id == "layout-reset":
            padding_defaults = {
                key: value
                for key, value in config.DEFAULT_LAYOUT.items()
                if key.endswith(("_padding_x", "_padding_y"))
            }
            with self.prevent(Select.Changed):
                for key, value in padding_defaults.items():
                    self.query_one(f"#layout-{key.replace('_', '-')}", Select).value = (
                        value
                    )
            self.draft_layout.update(padding_defaults)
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
                self.app.observed_config_text = config.CONFIG_PATH.read_text(
                    encoding="utf-8"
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
