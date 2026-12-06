"""Main UI sections and command-table interaction."""

from textual import events, on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, DataTable, Static

from command_deck.interface.animation_widget import TerminalAnimation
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


class HeaderBox(Horizontal):
    """Container for the terminal banner animation."""

    def __init__(self):
        super().__init__(id="header")

    def compose(self):
        yield TerminalAnimation(id="banner", square=False, fixed_width=160)


class DescriptionBox(Vertical):
    def __init__(self):
        super().__init__(id="preview-panel")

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


class ButtonBox(Horizontal):
    """Wrapping rows containing the main application actions."""

    def __init__(self):
        super().__init__(id="main-actions", classes="buttons")
        self.actions = (
            Action("manage", "Manage"),
            Action("launch-docs", "Docs"),
            Action("recent-commands", "Recent"),
            Action("settings", "Settings"),
            Action("config", "Config"),
            Action("recent-history", "Top"),
            Action("save-history", "History"),
            Action("new-category", "Category"),
        )

    def compose(self) -> ComposeResult:
        for action in self.actions:
            button = Button(
                action.label,
                id=action.id,
                variant=action.variant,
                compact=True,
            )
            yield button

    def on_mount(self):
        tooltips = {
            "settings": "Settings: workspace, animation, theme, and panel spacing",
            "config": "Open the config file or reload configuration",
            "recent-history": "Top commands from shell history",
            "save-history": "Export and open shell history",
            "new-category": "Create a new category",
        }
        for button in self.query(Button):
            button.styles.line_pad = 0
            button.tooltip = tooltips.get(button.id, button.label.plain)

    def on_resize(self, event):
        columns = max(1, min(len(self.actions), event.size.width // 10))
        self.styles.grid_size_columns = columns
        self.styles.height = (len(self.actions) + columns - 1) // columns

    @on(events.DescendantFocus)
    def scroll_focused_action(self, event):
        self.scroll_to_widget(event.widget, animate=False, force=True)
