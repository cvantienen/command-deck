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
            "Open Command Deck through command_hub.py to create its tmux workspace."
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
    name = "command-deck-" + uuid.uuid4().hex[:12]
    directory = str(Path.cwd())
    shell = os.environ.get("SHELL") or "/bin/sh"
    created = tmux(
        "new-session",
        "-d",
        "-s",
        name,
        "-c",
        directory,
        "-P",
        "-F",
        "#{session_id}\t#{pane_id}",
        shlex.join([shell, "-i"]),
    )
    session, pane = created.split("\t")
    try:
        tmux("set-option", "-t", session, OWNER_OPTION, pane)
        tmux("set-option", "-t", session, "destroy-unattached", "off")
        tmux("set-option", "-t", session, "remain-on-exit", "off")
        command = shlex.join(
            [
                "env",
                f"{SESSION_ENV}={session}",
                f"{PANE_ENV}={pane}",
                sys.executable,
                str(Path(__file__).resolve().parents[2] / "command_hub.py"),
                *(
                    ["--no-banner"]
                    if os.environ.get("COMMAND_DECK_NO_BANNER") == "1"
                    else []
                ),
            ]
        )
        tmux(
            "split-window",
            "-b",
            "-v",
            "-l",
            "40%",
            "-t",
            pane,
            "-c",
            directory,
            command,
        )
        if os.environ.get("TMUX"):
            tmux("switch-client", "-t", session)
            return 0
        return subprocess.call(["tmux", "attach-session", "-t", session])
    except BaseException:
        tmux("kill-session", "-t", session)
        raise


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


def application_entry() -> int:
    from command_deck.__main__ import main

    return main()
