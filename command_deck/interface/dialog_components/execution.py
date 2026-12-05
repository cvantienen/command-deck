"""Command execution confirmation and live process status dialogs."""

from __future__ import annotations

import asyncio
import os
import signal
import sys
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static


class ConfirmRun(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "cancel", "Cancel")]

    def __init__(self, title, command):
        super().__init__()
        self.command_title = title
        self.command = command

    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label(f"Run {self.command_title}?")
            yield Static(self.command, id="run-confirm-command")
            with Horizontal(classes="buttons"):
                yield Button("Run", variant="success", id="confirm-run")
                yield Button("Cancel", id="cancel-run")

    @on(Button.Pressed)
    def handle_button(self, event):
        event.stop()
        self.dismiss(event.button.id == "confirm-run")

    def action_cancel(self):
        self.dismiss(False)


class CommandStatus(ModalScreen):
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = []

    SUCCESS_MARKER = b"COMMAND_DECK_SUCCESS"
    FAIL_MARKER = b"COMMAND_DECK_FAIL"
    SUCCESS_DELAY = 2

    def __init__(self, title, command, starting_path=""):
        super().__init__()
        self.command_title = title
        self.command = command
        self.starting_path = starting_path
        self.process = None
        self.worker = None
        self.output = bytearray()
        self.output_limit = 1024 * 1024
        self.success_found = False
        self.fail_found = False
        self.marker_line = bytearray()
        self.marker_line_overflow = False
        self.background = False
        self.status_text = f"🟡 Running {title}…"
        self.output_text = "Waiting for command output…"
        self.finished = False
        self.successful = False
        self.on_update = None

    def update_status(self, status, output):
        self.status_text = status
        self.output_text = output
        if self.is_mounted and self.query("#command-status"):
            self.query_one("#command-status", Label).update(status)
            self.query_one("#command-result", Static).update(output)
            self.call_after_refresh(
                self.query_one("#command-output-scroll").scroll_end, animate=False
            )
        if self.on_update is not None:
            self.on_update(self)

    def compose(self) -> ComposeResult:
        with Vertical(id="status-dialog"):
            yield Label(Text(f"🟡 Running {self.command_title}…"), id="command-status")
            with VerticalScroll(id="command-output-scroll"):
                yield Static(
                    "Waiting for command output…", id="command-result", markup=False
                )
            with Horizontal(classes="buttons"):
                yield Button("Close", id="close-status", disabled=True)

    def on_mount(self):
        if getattr(self, "background", False):
            self.call_after_refresh(self.refresh_output)
        else:
            self.worker = self.run_worker(self.run_command(), exclusive=True)

    def refresh_output(self):
        if not self.is_mounted:
            return
        self.query_one("#command-status", Label).update(self.status_text)
        self.query_one("#command-result", Static).update(self.output_text)
        self.query_one("#close-status", Button).disabled = False
        self.call_after_refresh(
            self.query_one("#command-output-scroll").scroll_end, animate=False
        )

    async def run_command(self):
        try:
            if sys.platform == "win32":
                shell_command = [
                    os.environ.get("COMSPEC", "cmd.exe"),
                    "/c",
                    self.command,
                ]
            else:
                shell_command = [
                    os.environ.get("SHELL", "/bin/sh"),
                    "-lc",
                    self.command,
                ]
            self.process = await asyncio.create_subprocess_exec(
                *shell_command,
                cwd=self.starting_path or None,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env={**os.environ, "TERM": "dumb"},
                start_new_session=sys.platform != "win32",
            )
            await self._read_output()
            text = self.output.decode("utf-8", errors="replace").strip()
            successful = (
                self.process.returncode == 0
                and self.success_found
                and not self.fail_found
            )
            self.finished = True
            self.successful = successful
            if successful:
                self.update_status(
                    f"🟢 {self.command_title} completed successfully",
                    text or "Command finished successfully.",
                )
                if self.is_mounted and self.query("#close-status"):
                    self.query_one("#close-status", Button).disabled = False
                    if not self.background:
                        self.set_timer(self.SUCCESS_DELAY, self._close_success)
                return
            else:
                reason = (
                    f"Command exited with status {self.process.returncode}."
                    if self.process.returncode != 0
                    else (
                        "Script reported COMMAND_DECK_FAIL."
                        if self.fail_found
                        else "Script did not report COMMAND_DECK_SUCCESS."
                    )
                )
                self.update_status(
                    f"🔴 {self.command_title} failed",
                    f"{reason}\n\n{text}" if text else reason,
                )
        except (OSError, ValueError) as error:
            if self.process is not None and self.process.returncode is None:
                self.process.kill()
                await self.process.wait()
            self.finished = True
            self.update_status(f"🔴 {self.command_title} failed", str(error))
        if self.is_mounted and self.query("#close-status"):
            self.query_one("#close-status", Button).disabled = False

    async def _read_output(self):
        while True:
            chunk = await self.process.stdout.read(4096)
            if not chunk:
                break
            self._scan_markers(chunk)
            self.output.extend(chunk)
            if len(self.output) > self.output_limit:
                del self.output[: len(self.output) - self.output_limit]
            preview = self.output.decode("utf-8", errors="replace").strip()
            self.update_status(self.status_text, preview or "Command is running…")
        self._finish_marker_line()
        await self.process.wait()

    def _scan_markers(self, chunk):
        for part in chunk.splitlines(keepends=True):
            if not self.marker_line_overflow:
                self.marker_line.extend(part)
                if len(self.marker_line) > len(self.SUCCESS_MARKER) + 2:
                    self.marker_line.clear()
                    self.marker_line_overflow = True
            if part.endswith(b"\n"):
                self._finish_marker_line()

    def _finish_marker_line(self):
        if not self.marker_line_overflow:
            line = bytes(self.marker_line).rstrip(b"\r\n")
            self.success_found |= line == self.SUCCESS_MARKER
            self.fail_found |= line == self.FAIL_MARKER
        self.marker_line.clear()
        self.marker_line_overflow = False

    async def on_unmount(self):
        if getattr(self, "background", False):
            return
        await self.stop_process()

    async def stop_process(self):
        if self.process is not None and self.process.returncode is None:
            try:
                if sys.platform == "win32":
                    self.process.terminate()
                else:
                    os.killpg(self.process.pid, signal.SIGTERM)
                await asyncio.wait_for(self.process.wait(), timeout=1)
            except asyncio.TimeoutError:
                if sys.platform == "win32":
                    self.process.kill()
                else:
                    os.killpg(self.process.pid, signal.SIGKILL)
                await self.process.wait()
            except ProcessLookupError:
                pass

    def _close_success(self):
        self.dismiss(True)

    @on(Button.Pressed, "#close-status")
    def close(self):
        self.dismiss(self.successful)
