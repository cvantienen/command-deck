"""Main UI sections and command-table interaction."""

import subprocess

from rich.text import Text
from textual import events, on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, DataTable, Input, Static

from command_deck.interface.widgets import Action


class CommandTable(DataTable):
    async def _on_click(self, event: events.Click):
        event.prevent_default()
        event.stop()
        if event.button != 1 or event.style.meta.get("out_of_bounds", False):
            return
        row = int(event.y - self.gutter.top + self.scroll_y)
        if not 0 <= row < self.row_count:
            return
        self.focus()
        self.move_cursor(row=row)
        if row in self.app.category_rows:
            if event.chain == 1:
                self.app.toggle_category(row)
        elif event.chain == 2:
            self.app.run_selected()

    def on_resize(self):
        for column in self.columns.values():
            column.width = max(1, self.content_size.width - 2 * self.cell_padding)
        self.refresh(layout=True)


class CommandBox(Vertical):
    """Container for the command list."""

    def __init__(self, id: str = "browser"):
        super().__init__(id=id)

    def compose(self):
        yield CommandTable(id="command-table", cursor_type="row", show_header=False)
        yield ButtonBox()


class DescriptionBox(Vertical):
    def __init__(self):
        super().__init__(id="preview-panel")

    @work(thread=True, exclusive=True, exit_on_error=False)
    def refresh_stats(self):
        try:
            result = subprocess.run(
                [
                    "fastfetch",
                    "--config",
                    "none",
                    "--logo",
                    "none",
                    "--structure",
                    "Uptime:CPU:CPUUsage:Memory:Disk",
                    "--pipe",
                    "true",
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
            text = Text.from_ansi(
                result.stdout[:32_768].strip() or "No system stats available."
            )
        except FileNotFoundError:
            text = Text("Fastfetch is not installed. On macOS: brew install fastfetch")
        except (OSError, subprocess.SubprocessError) as error:
            text = Text(f"System stats unavailable: {error}")
        self.app.call_from_thread(self.show_boot_stats, text)

    def show_boot_stats(self, text):
        if not getattr(self.app, "showing_boot_stats", False):
            return
        self.query_one("#preview-title", Static).update("Computer stats")
        self.query_one("#preview", Static).update(text)

    def compose(self):
        with Vertical(id="preview-card"):
            with Horizontal(id="preview-heading"):
                yield Static("Select a command", id="preview-title")
            with VerticalScroll(id="preview-scroll"):
                preview = Static(
                    "Select a command to preview it. Double-click or press Enter to launch.",
                    id="preview",
                )
                preview.can_focus = True
                yield preview


MAIN_ACTIONS = (
    Action("manage", "Manage"),
    Action("animation", "Animation"),
    Action("recent-commands", "Recent"),
    Action("settings", "Settings"),
    Action("recent-history", "Top"),
    Action("save-history", "History"),
)


class ButtonBox(Horizontal):
    """Compact options menu and command-import input below both panels."""

    def __init__(self):
        super().__init__(id="main-actions")

    def compose(self) -> ComposeResult:
        yield Button("☰", id="options", compact=True)
        yield Input(placeholder="Paste a command…", id="import-command")
        yield Button("→", id="import-submit", compact=True)

    def on_mount(self):
        self.query_one("#options").tooltip = "Options"
        self.query_one("#import-command").tooltip = (
            "Paste a shell command to create a saved command"
        )
        self.query_one("#import-submit").tooltip = "Create command from input"
        for button in self.query(Button):
            button.styles.line_pad = 0

    @on(Input.Submitted, "#import-command")
    def import_submitted(self, event):
        event.stop()
        self.app.handle_action("import-submit")
