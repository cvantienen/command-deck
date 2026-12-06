"""Private, atomic state shared by panes in one owned tmux workspace."""

import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4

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


def send_notification_action(action, identity, notification=None):
    directory = state_directory()
    if directory is None:
        return
    with tempfile.NamedTemporaryFile("w", dir=directory, encoding="utf-8", delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump({"action": action, "identity": identity, "notification": notification}, output)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    temporary.replace(directory / f"notification-action-{uuid4().hex}.json")


def read_notification_actions():
    directory = state_directory()
    if directory is None:
        return []
    actions = []
    for path in directory.glob("notification-action-*.json"):
        try:
            action = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(action, dict):
                actions.append(action)
        except (OSError, ValueError):
            continue
        finally:
            path.unlink(missing_ok=True)
    return actions


def read_state():
    directory = state_directory()
    if directory is None:
        return None
    try:
        return json.loads((directory / "view.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
