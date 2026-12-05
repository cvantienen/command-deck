"""Run Command Deck as a module: ``python -m command_deck``."""

from __future__ import annotations

import argparse
import os
import shutil
import sys

from command_deck.shell.workspace import ROLE_ENV, STATE_OPTION, state_directory
from command_deck.shell.terminal import (
    PANE_ENV,
    SCRIPT_PATHS,
    SESSION_ENV,
    owned_session,
    start_workspace,
    tmux,
    wait_for_terminal_client,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Command Deck terminal interface")
    parser.parse_args(argv)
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
    role = os.environ.get(ROLE_ENV, "browser")
    if role in ("animation", "preview"):
        wait_for_terminal_client(session)
        from command_deck.interface.panes import run_pane

        return run_pane(role)
    try:
        wait_for_terminal_client(session)
        from command_deck.interface.tui import run_tui

        return run_tui()
    finally:
        try:
            owned_session()
            directory = state_directory()
            registered = (
                tmux("show-options", "-qv", "-t", session, STATE_OPTION)
                if directory is not None
                else None
            )
            if directory is not None and registered == str(directory):
                shutil.rmtree(directory, ignore_errors=True)
            for script in SCRIPT_PATHS:
                script.unlink(missing_ok=True)
            SCRIPT_PATHS.clear()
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
