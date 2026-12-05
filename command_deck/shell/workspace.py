"""Private, atomic state shared by panes in one owned tmux workspace."""

import json
import os
import tempfile
from pathlib import Path

STATE_ENV = "COMMAND_DECK_STATE_DIR"
ROLE_ENV = "COMMAND_DECK_PANE_ROLE"
STATE_OPTION = "@command-deck-state"


def state_directory():
    value = os.environ.get(STATE_ENV)
    return Path(value) if value else None


def publish_state(state):
    directory = state_directory()
    if directory is None:
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=directory, encoding="utf-8", delete=False
        ) as output:
            temporary = Path(output.name)
            json.dump(state, output, ensure_ascii=False)
        temporary.replace(directory / "view.json")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_state():
    directory = state_directory()
    if directory is None:
        return None
    try:
        return json.loads((directory / "view.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
