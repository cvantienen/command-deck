import contextlib
import io
import os
import shlex
import shutil
import subprocess
import time
import uuid
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_deck.shell import input as inputs
from command_deck.shell import terminal


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.size_patch = patch.object(
            terminal.shutil,
            "get_terminal_size",
            return_value=os.terminal_size((140, 45)),
        )
        self.size_patch.start()
        self.addCleanup(self.size_patch.stop)
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.state_patch = patch.object(
            terminal.tempfile, "mkdtemp", return_value=self.directory.name
        )
        self.state_patch.start()
        self.addCleanup(self.state_patch.stop)

    def test_small_terminal_creates_workspace_with_usable_ui(self):
        for width, height in ((80, 24), (40, 12), (20, 8)):
            with self.subTest(size=(width, height)), patch.object(
                terminal.shutil, "which", return_value="tmux"
            ), patch.dict(os.environ, {}, clear=True), patch.object(
                terminal.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((width, height)),
            ), patch.object(
                terminal,
                "tmux",
                side_effect=lambda *args: (
                    "$42\t%7" if args[0] == "new-session" else "%8"
                ),
            ), patch.object(
                terminal.subprocess, "call", return_value=0
            ):
                self.assertEqual(terminal.start_workspace(), 0)
                self.assertGreaterEqual(
                    terminal.workspace_ui_height(
                        height, {"workspace_shell_percent": 70}
                    ),
                    4,
                )

    def test_resize_small_workspace_preserves_ui_and_shell(self):
        with patch.object(
            terminal, "owned_session", return_value=("$42", "%7")
        ), patch.object(terminal, "tmux", side_effect=["40 12", ""]) as call:
            terminal.resize_workspace({"workspace_shell_percent": 70})
            self.assertEqual(
                call.call_args.args, ("resize-pane", "-t", "%7", "-y", "7")
            )

    def test_source_entry_creates_workspace_and_inner_entry_cleans_only_owned_session(
        self,
    ):
        with patch.dict("os.environ", {}, clear=True), patch.object(
            terminal.sys.stdin, "isatty", return_value=True
        ), patch.object(terminal.sys.stdout, "isatty", return_value=True), patch(
            "command_deck.__main__.start_workspace", return_value=0
        ) as start:
            from command_deck.__main__ import main

            self.assertEqual(main([]), 0)
            start.assert_called_once()
        with patch.dict(
            "os.environ",
            {
                terminal.SESSION_ENV: "$42",
                terminal.PANE_ENV: "%7",
                "COMMAND_DECK_SHELL_PANE": "%7",
            },
        ), patch(
            "command_deck.__main__.wait_for_terminal_client"
        ) as wait, patch.object(
            terminal.sys.stdin, "isatty", return_value=True
        ), patch.object(
            terminal.sys.stdout, "isatty", return_value=True
        ), patch(
            "command_deck.__main__.owned_session", return_value=("$42", "%7")
        ), patch(
            "command_deck.interface.tui.run_tui", side_effect=KeyboardInterrupt
        ), patch(
            "command_deck.__main__.tmux"
        ) as call:
            from command_deck.__main__ import main

            with self.assertRaises(KeyboardInterrupt):
                main([])
            call.assert_called_once_with("kill-session", "-t", "$42")
            wait.assert_called_once_with("$42")

    def test_removed_banner_modes_are_rejected_without_starting_workspace(self):
        from command_deck.__main__ import main

        for option in ("--banner-only", "--no-banner"):
            with self.subTest(option=option), patch(
                "command_deck.__main__.start_workspace"
            ) as workspace, contextlib.redirect_stderr(io.StringIO()) as output:
                with self.assertRaises(SystemExit) as error:
                    main([option])
                self.assertEqual(error.exception.code, 2)
                self.assertIn("unrecognized arguments", output.getvalue())
                workspace.assert_not_called()

    def test_root_and_module_launchers_support_help_outside_checkout(self):
        root = Path(__file__).resolve().parents[1]
        for arguments, directory in (
            ([str(root / "command_deck.py"), "--help"], tempfile.gettempdir()),
            (["-m", "command_deck", "--help"], str(root)),
        ):
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    [terminal.sys.executable, *arguments],
                    cwd=directory,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=True,
                )
                self.assertIn("Command Deck terminal interface", result.stdout)

    def test_ui_waits_for_attached_terminal_before_startup(self):
        with patch.object(
            terminal, "tmux", side_effect=["0", "0", "1"]
        ) as query, patch.object(terminal.time, "sleep") as sleep:
            terminal.wait_for_terminal_client("$42")
            self.assertEqual(query.call_count, 3)
            self.assertEqual(sleep.call_count, 2)
        with patch.object(terminal, "tmux", return_value="0"), patch.object(
            terminal.time, "monotonic", side_effect=[0, 16]
        ):
            with self.assertRaisesRegex(RuntimeError, "No terminal client"):
                terminal.wait_for_terminal_client("$42")

    def test_workspace_creates_top_ui_and_bottom_shell_with_current_interpreter(self):
        def output(*args, **kwargs):
            return "$42\t%7" if args[0] == "new-session" else ""

        with patch.dict("os.environ", {"SHELL": "/bin/zsh"}, clear=True), patch.object(
            terminal.shutil, "which", return_value="/usr/bin/tmux"
        ), patch.object(terminal, "tmux", side_effect=output) as call, patch.object(
            terminal.subprocess, "call", return_value=0
        ) as attach:
            self.assertEqual(terminal.start_workspace(), 0)
        split = next(c.args for c in call.call_args_list if c.args[0] == "split-window")
        self.assertIn("-b", split)
        self.assertEqual(split[split.index("-l") + 1], "13")
        splits = [c.args for c in call.call_args_list if c.args[0] == "split-window"]
        self.assertEqual(len(splits), 1)
        self.assertIn(terminal.sys.executable, split[-1])
        self.assertIn("COMMAND_DECK_SHELL_PANE=%7", split[-1])
        attach.assert_called_once_with(["tmux", "attach-session", "-t", "$42"])

    def test_workspace_launches_renamed_script_without_removed_modes(self):
        with patch.dict(
            os.environ, {"COMMAND_DECK_NO_BANNER": "1"}, clear=True
        ), patch.object(terminal.shutil, "which", return_value="tmux"), patch.object(
            terminal,
            "tmux",
            side_effect=lambda *args, **kwargs: (
                "$42\t%7" if args[0] == "new-session" else ""
            ),
        ) as calls, patch.object(
            terminal.subprocess, "call", return_value=0
        ):
            terminal.start_workspace()
        split = next(
            call.args for call in calls.call_args_list if call.args[0] == "split-window"
        )
        self.assertEqual(
            shlex.split(split[-1])[-1],
            str(Path(__file__).resolve().parents[1] / "command_deck.py"),
        )

    def test_workspace_failure_cleans_created_session_and_nested_launch_switches(self):
        def output(*args, **kwargs):
            if args[0] == "new-session":
                return "$42\t%7"
            if args[0] == "split-window":
                raise RuntimeError("Cannot split")
            return ""

        with patch.object(terminal.shutil, "which", return_value="tmux"), patch.object(
            terminal, "tmux", side_effect=output
        ) as call:
            with self.assertRaisesRegex(RuntimeError, "Cannot split"):
                terminal.start_workspace()
            self.assertEqual(call.call_args.args, ("kill-session", "-t", "$42"))
        with patch.dict("os.environ", {"TMUX": "existing"}), patch.object(
            terminal.shutil, "which", return_value="tmux"
        ), patch.object(
            terminal,
            "tmux",
            side_effect=lambda *a, **k: (
                "$42\t%7"
                if a[0] == "new-session"
                else "140 45" if a[0] == "display-message" else ""
            ),
        ) as call, patch.object(
            terminal.subprocess, "call"
        ) as attach:
            self.assertEqual(terminal.start_workspace(), 0)
            self.assertEqual(call.call_args.args, ("switch-client", "-t", "$42"))
            attach.assert_not_called()

    def test_missing_tmux_reports_install_instruction(self):
        with patch.object(terminal.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "brew install tmux"):
                terminal.start_workspace()

    def test_literal_command_delivery_and_review_only_paste(self):
        for execute in (False, True):
            with self.subTest(execute=execute), patch.dict(
                "os.environ", {"SHELL": "/bin/zsh"}
            ), patch.object(
                terminal, "owned_session", return_value=("$42", "%7")
            ), patch.object(
                terminal,
                "tmux",
                side_effect=lambda *a, **k: (
                    "zsh\t0\t0" if a[0] == "display-message" else ""
                ),
            ) as call:
                command = "cd -- '/tmp/space dir' && printf '%s' café"
                terminal.paste_into_shell(command, execute=execute)
                load = next(
                    c for c in call.call_args_list if c.args[0] == "load-buffer"
                )
                self.assertEqual(load.kwargs["input"], command)
                self.assertEqual(
                    any(c.args[0] == "send-keys" for c in call.call_args_list), execute
                )
                self.assertIn(
                    unittest.mock.call("select-pane", "-t", "%7"), call.call_args_list
                )

    def test_delivery_rejects_busy_panes_and_control_characters(self):
        for state in ("vim\t0\t0", "zsh\t1\t0", "zsh\t0\t1"):
            with self.subTest(state=state), patch.dict(
                "os.environ", {"SHELL": "/bin/zsh"}
            ), patch.object(
                terminal, "owned_session", return_value=("$42", "%7")
            ), patch.object(
                terminal, "tmux", return_value=state
            ) as call:
                with self.assertRaisesRegex(RuntimeError, "busy"):
                    terminal.paste_into_shell("echo safe", execute=True)
                self.assertEqual(call.call_count, 1)
        with patch.object(
            terminal, "owned_session", return_value=("$42", "%7")
        ), patch.object(terminal, "tmux") as call:
            for command in (
                "echo first\necho second",
                "echo\x1b[201~unsafe",
                "echo\x00",
            ):
                with self.assertRaises(ValueError):
                    terminal.paste_into_shell(command)
            call.assert_not_called()

    def test_ownership_validation_rejects_foreign_session(self):
        with patch.dict(
            "os.environ", {terminal.SESSION_ENV: "$42", terminal.PANE_ENV: "%7"}
        ), patch.object(terminal, "tmux", side_effect=["%8", "$42"]):
            with self.assertRaisesRegex(RuntimeError, "no longer belongs"):
                terminal.owned_session()

    def test_launch_preserves_starting_path_and_saved_commands(self):
        details = {
            "starting_path": "/tmp/folder's files",
            "commands": ["printf 'done'", "pwd"],
        }
        with patch.object(terminal, "paste_into_shell") as paste:
            terminal.launch_in_terminal(
                {"Tools": {"Example": details}}, "Tools", "Example"
            )
        paste.assert_called_once_with(
            "cd -- '/tmp/folder'\"'\"'s files' && printf 'done' && pwd", execute=True
        )

    def test_starting_path_is_used_for_the_actual_shell_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "folder with ' quote"
            path.mkdir()
            command = f"cd -- {terminal.shlex.quote(str(path))} && pwd"
            result = subprocess.run(
                ["/bin/sh", "-c", command],
                text=True,
                capture_output=True,
                check=True,
            )
        self.assertEqual(result.stdout.strip(), str(path))

    def test_multiline_command_runs_private_script_and_cleans_failed_delivery(self):
        details = {"commands": ["export TEST_VALUE=hello\nprintf '%s' \"$TEST_VALUE\""]}
        with patch.object(terminal, "paste_into_shell") as paste:
            terminal.launch_in_terminal(
                {"Tools": {"Example": details}}, "Tools", "Example"
            )
        script = terminal.SCRIPT_PATHS.pop()
        try:
            self.assertEqual(script.stat().st_mode & 0o777, 0o600)
            self.assertIn("export TEST_VALUE", script.read_text())
            self.assertNotIn("\n", paste.call_args.args[0])
            self.assertTrue(paste.call_args.kwargs["execute"])
        finally:
            script.unlink()
        with patch.object(
            terminal, "paste_into_shell", side_effect=RuntimeError("busy")
        ):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                terminal.launch_in_terminal(
                    {"Tools": {"Example": details}}, "Tools", "Example"
                )
        self.assertFalse(terminal.SCRIPT_PATHS)

    @unittest.skipUnless(shutil.which("tmux"), "tmux is not installed")
    def test_real_tmux_delivery_preserves_shell_state_and_review_does_not_execute(self):
        socket = "deck-test-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as directory:

            def isolated(*args, input=None):
                try:
                    return subprocess.run(
                        ["tmux", "-L", socket, "-f", "/dev/null", *args],
                        input=input,
                        text=True,
                        capture_output=True,
                        check=True,
                        timeout=10,
                    ).stdout.strip()
                except subprocess.CalledProcessError as error:
                    raise RuntimeError(error.stderr) from error

            try:
                session, pane = isolated(
                    "new-session",
                    "-d",
                    "-s",
                    "deck",
                    "-P",
                    "-F",
                    "#{session_id}\t#{pane_id}",
                    "-c",
                    directory,
                    "/bin/sh -i",
                ).split("\t")
                isolated("set-option", "-t", session, terminal.OWNER_OPTION, pane)
                time.sleep(0.2)
                with patch.dict(
                    os.environ,
                    {
                        terminal.SESSION_ENV: session,
                        terminal.PANE_ENV: pane,
                        "SHELL": "/bin/sh",
                    },
                ), patch.object(terminal, "tmux", side_effect=isolated):
                    terminal.paste_into_shell("export DECK_VALUE=kept", execute=True)
                    time.sleep(0.1)
                    marker = Path(directory) / "result"
                    terminal.paste_into_shell(
                        f"printf '%s' \"$DECK_VALUE\" > {shlex.quote(str(marker))}",
                        execute=True,
                    )
                    for _ in range(50):
                        if marker.exists():
                            break
                        time.sleep(0.02)
                    self.assertEqual(marker.read_text(), "kept")
                    review = Path(directory) / "review"
                    terminal.paste_into_shell(f"touch {shlex.quote(str(review))}")
                    time.sleep(0.1)
                    self.assertFalse(review.exists())
            finally:
                subprocess.run(
                    ["tmux", "-L", socket, "kill-server"],
                    capture_output=True,
                    timeout=10,
                )

    def test_terminal_input_preserves_unicode(self):
        stream = io.StringIO("Café commands\n")
        stream.isatty = lambda: True
        with patch.object(inputs.sys, "platform", "linux"), patch.object(
            terminal.sys, "stdin", stream
        ), patch.object(
            inputs.select, "select", return_value=([stream], [], [])
        ), contextlib.redirect_stdout(
            io.StringIO()
        ):
            self.assertEqual(inputs.read_input("Name: "), "Café commands")
