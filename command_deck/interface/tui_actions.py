"""TuiActionsMixin organizes command-deck actions behavior."""

import copy
import subprocess
import sys

from textual import on
from textual.widgets import Button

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
        if action == "manage":
            self.push_screen(
                ActionMenu(
                    "Manage commands and categories",
                    [
                        Action("new", "New Command"),
                        Action("edit", "Edit Command"),
                        Action("delete", "Delete Command", "error"),
                        Action("new-category", "New Category"),
                        Action("terminal-widgets", "Terminal Widgets"),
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
        elif action == "terminal-widgets":
            self.push_screen(
                ActionMenu("Terminal widgets", self.preview_widget_actions()),
                self.handle_action,
            )
        elif action.startswith("widget-"):
            self.change_preview_widget(action)
        elif action == "edit-toml":
            try:
                if sys.platform not in ("darwin", "win32"):
                    self.set_status(
                        "Opening settings is supported on macOS and Windows."
                    )
                    return
                config.CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
                from command_deck.core.theme import palette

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
                        f"Opened config in your text editor. Save, then use Config → Reload Config: {config.CONFIG_PATH}"
                    )
            except (OSError, RuntimeError, ValueError) as error:
                self.set_status(f"Could not open settings file: {error}")
        elif action in ("settings", "settings-button"):
            self.push_screen(ThemeSettings(self.theme_colors, self.layout_settings))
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

    def preview_widget_actions(self):
        current = list(self.layout_settings["preview_widgets"])
        actions = []
        for widget_id in config.PREVIEW_WIDGET_IDS:
            label = widget_id.title()
            if widget_id not in current:
                actions.append(Action(f"widget-add-{widget_id}", f"Add {label}"))
                continue
            index = current.index(widget_id)
            if index:
                actions.append(Action(f"widget-up-{widget_id}", f"Move {label} up"))
            if index < len(current) - 1:
                actions.append(Action(f"widget-down-{widget_id}", f"Move {label} down"))
            actions.append(Action(f"widget-remove-{widget_id}", f"Remove {label}", "error"))
        return actions

    def action_top_commands(self):
        self.handle_action("recent-history")

    def change_preview_widget(self, action):
        operation, widget_id = action.removeprefix("widget-").split("-", 1)
        widgets = list(self.layout_settings["preview_widgets"])
        if operation == "add" and widget_id not in widgets:
            widgets.append(widget_id)
        elif operation == "remove" and widget_id in widgets:
            widgets.remove(widget_id)
        elif operation in ("up", "down") and widget_id in widgets:
            index = widgets.index(widget_id)
            target = index + (-1 if operation == "up" else 1)
            if 0 <= target < len(widgets):
                widgets[index], widgets[target] = widgets[target], widgets[index]
        else:
            return

        layout = dict(self.layout_settings)
        layout["preview_widgets"] = widgets
        try:
            config.save_theme(self.theme_colors, layout=layout)
        except (OSError, RuntimeError, ValueError) as error:
            self.set_status(f"Could not save terminal widgets: {error}")
            return
        self.apply_layout_settings(layout)
        if self.preview_selection:
            self.preview(*self.preview_selection)
        self.set_status("Terminal widgets saved")

    def action_save_history(self):
        self.handle_action("save-history")
