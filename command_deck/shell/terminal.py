"""Dedicated tmux workspaces and command delivery to their interactive shells."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from command_deck.core import config
from command_deck.shell.workspace import ROLE_ENV, STATE_ENV, STATE_OPTION

SESSION_ENV = "COMMAND_DECK_SESSION"
PANE_ENV = "COMMAND_DECK_SHELL_PANE"
OWNER_OPTION = "@command-deck-owner"
SCRIPT_PATHS: list[Path] = []


def tmux(*arguments, input=None):
    try:
        return subprocess.run(
            ["tmux", *arguments],
            input=input,
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        message = getattr(error, "stderr", None) or str(error)
        raise RuntimeError(f"tmux: {message.strip()}") from error


def owned_session():
    session = os.environ.get(SESSION_ENV, "")
    pane = os.environ.get(PANE_ENV, "")
    if not session or not pane:
        raise RuntimeError(
            "Open Command Deck through command_deck.py to create its tmux workspace."
        )
    owner = tmux("show-options", "-qv", "-t", session, OWNER_OPTION)
    actual_session = tmux("display-message", "-p", "-t", pane, "#{session_id}")
    if owner != pane or actual_session != session:
        raise RuntimeError(
            "The Command Deck shell no longer belongs to this workspace."
        )
    return session, pane


def paste_into_shell(command, *, execute=False):
    _, pane = owned_session()
    if any(ord(character) < 32 or ord(character) == 127 for character in command):
        raise ValueError(
            "Commands sent to the shell must be a single line without control characters."
        )
    state = tmux(
        "display-message",
        "-p",
        "-t",
        pane,
        "#{pane_current_command}\t#{pane_in_mode}\t#{pane_dead}",
    ).split("\t")
    shell = Path(os.environ.get("SHELL") or "/bin/sh").name
    shell_names = {shell}
    if shell == "sh":
        shell_names.update(("bash", "dash"))
    if len(state) != 3 or state[0] not in shell_names or state[1:] != ["0", "0"]:
        raise RuntimeError(
            f"The bottom pane is busy or in copy mode ({state[0] if state else 'unknown'}). Return it to a clean shell prompt first."
        )
    buffer = "command-deck-" + uuid.uuid4().hex
    tmux("load-buffer", "-b", buffer, "-", input=command)
    try:
        tmux("paste-buffer", "-b", buffer, "-d", "-p", "-t", pane)
        if execute:
            tmux("send-keys", "-t", pane, "Enter")
        tmux("select-pane", "-t", pane)
    finally:
        try:
            tmux("delete-buffer", "-b", buffer)
        except RuntimeError:
            pass


def wait_for_terminal_client(session):
    deadline = time.monotonic() + 15
    while tmux("display-message", "-p", "-t", session, "#{session_attached}") == "0":
        if time.monotonic() >= deadline:
            raise RuntimeError(
                "No terminal client attached to the Command Deck workspace."
            )
        time.sleep(0.05)


def start_workspace():
    if shutil.which("tmux") is None:
        raise RuntimeError(
            "tmux is required. On macOS, install it with: brew install tmux"
        )
    size = shutil.get_terminal_size()
    if os.environ.get("TMUX"):
        dimensions = tmux("display-message", "-p", "#{window_width} #{window_height}")
        width, height = map(int, dimensions.split())
    else:
        width, height = size.columns, size.lines
    if width < 100 or height < 30:
        raise RuntimeError(
            "The four-pane workspace requires at least 100 columns × 30 rows. "
            "Enlarge the terminal and launch again; the current workspace is unchanged."
        )
    layout = config.load_layout()
    name = "command-deck-" + uuid.uuid4().hex[:12]
    directory = str(Path.cwd())
    shell = os.environ.get("SHELL") or "/bin/sh"
    created = tmux(
        "new-session",
        "-d",
        "-s",
        name,
        "-x",
        str(width),
        "-y",
        str(height),
        "-c",
        directory,
        "-P",
        "-F",
        "#{session_id}\t#{pane_id}",
        shlex.join([shell, "-i"]),
    )
    session, pane = created.split("\t")
    state_dir = None
    try:
        state_dir = Path(tempfile.mkdtemp(prefix="command-deck-workspace-"))
        tmux("set-option", "-t", session, OWNER_OPTION, pane)
        tmux("set-option", "-t", session, "destroy-unattached", "off")
        tmux("set-option", "-t", session, "remain-on-exit", "off")
        tmux("set-option", "-t", session, STATE_OPTION, str(state_dir))
        tmux("set-option", "-t", session, "pane-border-status", "top")
        tmux("set-option", "-t", session, "pane-border-format", " #{pane_title} ")
        tmux("set-option", "-t", session, "mouse", "on")
        tmux("select-pane", "-t", pane, "-T", "Execution shell")

        def pane_command(role):
            return shlex.join(
                [
                    "env",
                    f"{SESSION_ENV}={session}",
                    f"{PANE_ENV}={pane}",
                    f"{STATE_ENV}={state_dir}",
                    f"{ROLE_ENV}={role}",
                    sys.executable,
                    str(Path(__file__).resolve().parents[2] / "command_deck.py"),
                ]
            )

        browser = tmux(
            "split-window",
            "-b",
            "-v",
            "-l",
            f"{100 - layout['workspace_shell_percent']}%",
            "-t",
            pane,
            "-c",
            directory,
            "-P",
            "-F",
            "#{pane_id}",
            pane_command("browser"),
        )
        upper_height = height * (100 - layout["workspace_shell_percent"]) // 100
        animation_height = max(4, min(layout["banner_height"], upper_height - 9))
        animation = tmux(
            "split-window",
            "-b",
            "-v",
            "-l",
            str(animation_height),
            "-t",
            browser,
            "-c",
            directory,
            "-P",
            "-F",
            "#{pane_id}",
            pane_command("animation"),
        )
        preview_width = max(
            30, (width - 1) * (100 - layout["workspace_browser_percent"]) // 100
        )
        preview_width = min(preview_width, width - 31)
        preview = tmux(
            "split-window",
            "-h",
            "-l",
            str(preview_width),
            "-t",
            browser,
            "-c",
            directory,
            "-P",
            "-F",
            "#{pane_id}",
            pane_command("preview"),
        )
        for role, target in (
            ("browser", browser),
            ("preview", preview),
            ("animation", animation),
        ):
            tmux("set-option", "-t", session, f"@command-deck-{role}", target)
        tmux("select-pane", "-t", animation, "-T", "")
        tmux("set-option", "-p", "-t", animation, "pane-border-format", " ")
        tmux("select-pane", "-t", browser, "-T", "Commands · Ctrl+A Settings")
        tmux("select-pane", "-t", preview, "-T", "Description & command")
        tmux("select-pane", "-t", browser)
        if os.environ.get("TMUX"):
            tmux("switch-client", "-t", session)
            return 0
        return subprocess.call(["tmux", "attach-session", "-t", session])
    except BaseException:
        try:
            tmux("kill-session", "-t", session)
        finally:
            if state_dir is not None:
                shutil.rmtree(state_dir, ignore_errors=True)
        raise


def resize_workspace(layout):
    session, shell = owned_session()
    dimensions = tmux(
        "display-message", "-p", "-t", shell, "#{window_width} #{window_height}"
    )
    width, height = map(int, dimensions.split())
    if width < 100 or height < 30:
        raise RuntimeError(
            "Workspace is smaller than 100 columns × 30 rows; enlarge it to change pane sizes."
        )
    panes = {}
    for role in ("animation", "browser", "preview"):
        pane = tmux("show-options", "-qv", "-t", session, f"@command-deck-{role}")
        if (
            not pane
            or tmux("display-message", "-p", "-t", pane, "#{session_id}") != session
        ):
            raise RuntimeError(
                "Workspace pane is missing or belongs to another session."
            )
        panes[role] = pane
    upper_height = height * (100 - layout["workspace_shell_percent"]) // 100
    animation_height = max(4, min(layout["banner_height"], upper_height - 9))
    browser_width = min(
        width - 31, max(30, (width - 1) * layout["workspace_browser_percent"] // 100)
    )
    tmux(
        "resize-pane",
        "-t",
        shell,
        "-y",
        str(max(8, height * layout["workspace_shell_percent"] // 100)),
    )
    tmux("resize-pane", "-t", panes["animation"], "-y", str(animation_height))
    tmux("resize-pane", "-t", panes["browser"], "-x", str(browser_width))


def command_for_details(details: dict[str, object]) -> str:
    """Build the shell command sequence, optionally changing to its starting path."""
    command_parts = []
    starting_path = str(details.get("starting_path", "")).strip()
    if starting_path:
        command_parts.append(f"cd -- {shlex.quote(starting_path)}")
    command_parts.extend(details["commands"])
    return " && ".join(command_parts)


def launch_in_terminal(
    categories: dict[str, dict[str, dict[str, object]]], category: str, title: str
) -> None:
    details = categories[category][title]
    if details.get("variables"):
        raise ValueError("Command variables must be entered before launching")
    command = command_for_details(details)
    if "\n" not in command:
        paste_into_shell(command, execute=True)
        return
    if any(
        ord(character) < 32 and character not in "\n\t" or ord(character) == 127
        for character in command
    ):
        raise ValueError(
            "Multiline scripts cannot contain terminal control characters."
        )
    script = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".sh", prefix="command-deck-", encoding="utf-8", delete=False
        ) as output:
            script = Path(output.name)
            output.write(command + "\n")
        shell = os.environ.get("SHELL") or "/bin/sh"
        invocation = shlex.join([shell, str(script)])
        paste_into_shell(invocation, execute=True)
    except BaseException:
        if script is not None:
            script.unlink(missing_ok=True)
        raise
    SCRIPT_PATHS.append(script)
