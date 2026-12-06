import os
import pty
import fcntl
import struct
import termios
import threading
import shutil
import subprocess
import time
import uuid
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rich.text import Text
from textual.widgets import Static

from command_deck.core import config
from command_deck.interface.panes import WorkspacePane
from command_deck.interface.tui import CommandDeck
from command_deck.shell.workspace import ROLE_ENV, STATE_ENV, publish_state, read_state, send_notification_action
from command_deck.shell import terminal
from tests.deck_test_case import DeckTestCase


class WorkspaceTests(DeckTestCase):
    async def test_notifications_forward_to_animation_and_actions_return_to_browser(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {STATE_ENV: directory, ROLE_ENV: "browser"}
        ):
            browser = CommandDeck()
            with patch.object(browser, "start_docs"), patch.object(browser, "on_screen_resume"):
                async with browser.run_test(notifications=True) as pilot:
                    browser.notify("Forwarded warning", title="Notice", severity="warning", timeout=30)
                    await pilot.pause()
                    entries = read_state()["notifications"]
                    self.assertTrue(any(entry["message"] == "Forwarded warning" for entry in entries))
                    self.assertFalse(list(browser.screen.query("Toast")))
                    entry = next(entry for entry in entries if entry["message"] == "Forwarded warning")
                    animation = WorkspacePane("animation")
                    with patch("command_deck.interface.animation_widget.TerminalAnimation.load_library"):
                        async with animation.run_test(size=(80, 16), notifications=True) as animation_pilot:
                            await animation_pilot.pause()
                            self.assertTrue(animation.screen.query("Toast"))
                            notification = next(item for item in animation._notifications if item.identity == entry["identity"])
                            animation._unnotify(notification)
                            browser.poll_notification_actions()
                            self.assertFalse(any(item.identity == entry["identity"] for item in browser._notifications))
                    from textual.notifications import Notification, Notify
                    preview = WorkspacePane("preview")
                    preview._on_notify(Notify(Notification("Preview error", severity="error")))
                    browser.poll_notification_actions()
                    self.assertTrue(any(item.message == "Preview error" for item in browser._notifications))
                    self.assertFalse(list(preview._notifications))
                    notification = Notification("[@click=app.view_command_output(7)]View output[/]", timeout=float("inf"), markup=True)
                    browser.command_notifications[7] = notification
                    browser._on_notify(Notify(notification))
                    send_notification_action("view", notification.identity)
                    with patch.object(browser, "action_view_command_output") as view:
                        browser.poll_notification_actions()
                        view.assert_called_once_with(7)

    @unittest.skipUnless(shutil.which("tmux"), "tmux is not installed")
    def test_real_four_pane_startup_preview_and_owned_shutdown(self):
        socket = "deck-panes-" + uuid.uuid4().hex
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 140, 0, 0))

        def drain():
            try:
                while os.read(master, 65536):
                    pass
            except OSError:
                pass

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        client = None
        state = None
        root = Path(__file__).resolve().parents[1]

        def isolated(*args, input=None):
            result = subprocess.run(
                ["tmux", "-L", socket, "-f", "/dev/null", *args],
                input=input,
                text=True,
                capture_output=True,
                timeout=10,
            )
            if result.returncode:
                raise RuntimeError(result.stderr)
            return result.stdout.strip()

        def attach(args):
            nonlocal client
            client = subprocess.Popen(
                ["tmux", "-L", socket, "attach-session", "-t", args[-1]],
                stdin=slave,
                stdout=slave,
                stderr=slave,
                env=os.environ | {"TERM": "xterm-256color"},
            )
            return 0

        try:
            with patch.dict(os.environ, {"SHELL": "/bin/sh", "TMUX": ""}), patch.object(
                terminal, "tmux", side_effect=isolated
            ), patch.object(
                terminal.subprocess, "call", side_effect=attach
            ), patch.object(
                terminal.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((140, 45)),
            ):
                terminal.start_workspace()
            session = isolated("list-sessions", "-F", "#{session_id}")
            state = Path(
                isolated("show-options", "-qv", "-t", session, "@command-deck-state")
            )
            for _ in range(150):
                if (state / "view.json").exists():
                    break
                time.sleep(0.1)
            self.assertTrue(
                (state / "view.json").exists(),
                "Browser failed to publish startup state",
            )
            panes = isolated(
                "list-panes", "-t", session, "-F", "#{pane_id}\t#{pane_dead}"
            ).splitlines()
            self.assertEqual(len(panes), 4)
            self.assertTrue(all(line.endswith("\t0") for line in panes))
            animation = isolated(
                "show-options", "-qv", "-t", session, "@command-deck-animation"
            )
            self.assertEqual(
                isolated(
                    "show-options", "-p", "-v", "-t", animation, "pane-border-format"
                ),
                "",
            )
            browser_pane = isolated(
                "show-options", "-qv", "-t", session, "@command-deck-browser"
            )
            self.assertEqual(
                int(
                    isolated("display-message", "-p", "-t", animation, "#{pane_width}")
                ),
                140,
            )
            self.assertLess(
                int(isolated("display-message", "-p", "-t", animation, "#{pane_top}")),
                int(
                    isolated("display-message", "-p", "-t", browser_pane, "#{pane_top}")
                ),
            )
            preview = isolated(
                "show-options", "-qv", "-t", session, "@command-deck-preview"
            )
            for _ in range(50):
                captured = isolated("capture-pane", "-p", "-t", preview)
                if "Command" in captured:
                    break
                time.sleep(0.1)
            self.assertIn("Command", captured)
            shell = isolated(
                "show-options", "-qv", "-t", session, terminal.OWNER_OPTION
            )
            with patch.dict(
                os.environ, {terminal.SESSION_ENV: session, terminal.PANE_ENV: shell}
            ), patch.object(terminal, "tmux", side_effect=isolated):
                terminal.resize_workspace(
                    config.DEFAULT_LAYOUT
                    | {"workspace_shell_percent": 50, "banner_height": 8}
                )
            self.assertGreaterEqual(
                int(isolated("display-message", "-p", "-t", shell, "#{pane_height}")),
                20,
            )
            browser = isolated(
                "show-options", "-qv", "-t", session, "@command-deck-browser"
            )
            time.sleep(1)
            isolated("send-keys", "-t", browser, "C-q")
            for _ in range(100):
                if not state.exists():
                    break
                time.sleep(0.1)
            self.assertFalse(
                state.exists(), "Owned state was not cleaned on browser shutdown"
            )
        finally:
            subprocess.run(
                ["tmux", "-L", socket, "kill-server"], capture_output=True, timeout=10
            )
            if client is not None:
                client.wait(timeout=10)
            os.close(slave)
            reader.join(timeout=2)
            os.close(master)
            if state is not None:
                shutil.rmtree(state, ignore_errors=True)

    async def test_browser_selection_reaches_separate_preview_and_updates_settings(
        self,
    ):
        with patch.dict(
            os.environ, {ROLE_ENV: "browser", STATE_ENV: self.directory.name}
        ):
            browser = CommandDeck()
            async with browser.run_test(size=(45, 25)) as pilot:
                await pilot.pause()
                browser.preview("Development", "Sample")
                state = read_state()
                self.assertEqual(state["selection"], ["Development", "Sample"])
                self.assertFalse(browser.query("#banner"))
                self.assertFalse(browser.query_one("#preview-panel").display)
            preview = WorkspacePane("preview")
            async with preview.run_test(size=(40, 25)) as pilot:
                await pilot.pause()
                self.assertEqual(preview.preview_selection, ("Development", "Sample"))
                self.assertEqual(
                    preview.query_one("#preview-title", Static).render().plain, "Sample"
                )
                state["layout"]["preview_widgets"] = ["description"]
                publish_state(state)
                preview.poll_state()
                self.assertNotIn(
                    "echo demo", preview.query_one("#preview", Static).render().plain
                )
                state["selection"] = None
                publish_state(state)
                preview.poll_state()
                self.assertIsNone(preview.preview_selection)

    def test_atomic_state_is_private_and_incomplete_data_keeps_last_view(self):
        with patch.dict(os.environ, {STATE_ENV: self.directory.name}):
            publish_state({"selection": ["Café", "Demo"]})
            path = Path(self.directory.name) / "view.json"
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(read_state()["selection"][0], "Café")
            path.write_text("{")
            self.assertIsNone(read_state())

    async def test_pane_dialog_zoom_is_owned_and_restored(self):
        from command_deck.interface.dialogs import ActionMenu
        from command_deck.interface.widgets import Action

        with patch.dict(os.environ, {ROLE_ENV: "browser", "TMUX_PANE": "%8"}), patch(
            "command_deck.interface.tui.owned_session", return_value=("$1", "%7")
        ), patch(
            "command_deck.interface.tui.tmux",
            side_effect=lambda *args: "0" if args[0] == "display-message" else "",
        ) as call:
            browser = CommandDeck()
            async with browser.run_test(size=(80, 30)) as pilot:
                await pilot.pause()
                browser.push_screen(ActionMenu("Menu", [Action("example", "Example")]))
                await pilot.pause()
                self.assertIn(
                    unittest.mock.call("resize-pane", "-Z", "-t", "%8"),
                    call.call_args_list,
                )
                browser.pop_screen()
                await pilot.pause()
                with patch(
                    "command_deck.interface.tui.tmux", return_value="1"
                ) as restore:
                    browser._dialog_zoomed = True
                    browser.on_screen_resume()
                    self.assertIn(
                        unittest.mock.call("resize-pane", "-Z", "-t", "%8"),
                        restore.call_args_list,
                    )
