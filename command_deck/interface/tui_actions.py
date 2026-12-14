"""TuiActionsMixin organizes command-deck actions behavior."""

import copy
import subprocess
import sys

from command_deck.core import config
from command_deck.core.theme import THEME_TABLE, palette
from command_deck.interface.dialogs import (
    ActionMenu,
    CategoryEditor,
    ConfirmDelete,
    HistoryViewer,
    RecentCommands,
    ThemeSettings,
)
from command_deck.interface.animation_widget import AnimationViewer
from command_deck.interface.sections import MAIN_ACTIONS
from textual.widgets import Input
from command_deck.interface.widgets import Action
from command_deck.shell import history


class TuiActionsMixin:

    def button_pressed(self, event):
        event.stop()
        self.handle_action(event.button.id)

    def handle_action(self, action):
        if action is None:
            return
        selected = self.selected()
        if action == "options":
            self.push_screen(ActionMenu("Options", MAIN_ACTIONS), self.handle_action)
        elif action == "import-submit":
            field = self.screen_stack[0].query_one("#import-command", Input)
            command = field.value.strip()
            if not command:
                self.notify("Paste a command first.", severity="warning")
                field.focus()
                return
            if any(
                ord(character) < 32 or ord(character) == 127 for character in command
            ):
                self.notify(
                    "Paste a single-line command; use the editor for scripts.",
                    severity="warning",
                )
                return
            self.edit_command(initial_command=command)
        elif action == "manage":
            self.push_screen(
                ActionMenu(
                    "Manage commands and categories",
                    [
                        Action("new", "New Command"),
                        Action("edit", "Edit Command"),
                        Action("delete", "Delete Command", "error"),
                        Action("new-category", "New Category"),
                        Action("delete-category", "Delete Category", "error"),
                    ],
                ),
                self.handle_action,
            )
        elif action == "config":
            self.push_screen(
                ActionMenu(
                    "Configuration",
                    [
                        Action("edit-toml", "Open Config File"),
                        Action("refresh", "Reload Config"),
                    ],
                ),
                self.handle_action,
            )
        elif action == "edit-toml":
            try:
                if sys.platform not in ("darwin", "win32"):
                    self.set_status(
                        "Opening settings is supported on macOS and Windows."
                    )
                    return
                config.CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
                config.save_theme(palette(config.load_theme()))
                self.observed_config_text = config.CONFIG_PATH.read_text(
                    encoding="utf-8"
                )
                if sys.platform == "darwin":
                    result = subprocess.run(
                        ["open", "-t", str(config.CONFIG_PATH)], check=False
                    )
                elif sys.platform == "win32":
                    result = subprocess.run(
                        ["notepad.exe", str(config.CONFIG_PATH)], check=False
                    )
                if result.returncode:
                    self.set_status(
                        f"Could not open settings file: {config.CONFIG_PATH}"
                    )
                else:
                    self.set_status(
                        f"Opened config in your text editor. Save, then use Settings → Tools → Config → Reload Config: {config.CONFIG_PATH}"
                    )
            except (OSError, RuntimeError, ValueError) as error:
                self.set_status(f"Could not open settings file: {error}")
        elif action in ("settings", "settings-button"):
            self.push_screen(ThemeSettings(self.theme_colors, self.layout_settings))
        elif action == "animation":
            self.push_screen(
                AnimationViewer(self.layout_settings["animation_rotation_seconds"])
            )
        elif action == "recent-commands":
            self.push_screen(
                RecentCommands(history.recent_terminal_commands(10)),
                self.paste_recent_command,
            )
        elif action == "launch-docs":
            self.start_docs(open_browser=True)
        elif action == "refresh":
            self.action_refresh()
        elif action == "quit":
            self.call_later(self.action_quit)
        elif action in ("new", "edit"):
            if (
                action == "edit"
                and selected
                and selected[0] == history.POPULAR_CATEGORY
            ):
                self.set_status(
                    "Popular terminal commands are generated from shell history."
                )
                return
            if action == "new" or selected:
                self.edit_command(selected if action == "edit" else None)
        elif action == "save-history":
            try:
                destination = history.save_history_text()
                result = subprocess.run(["open", str(destination)], check=False)
                if result.returncode:
                    self.set_status(f"Terminal history saved to {destination}")
                else:
                    self.set_status(f"Terminal history opened from {destination}")
            except OSError as error:
                self.set_status(f"Could not export terminal history: {error}")
        elif action == "recent-history":
            commands = [
                f"{count:>3}×  {command}"
                for command, count in history.popular_commands(10)
            ]
            self.push_screen(HistoryViewer("Top 10 Terminal Commands", commands))
        elif action == "new-category":
            snapshot = copy.deepcopy(self.categories)

            def created(name):
                if not name:
                    return
                if name in (history.POPULAR_CATEGORY, THEME_TABLE, config.LAYOUT_TABLE):
                    self.set_status(
                        "That category name is reserved for generated history or theme settings."
                    )
                    return
                if name in snapshot:
                    self.set_status("Category already exists.")
                    return
                changed = copy.deepcopy(snapshot)
                changed.pop(history.POPULAR_CATEGORY, None)
                changed[name] = {}
                self.persist(snapshot, changed)

            self.push_screen(CategoryEditor(), created)
        elif action in ("delete", "delete-category"):
            if not selected:
                self.set_status("Select a command in the category you want to delete.")
                return
            category = selected[0]
            if category == history.POPULAR_CATEGORY:
                self.set_status(
                    "The popular-commands category is generated automatically."
                )
                return
            snapshot = copy.deepcopy(self.categories)
            label = (
                selected[1]
                if action == "delete"
                else f"category {category} and ALL its commands"
            )

            def deleted(confirmed):
                if not confirmed:
                    return
                if action == "delete" and selected[0] == history.POPULAR_CATEGORY:
                    self.set_status(
                        "The popular-commands category is generated automatically."
                    )
                    return
                changed = copy.deepcopy(snapshot)
                if action == "delete":
                    del changed[selected[0]][selected[1]]
                else:
                    del changed[category]
                self.persist(snapshot, changed)

            self.push_screen(ConfirmDelete(label), deleted)

    def action_appearance(self):
        self.handle_action("settings")

    def action_top_commands(self):
        self.handle_action("recent-history")

    def action_save_history(self):
        self.handle_action("save-history")
