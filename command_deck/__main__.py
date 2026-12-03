"""Run Command Deck as a module: ``python -m command_deck``."""

from __future__ import annotations

import os
import sys

from command_deck.shell.terminal import (
    PANE_ENV,
    SCRIPT_PATHS,
    SESSION_ENV,
    owned_session,
    start_workspace,
    tmux,
)


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        from command_deck.shell.menu import main as printed_menu

        return printed_menu()
    if not os.environ.get(SESSION_ENV) or not os.environ.get(PANE_ENV):
        try:
            return start_workspace()
        except RuntimeError as error:
            print(str(error), file=sys.stderr)
            return 1
    session, _ = owned_session()
    try:
        from command_deck.interface.tui import run_tui

        return run_tui()
    finally:
        try:
            owned_session()
            tmux("kill-session", "-t", session)
        except RuntimeError:
            pass
        finally:
            for script in SCRIPT_PATHS:
                script.unlink(missing_ok=True)
            SCRIPT_PATHS.clear()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")
        raise SystemExit(130)
