import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_deck.shell import history
from command_deck.shell import input as inputs


class HistoryTests(unittest.TestCase):
    def test_shell_history_counts_and_parses_zsh_entries(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            history, "shell_history_path", return_value=Path(directory) / "history"
        ), patch.dict("os.environ", {"SHELL": "/bin/zsh"}):
            Path(directory, "history").write_text(
                ": 1720000000:0;git status\n: 1720000001:0;git status\necho ready\n"
            )
            self.assertEqual(
                history.popular_commands(), [("git status", 2), ("echo ready", 1)]
            )
            self.assertEqual(
                history.recent_terminal_commands(2), ["git status", "echo ready"]
            )
            with patch.object(history.Path, "home", return_value=Path(directory)):
                destination = history.save_history_text()
            self.assertEqual(
                destination.read_text(), "git status\ngit status\necho ready\n"
            )
            self.assertEqual(len(history.popular_category()), 2)

    def test_nonpositive_recent_limit_does_not_read_history(self):
        with patch.object(history, "shell_history_path") as source:
            self.assertEqual(history.recent_terminal_commands(0), [])
            self.assertEqual(history.recent_terminal_commands(-1), [])
            source.assert_not_called()

    def test_key_reader_ignores_arrows_and_restores_terminal(self):
        class FakeTerminal:
            def __init__(self):
                self.bytes = iter((b"\x1b", b"[", b"A", b"\r"))
                self.restored = False

            def fileno(self):
                return 9

            def isatty(self):
                return True

            def read(self, _size=-1):
                return next(self.bytes, "")

        stream = FakeTerminal()
        with patch.object(inputs.sys, "platform", "darwin"), patch.object(
            inputs.sys, "stdin", stream
        ), patch("termios.tcgetattr", return_value=[]), patch(
            "termios.tcsetattr",
            side_effect=lambda *_args: setattr(stream, "restored", True),
        ), patch(
            "tty.setraw"
        ), patch.object(
            inputs.select, "select", return_value=([9], [], [])
        ), patch.object(
            inputs.os, "read", side_effect=lambda _fd, _size: next(stream.bytes, b"")
        ), contextlib.redirect_stdout(
            io.StringIO()
        ):
            selected = inputs.read_input("Command: ")
        self.assertEqual(selected, "")
        self.assertTrue(stream.restored)
