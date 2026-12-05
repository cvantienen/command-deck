"""Action menus, history viewers, and deletion confirmation dialogs."""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static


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
