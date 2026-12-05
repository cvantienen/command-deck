import contextlib
import io
import unittest
from unittest.mock import patch

from command_deck.interface import display as hub
from command_deck.shell import history
from command_deck.shell import input as inputs
from command_deck.shell import menu
from command_deck.shell import terminal


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.categories = {
            "Development [literal]": {
                "Example [bold]": {
                    "description": "A literal [link] description",
                    "starting_path": "/tmp/project folder",
                    "commands": ["printf 'hello'", "echo done"],
                    "new_window": True,
                }
            }
        }

    def test_plain_menus_clear_screen_without_decorative_banner(self):
        for entry_point, choice, section in (
            (menu.main, "q", "RUN COMMANDS"),
            (menu.edit_menu, "b", "SETTINGS & CONFIG"),
        ):
            with self.subTest(menu=entry_point.__name__), patch.object(
                menu, "load_lists", return_value={}
            ), patch.object(menu, "read_input", return_value=choice), patch.object(
                menu, "clear_screen"
            ) as clear, patch.object(
                hub, "CONSOLE", None
            ), contextlib.redirect_stdout(
                io.StringIO()
            ) as output:
                entry_point()
            clear.assert_called_once()
            self.assertIn(section, output.getvalue())
            self.assertNotIn("<o", output.getvalue())
            self.assertNotIn("____/", output.getvalue())

    @unittest.skipIf(hub.CONSOLE is None, "Rich is not installed")
    def test_rich_menu_wraps_and_preserves_literal_text(self):
        from rich.console import Console

        output = io.StringIO()
        with patch.object(
            hub, "CONSOLE", Console(file=output, width=45, color_system=None)
        ):
            hub.print_command_menu(self.categories)
        rendered = output.getvalue()
        self.assertIn("Example [bold]", rendered)
        self.assertIn("Start in: /tmp/project folder", rendered)
        self.assertIn("bottom tmux shell", rendered)
        self.assertNotIn("Separate window", rendered)
        self.assertNotIn("11", rendered)

    @unittest.skipIf(hub.CONSOLE is None, "Rich is not installed")
    def test_preview_shows_sequence_without_executing(self):
        from rich.console import Console

        output = io.StringIO()
        with patch.object(
            hub, "CONSOLE", Console(file=output, width=100, color_system=None)
        ), patch.object(terminal.subprocess, "run") as run:
            hub.show_command_help(
                self.categories, "Development [literal]", "Example [bold]"
            )
        self.assertIn(
            "cd -- '/tmp/project folder' && printf 'hello' && echo done",
            output.getvalue(),
        )
        self.assertIn("Start in: /tmp/project folder", output.getvalue())
        self.assertIn("Run target: bottom tmux shell", output.getvalue())
        self.assertNotIn("default profile", output.getvalue())
        run.assert_not_called()

    def test_fallback_menu_and_help(self):
        output = io.StringIO()
        with patch.object(hub, "CONSOLE", None), contextlib.redirect_stdout(output):
            hub.print_command_menu(self.categories)
            hub.show_usage()
        self.assertIn("Example [bold]", output.getvalue())
        self.assertIn("Choose a category and command by name", output.getvalue())
        self.assertNotIn("21 -h", output.getvalue())

    def test_choose_category_excludes_generated_history(self):
        categories = {**self.categories, history.POPULAR_CATEGORY: {}}
        with patch.object(
            menu, "read_input", return_value="Development [literal]"
        ), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(menu.choose_category(categories), "Development [literal]")

    def test_raw_input_preserves_unicode_and_renders_control_sequences(self):
        keys = [bytes([byte]) for byte in "Café".encode()] + [
            b"\x7f",
            b"\x1b",
            b"[",
            b"A",
            b"\r",
        ]
        output = io.StringIO()
        with patch.object(
            inputs.select, "select", return_value=([9], [], [])
        ), patch.object(
            inputs.os, "read", side_effect=keys
        ), contextlib.redirect_stdout(
            output
        ):
            self.assertEqual(inputs._read_keypresses(9), "Caf")
        self.assertIn("Café", output.getvalue())
        self.assertIn("\b \b", output.getvalue())
        self.assertNotIn("11", output.getvalue())
        self.assertNotIn("\\033", output.getvalue())

    def test_plain_menu_honors_run_confirmation_and_handles_launch_errors(self):
        self.categories["Development [literal]"]["Example [bold]"][
            "confirm_before_run"
        ] = True
        with patch.object(
            menu, "load_lists", return_value=self.categories
        ), patch.object(
            menu,
            "read_input",
            side_effect=[
                "11",
                "run",
                "Development [literal]",
                "Example [bold]",
                "n",
                "run",
                "Development [literal]",
                "Example [bold]",
                "y",
                "q",
            ],
        ), patch.object(
            menu, "pause"
        ), patch.object(
            menu, "launch_in_terminal", side_effect=RuntimeError("denied")
        ) as launch, contextlib.redirect_stdout(
            io.StringIO()
        ) as output:
            self.assertEqual(menu.main(), 0)
        launch.assert_called_once_with(
            self.categories, "Development [literal]", "Example [bold]"
        )
        self.assertIn("Choose Run, Preview", output.getvalue())
        self.assertIn("denied", output.getvalue())

    def test_plain_preview_uses_exact_names_without_launching(self):
        with patch.object(
            menu, "load_lists", return_value=self.categories
        ), patch.object(
            menu,
            "read_input",
            side_effect=[
                "preview",
                "Development [literal]",
                "Example [bold]",
                "q",
            ],
        ), patch.object(
            menu, "pause"
        ), patch.object(
            menu, "show_command_help"
        ) as preview, patch.object(
            menu, "launch_in_terminal"
        ) as launch, contextlib.redirect_stdout(
            io.StringIO()
        ):
            self.assertEqual(menu.main(), 0)
        preview.assert_called_once_with(
            self.categories, "Development [literal]", "Example [bold]"
        )
        launch.assert_not_called()

    def test_name_selection_disambiguates_duplicate_command_titles(self):
        categories = {"First": {"Same": {}}, "Second": {"Same": {}}}
        with patch.object(
            menu, "read_input", side_effect=["Second", "Same"]
        ), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                menu.select_command_option(categories, "Run"), ("Second", "Same")
            )
        with patch.object(
            menu, "read_input", return_value="21"
        ), contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(menu.select_command_option(categories, "Run"))

    def test_help_shortcut_does_not_launch(self):
        with patch.object(
            menu, "load_lists", return_value=self.categories
        ), patch.object(menu, "read_input", side_effect=["h", "q"]), patch.object(
            menu, "pause"
        ), patch.object(
            menu, "show_usage"
        ) as guide, patch.object(
            menu, "launch_in_terminal"
        ) as launch, contextlib.redirect_stdout(
            io.StringIO()
        ):
            self.assertEqual(menu.main(), 0)
        guide.assert_called_once()
        launch.assert_not_called()
