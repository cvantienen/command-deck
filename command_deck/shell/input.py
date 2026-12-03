"""Terminal input with configuration-change detection."""

from __future__ import annotations

import codecs
import os
import select
import sys

from command_deck.core import config
from command_deck.interface.display import Style, paint


def read_input(prompt: str) -> str:
    try:
        if not sys.stdin.isatty():
            return input(prompt).strip()
        print(prompt, end="", flush=True)
        if (
            sys.platform == "darwin"
            and hasattr(sys.stdin, "isatty")
            and sys.stdin.isatty()
        ):
            import termios
            import tty

            descriptor = sys.stdin.fileno()
            previous_mode = termios.tcgetattr(descriptor)
            try:
                tty.setraw(descriptor)
                return _read_keypresses(descriptor)
            finally:
                termios.tcsetattr(descriptor, termios.TCSADRAIN, previous_mode)
        while True:
            ready, _, _ = select.select([sys.stdin], [], [], 1)
            if ready:
                line = sys.stdin.readline()
                return line.strip() if line else "q"
            if config.CONFIG_PATH.exists():
                try:
                    mtime = config.CONFIG_PATH.stat().st_mtime_ns
                    if mtime != config.last_config_mtime:
                        config.last_config_mtime = mtime
                        try:
                            config.load_lists()
                        except RuntimeError as error:
                            print(
                                paint(
                                    f"\nConfig changed but is invalid: {error}",
                                    Style.RED,
                                )
                            )
                            continue
                        print(
                            paint("\n↻ Config changed — reloading menu…", Style.GREEN)
                        )
                        return "__reload__"
                except OSError:
                    continue
    except EOFError:
        return "q"


def _read_keypresses(descriptor: int) -> str:
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    current_line = ""
    config_mtime = config.last_config_mtime
    while True:
        ready, _, _ = select.select([descriptor], [], [], 0.5)
        if not ready:
            if config.CONFIG_PATH.exists():
                try:
                    mtime = config.CONFIG_PATH.stat().st_mtime_ns
                    if mtime != config_mtime:
                        try:
                            config.load_lists()
                        except RuntimeError as error:
                            print(
                                paint(
                                    f"\nConfig changed but is invalid: {error}",
                                    Style.RED,
                                )
                            )
                            config_mtime = mtime
                            continue
                        print(
                            paint("\n↻ Config changed — reloading menu…", Style.GREEN)
                        )
                        return "__reload__"
                except OSError:
                    pass
            continue

        character = os.read(descriptor, 1)
        if not character or character in (b"\r", b"\n"):
            print()
            return current_line.strip()
        if character == b"\x03":
            raise KeyboardInterrupt
        if character == b"\x1b":
            sequence = os.read(descriptor, 1)
            if sequence == b"[":
                os.read(descriptor, 1)
            continue
        if character in (b"\x7f", b"\x08"):
            if current_line:
                current_line = current_line[:-1]
                print("\b \b", end="", flush=True)
            continue
        text = decoder.decode(character)
        current_line += text
        print(text, end="", flush=True)


def read_command(prompt: str) -> str | None:
    command = read_input(prompt)
    if not command:
        print(paint("A command cannot be empty.", Style.RED))
        return None
    if "\n" in command or "\r" in command:
        print(paint("Enter one command per line.", Style.RED))
        return None
    return command


def pause() -> None:
    read_input(paint("\nPress Enter to continue… ", Style.DIM))
