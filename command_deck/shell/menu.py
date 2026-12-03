"""Command selection, menu navigation, and configuration editing."""

from __future__ import annotations

import sys

from command_deck.core import config
from command_deck.shell import history
from command_deck.core.config import load_lists, save_lists
from command_deck.interface.display import (
    Style,
    paint,
    print_header,
    print_section,
    print_command_menu,
    print_settings,
    show_usage,
    show_saved_commands,
    show_command_help,
)
from command_deck.shell.input import read_input, read_command, pause
from command_deck.shell.terminal import launch_in_terminal
from command_deck.core.variables import resolve_variables, variable_values


def select_command_option(
    categories: dict[str, dict[str, dict[str, object]]], action: str
) -> tuple[str, str] | None:
    categories = {name: entries for name, entries in categories.items() if entries}
    category_names = list(categories)
    if not category_names:
        print(paint("There are no command options yet.", Style.YELLOW))
        return None

    print(paint(f"\n{action} which command option?", Style.BOLD))
    for category in category_names:
        print(paint(f"  {category}", Style.MAGENTA + Style.BOLD))
        for title in categories[category]:
            print(f"      {title}")
    category = read_input("  Category name (or Enter to cancel): ")
    if not category:
        return None
    if category in categories:
        title = read_input("  Command name (or Enter to cancel): ")
        if not title:
            return None
        if title in categories[category]:
            return category, title
    print(paint("That selection is not in the list.", Style.RED))
    return None


def choose_category(categories: dict[str, dict[str, dict[str, object]]]) -> str | None:
    category_names = [name for name in categories if name != history.POPULAR_CATEGORY]
    if not category_names:
        name = read_input("Create first category (e.g. Development): ")
        if not name:
            print(paint("Category name cannot be empty.", Style.RED))
            return None
        categories[name] = {}
        return name
    print(paint("\n  Choose a category:", Style.BOLD))
    for category in category_names:
        print(paint(f"  {category}", Style.MAGENTA + Style.BOLD))
    choice = read_input("  Category name (blank to create a new category): ")
    if not choice:
        name = read_input("New category name: ")
        if not name:
            print(paint("Category name cannot be empty.", Style.RED))
            return None
        if name in categories:
            print(paint("That category already exists.", Style.RED))
            return None
        categories[name] = {}
        return name
    if choice in category_names:
        return choice
    print(paint("Choose a listed category name.", Style.RED))
    return None


def create_category(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    name = read_input("New category name: ")
    if not name:
        print(paint("Category name cannot be empty.", Style.RED))
    elif name in categories:
        print(paint("That category already exists.", Style.RED))
    else:
        categories[name] = {}
        save_lists(categories)
        print(paint(f"✓ Created category {name}.", Style.GREEN))


def create_list(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    category = choose_category(categories)
    if category is None:
        return
    title = read_input("Command title/name: ")
    if not title:
        print(paint("Command title cannot be empty.", Style.RED))
        return
    if title in categories[category]:
        print(paint("That title already exists in this category.", Style.RED))
        return
    description = read_input("Short description: ")
    starting_path = read_input("Optional starting path (blank = current directory): ")
    if "\x00" in starting_path or "\n" in starting_path or "\r" in starting_path:
        print(paint("Starting path must be a single-line path.", Style.RED))
        return
    command = read_command("Shell command: ")
    if command is not None:
        categories[category][title] = {
            "description": description,
            "starting_path": starting_path,
            "commands": [command],
            "new_window": True,
        }
        save_lists(categories)
        print(paint(f"✓ Created {title} in {category}.", Style.GREEN))


def add_command(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    selected = select_command_option(categories, "Add a command to")
    if selected is None:
        return
    category, title = selected
    command = read_command("Shell command to append (it will run after &&): ")
    if command is not None:
        categories[category][title]["commands"].append(command)
        save_lists(categories)
        print(paint(f"✓ Added a command to {title}.", Style.GREEN))


def delete_list(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    selected = select_command_option(categories, "Delete")
    if selected is None:
        return
    category, title = selected
    confirmation = read_input(
        f"Delete {title!r} from {category!r}? Type 'delete' to confirm: "
    )
    if confirmation == "delete":
        del categories[category][title]
        save_lists(categories)
        print(paint(f"✓ Deleted {title}.", Style.GREEN))
    else:
        print(paint("Deletion cancelled.", Style.YELLOW))


def delete_category(categories: dict[str, dict[str, dict[str, object]]]) -> None:
    category_names = list(categories)
    if not category_names:
        print(paint("There are no categories yet.", Style.YELLOW))
        return
    for category in category_names:
        print(f"  {category}")
    category = read_input("Category name to delete: ")
    if category not in categories:
        print(paint("That category selection is invalid.", Style.RED))
        return
    confirmation = read_input(
        f"Delete category {category!r} and all its commands? Type 'delete': "
    )
    if confirmation == "delete":
        del categories[category]
        save_lists(categories)
        print(paint(f"✓ Deleted category {category} and its commands.", Style.GREEN))
    else:
        print(paint("Deletion cancelled.", Style.YELLOW))


def edit_menu() -> None:
    config.last_config_mtime = (
        config.CONFIG_PATH.stat().st_mtime_ns if config.CONFIG_PATH.exists() else None
    )
    while True:
        print_header()
        print_section("SETTINGS & CONFIG", Style.YELLOW)
        print("  C  ✚  Create a command option")
        print("  A  ⤷  Append command to an option (&&)")
        print("  D  ✕  Delete a command option")
        print("  N  ◈  Create a category")
        print("  X  ⌫  Delete a category")
        print("  B  ↩  Back to command menu")
        print(paint(f"\n  Config file: {config.CONFIG_PATH}", Style.DIM))
        try:
            categories = load_lists()
        except RuntimeError as error:
            print(paint(str(error), Style.RED))
            categories = {}
        choice = read_input("\n  Select C/A/D/N/X/B: ").lower()
        if choice == "__reload__":
            continue
        if choice == "c":
            create_list(categories)
        elif choice == "a":
            add_command(categories)
        elif choice == "d":
            delete_list(categories)
        elif choice == "n":
            create_category(categories)
        elif choice == "x":
            delete_category(categories)
        elif choice in ("b", "q"):
            return
        else:
            print(paint("Please choose C, A, D, N, X, or B.", Style.RED))
        pause()


def main() -> int:
    while True:
        try:
            categories = load_lists()
        except RuntimeError as error:
            print(paint(str(error), Style.RED), file=sys.stderr)
            return 1

        print_header()
        print_section("RUN COMMANDS", Style.GREEN)
        if not categories:
            print(paint("  No categories configured yet.", Style.DIM))
        print_command_menu(categories)
        print_settings()
        choice = read_input(
            paint("\n  ❯ Run/Preview or R/V/H/E/Q: ", Style.CYAN + Style.BOLD)
        ).lower()
        if choice == "__reload__" or choice == "r":
            continue
        if choice == "q":
            return 0
        if choice == "h":
            show_usage()
            pause()
            continue
        if choice == "v":
            show_saved_commands(categories)
            pause()
            continue
        if choice == "e":
            edit_menu()
            continue

        if choice not in ("run", "preview"):
            print(paint("Choose Run, Preview, R, V, H, E, or Q.", Style.RED))
            pause()
            continue
        selected = select_command_option(categories, choice.title())
        if selected is None:
            continue
        if choice == "preview":
            show_command_help(categories, *selected)
            pause()
            continue

        for category, title in [selected]:
            if categories[category][title].get("confirm_before_run", False):
                confirmation = read_input(f"Run {title!r}? Type 'y' to confirm: ")
                if confirmation.lower() != "y":
                    print(paint("Launch cancelled.", Style.YELLOW))
                    continue
            try:
                details = categories[category][title]
                if details.get("variables"):
                    values = {}
                    for name, previous in variable_values(details).items():
                        label = details["variables"][name].get("label", name)
                        values[name] = read_input(f"{label} [{previous}]: ") or previous
                    resolved_details = resolve_variables(details, values)
                    config.save_variable_values(category, title, values)
                    launch_in_terminal(
                        {category: {title: resolved_details}}, category, title
                    )
                else:
                    launch_in_terminal(categories, category, title)
            except (RuntimeError, OSError, ValueError) as error:
                print(paint(f"Launch failed: {error}", Style.RED))
                continue
        pause()
