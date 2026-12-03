"""Shell-history browsing and export for Command Deck."""

from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path

POPULAR_CATEGORY = "Popular Terminal Commands"


def shell_history_path() -> Path:
    shell = Path(os.environ.get("SHELL", "/bin/zsh")).name
    if shell == "zsh":
        return Path(os.environ.get("HISTFILE", Path.home() / ".zsh_history"))
    if shell == "bash":
        return Path(os.environ.get("HISTFILE", Path.home() / ".bash_history"))
    return Path(os.environ.get("HISTFILE", Path.home() / ".zsh_history"))


def _parse_history_line(line: str) -> str:
    if Path(os.environ.get("SHELL", "/bin/zsh")).name == "zsh":
        line = re.sub(r"^:?\s*\d+:\d+;", "", line)
    command = line.strip()
    return "" if not command or command.startswith("#") else command


def popular_commands(limit: int = 10) -> list[tuple[str, int]]:
    path = shell_history_path()
    try:
        contents = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    commands = []
    for line in contents.splitlines():
        command = _parse_history_line(line)
        if command:
            commands.append(command)
    return Counter(commands).most_common(limit)


def recent_terminal_commands(limit: int = 10) -> list[str]:
    if limit <= 0:
        return []
    path = shell_history_path()
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    recent = []
    for line in lines:
        command = _parse_history_line(line)
        if command:
            recent.append(command)
    return recent[-limit:]


def popular_category(limit: int = 10) -> dict[str, dict[str, object]]:
    entries = {}
    for command, count in popular_commands(limit):
        title = command.splitlines()[0][:60] or "Terminal command"
        base_title = title
        suffix = 2
        while title in entries:
            title = f"{base_title} ({suffix})"
            suffix += 1
        entries[title] = {
            "description": f"Used {count} time(s) in shell history.",
            "commands": [command],
            "new_window": False,
        }
    return entries


def save_history_text() -> Path:
    source = shell_history_path()
    contents = source.read_text(encoding="utf-8", errors="replace")
    commands = [
        command
        for line in contents.splitlines()
        if (command := _parse_history_line(line))
    ]
    destination = Path.home() / "Desktop" / "terminal_history.txt"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(commands) + "\n", encoding="utf-8")
    return destination

