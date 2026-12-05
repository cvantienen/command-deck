"""Run Command Deck as a module: ``python -m command_deck``."""

from __future__ import annotations

import argparse
import os
import sys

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
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--banner-only",
        action="store_true",
        help="Play animations in this terminal without creating a tmux workspace",
    )
    modes.add_argument(
        "--no-banner",
        action="store_true",
        help="Hide the animation in the command workspace",
    )
    args = parser.parse_args(argv)
    if args.banner_only:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            print("--banner-only requires an interactive terminal.", file=sys.stderr)
            return 1
        from command_deck.interface.banner_app import run_banner

        return run_banner()
    if args.no_banner:
        os.environ["COMMAND_DECK_NO_BANNER"] = "1"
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
        wait_for_terminal_client(session)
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
