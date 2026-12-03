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
        self.directory = tempfile.TemporaryDirectory()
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
        self.docs_patch = patch.object(CommandDeck, "start_docs")
        self.docs_start = self.docs_patch.start()
        self.shell_patch.start()
        self.config_patch.start()
        self.popular_patch.start()

    def tearDown(self):
        self.docs_patch.stop()
        self.shell_patch.stop()
        self.config_patch.stop()
        self.popular_patch.stop()
        self.directory.cleanup()
