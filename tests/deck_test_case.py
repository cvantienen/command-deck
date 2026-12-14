"""Isolated fixtures shared by Command Deck UI integration tests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_deck.core import config
from command_deck.shell import history
from command_deck.interface.tui import CommandDeck


class DeckTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.path = Path(self.directory.name) / "commands.toml"
        self.data = {
            "Development": {
                "Sample": {
                    "description": "A demo",
                    "starting_path": "",
                    "commands": ["echo demo"],
                    "new_window": True,
                }
            }
        }
        self.path.write_text(config.tomli_w.dumps(self.data))
        self.config_patch = patch.object(config, "CONFIG_PATH", self.path)
        self.popular_patch = patch.object(
            history,
            "popular_category",
            return_value={
                "echo popular": {
                    "description": "Used 3 time(s) in shell history.",
                    "commands": ["echo popular"],
                    "new_window": False,
                }
            },
        )
        self.shell_patch = patch.dict("os.environ", {"SHELL": "/bin/sh", "ENV": ""})
        original_init = CommandDeck.__init__

        def expanded_fixture(app, *, collapse_categories=False):
            original_init(app, collapse_categories=collapse_categories)

        self.categories_patch = patch.object(CommandDeck, "__init__", expanded_fixture)
        self.categories_patch.start()
        from textual.pilot import Pilot
        from command_deck.interface.sections import MAIN_ACTIONS

        original_click = Pilot.click
        action_ids = {"#" + action.id for action in MAIN_ACTIONS}

        async def menu_click(pilot, widget=None, *args, **kwargs):
            if widget in ("#config", "#launch-docs") and not pilot.app.screen.query(
                widget
            ):
                pilot.app.handle_action("settings")
                await pilot.pause()
                from textual.widgets import Select

                pilot.app.screen.query_one("#settings-section", Select).value = "Tools"
                await pilot.pause()
            elif widget == "#new-category" and not pilot.app.screen.query(widget):
                pilot.app.handle_action("manage")
                await pilot.pause()
            if (
                isinstance(widget, str)
                and widget in action_ids
                and not pilot.app.screen.query(widget)
            ):
                await pilot.pause()
                await original_click(pilot, "#options")
                await pilot.pause()
            return await original_click(pilot, widget, *args, **kwargs)

        self.menu_click_patch = patch.object(Pilot, "click", menu_click)
        self.menu_click_patch.start()
        from command_deck.interface.sections import DescriptionBox

        self.stats_patch = patch.object(DescriptionBox, "refresh_stats")
        self.stats_refresh = self.stats_patch.start()
        self.docs_patch = patch.object(CommandDeck, "start_docs")
        self.docs_start = self.docs_patch.start()
        self.shell_patch.start()
        self.config_patch.start()
        self.popular_patch.start()

    def tearDown(self):
        self.stats_patch.stop()
        self.menu_click_patch.stop()
        self.categories_patch.stop()
        self.docs_patch.stop()
        self.shell_patch.stop()
        self.config_patch.stop()
        self.popular_patch.stop()
        self.directory.cleanup()
