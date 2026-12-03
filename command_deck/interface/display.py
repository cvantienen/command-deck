"""Rich rendering and plain-terminal presentation."""

from __future__ import annotations

import shlex
import sys

from command_deck.core import config

try:
    from rich.console import Console, Group
    from rich.panel import Panel
    from rich.syntax import Syntax
    from rich.table import Table
    from rich.text import Text
except ImportError:
    CONSOLE = None
else:
    CONSOLE = Console(highlight=False)


class Style:
    enabled = sys.stdout.isatty()
    RESET = "\033[0m" if enabled else ""
    CYAN = "\033[96m" if enabled else ""
    BLUE = "\033[94m" if enabled else ""
    MAGENTA = "\033[95m" if enabled else ""
    GREEN = "\033[92m" if enabled else ""
    YELLOW = "\033[93m" if enabled else ""
    RED = "\033[91m" if enabled else ""
    DIM = "\033[2m" if enabled else ""
    BOLD = "\033[1m" if enabled else ""
    BIG = "\033[1m\033[4m" if enabled else ""


def paint(text: str, color: str) -> str:
    return f"{color}{text}{Style.RESET}"


PALETTE = (
    "#c6a0d8",
    "#d0a1ce",
    "#d9a4bd",
    "#dfa9ad",
    "#e0b19f",
    "#ddbc98",
    "#d4c89b",
    "#c5d0a6",
    "#afd1b5",
    "#9acfc6",
    "#96cbd6",
    "#9cc2df",
    "#acb7df",
    "#bdacdc",
    "#c6a0d8",
)


def gradient_color(position: int, width: int) -> tuple[int, int, int]:
    progress = position / max(width - 1, 1) * (len(PALETTE) - 1)
    start = min(int(progress), len(PALETTE) - 2)
    fraction = progress - start
    first = tuple(int(PALETTE[start][offset : offset + 2], 16) for offset in (1, 3, 5))
    second = tuple(
        int(PALETTE[start + 1][offset : offset + 2], 16) for offset in (1, 3, 5)
    )
    return tuple(round(a + (b - a) * fraction) for a, b in zip(first, second))


def rainbow(text: str) -> str:
    if not Style.enabled:
        return text
    colored = []
    for index, character in enumerate(text):
        red, green, blue = gradient_color(index, len(text))
        colored.append(f"\033[38;2;{red};{green};{blue}m{character}")
    return "".join(colored) + Style.RESET


def clear_screen() -> None:
    if sys.stdout.isatty():
        print("\033[2J\033[H", end="")


def print_header() -> None:
    clear_screen()
    width = max(4, min(CONSOLE.width if CONSOLE is not None else 46, 100))
    lines = [
        line[:width] for line in (
            r"       __       __       __       __",
            r"  ____/  \_____/  \_____/  \_____/  \___",
            r" <o___   /     \__/     \__/     \__/   `--<",
        )
    ]
    neon = ("#ff00ff", "#ff1493", "#ff8000", "#ffff00", "#00ff80", "#00ffff", "#4080ff")

    if CONSOLE is not None:
        header = Text()
        for row, line in enumerate(lines):
            for column, character in enumerate(line):
                color = neon[column * len(neon) // max(1, len(line))]
                header.append(character, style=f"bold {color}")
            if row < len(lines) - 1:
                header.append("\n")
        CONSOLE.print(header)
    else:
        for line in lines:
            print(rainbow(line))


def print_section(title: str, color: str) -> None:
    if CONSOLE is not None:
        CONSOLE.rule(Text(title, style=f"bold {PALETTE[0]}"), style=f"dim {PALETTE[0]}")
    else:
        print(paint(f"\n  ━━ {title} ━━━━━━━━━━━━━━━━━━━━", color + Style.BIG))


def print_command_menu(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    colors = PALETTE[::2]
    categories = {
        name: entries
        for name, entries in categories.items()
        if name != "Popular Terminal Commands"
    }
    for index, (category, entries) in enumerate(categories.items()):
        if CONSOLE is None:
            print(paint(f"\n  {category}", Style.MAGENTA + Style.BOLD))
            for title, details in entries.items():
                print(f"    {title}\n        {details['description']}")
                if details.get("starting_path"):
                    print(f"        ⌂ Start in: {details['starting_path']}")
            continue
        color = colors[index % len(colors)]
        table = Table.grid(padding=(0, 2), expand=True)
        table.add_column(ratio=1)
        for title, details in entries.items():
            label = Text(title, style="bold")
            label.append(
                "\n" + (details["description"] or "No description yet"), style="dim"
            )
            if details.get("starting_path"):
                label.append(
                    "\n⌂ Start in: " + details["starting_path"], style="dim cyan"
                )
            label.append(
                "\n↗ Separate window • default profile",
                style=color,
            )
            table.add_row(label)
            table.add_row(Text(""))
        if not entries:
            table.add_row(Text("No command options yet", style="dim"))
        CONSOLE.print(
            Panel(
                table,
                title=Text(category, style=f"bold {color}"),
                border_style=color,
                padding=(1, 2),
                title_align="left",
            )
        )


def print_settings() -> None:
    text = "Run  ·  Preview  ·  R  Refresh  ·  V  View commands  ·  H  Help  ·  E  Edit  ·  Q  Quit"
    if CONSOLE is None:
        print(paint(text, Style.YELLOW + Style.BOLD))
        print(f"  Config: {config.CONFIG_PATH}")
    else:
        CONSOLE.print(
            Panel(
                Group(
                    Text(text, style="bold yellow"),
                    Text(f"Config: {config.CONFIG_PATH}", style="dim"),
                ),
                title="SETTINGS & CONFIG",
                border_style="yellow",
                padding=(1, 2),
            )
        )


def show_usage() -> None:
    text = (
        "Run      Choose a category and command by their exact names to launch\n"
        "Preview  Choose a category and command by name without running it\n"
        "R        Reload the saved TOML configuration\n"
        "V        Inspect all saved command lists\n"
        "E        Create/delete categories or edit command lists\n"
        "Q        Quit\n\n"
        "Save manual TOML edits to refresh the menu automatically.\n"
        "Only run shell commands you trust. Launching does not verify completion."
    )
    if CONSOLE is None:
        print(text)
    else:
        CONSOLE.print(
            Panel(Text(text), title="QUICK GUIDE", border_style="cyan", padding=(1, 2))
        )


def show_saved_commands(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    print_section("RUN COMMANDS · SAVED DETAILS", Style.BLUE)
    if not any(categories.values()):
        print(paint("    No command lists saved yet.", Style.YELLOW))
        return

    for category, entries in categories.items():
        print(paint(f"\n  {category}", Style.MAGENTA + Style.BOLD))
        for title in entries:
            show_command_help(categories, category, title)


def show_command_help(
    categories: dict[str, dict[str, dict[str, object]]],
    category: str,
    title: str,
    *,
    command: str | None = None,
) -> None:
    details = categories[category][title]
    command = command or " && ".join(details["commands"])
    preview_command = command
    if details.get("starting_path"):
        preview_command = (
            f"cd -- {shlex.quote(str(details['starting_path']))} && " + command
        )
    if CONSOLE is not None:
        window_mode = "Separate window • default profile"
        CONSOLE.print(
            Panel(
                Group(
                    Text(details["description"] or "No description yet", style="dim"),
                    (
                        Text(f"⌂ Start in: {details['starting_path']}", style="cyan")
                        if details.get("starting_path")
                        else Text("")
                    ),
                    Syntax(
                        preview_command,
                        "bash",
                        theme="monokai",
                        word_wrap=True,
                        background_color="default",
                    ),
                    Text(window_mode, style="cyan"),
                ),
                title=Text(f"{category} / {title}", style="bold"),
                border_style="cyan",
                padding=(1, 2),
            )
        )
        return
    print(paint(f"\n  Commands for {title} ({category}):", Style.BLUE + Style.BOLD))
    if details.get("starting_path"):
        print(f"  Starting path: {details['starting_path']}")
    for index, command in enumerate(details["commands"]):
        marker = "▶" if index == 0 else "&&"
        print(f"    {paint(marker, Style.YELLOW + Style.BOLD)}  {command}")
    print(paint("  Run target: bottom tmux shell", Style.DIM))
