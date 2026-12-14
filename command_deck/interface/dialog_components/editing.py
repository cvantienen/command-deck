"""Command, category, and variable editing dialogs."""

from __future__ import annotations

import tomllib

import tomli_w
from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, Select, Static, TextArea

from command_deck.core.variables import (
    resolve_variables,
    variable_values,
    validate_variables,
)
from command_deck.interface.widgets import FormField
from command_deck.shell import history


class CommandVariables(ModalScreen):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, title, details):
        super().__init__()
        self.command_title = title
        self.details = details
        self.values = variable_values(details)

    def compose(self):
        with Vertical(id="variables-dialog"):
            yield Label(Text(f"Run {self.command_title}"))
            yield Static(
                "Last submitted values are remembered in TOML. Do not enter secrets."
            )
            with VerticalScroll(id="variables-fields"):
                for index, (name, value) in enumerate(self.values.items()):
                    yield Label(
                        Text(self.details["variables"][name].get("label", name))
                    )
                    yield Input(value, id=f"variable-{index}")
            yield Static("", id="variables-error")
            with Horizontal(classes="buttons"):
                yield Button("Continue", variant="success", id="variables-run")
                yield Button("Cancel", id="variables-cancel")

    @on(Button.Pressed)
    def pressed(self, event):
        event.stop()
        if event.button.id == "variables-cancel":
            self.action_cancel()
            return
        values = {
            name: self.query_one(f"#variable-{index}", Input).value
            for index, name in enumerate(self.values)
        }
        try:
            resolve_variables(self.details, values)
        except ValueError as error:
            self.query_one("#variables-error", Static).update(str(error))
            return
        self.dismiss(values)

    def action_cancel(self):
        self.dismiss(None)


class CommandEditor(ModalScreen):
    """Edit an option without changing configuration until Save is pressed."""

    def __init__(self, categories, category="", title="", *, initial_command=""):
        super().__init__()
        self.categories = categories
        self.original = (category, title)
        self.initial_command = initial_command
        self.initial_category = category
        self.details = categories.get(category, {}).get(title, {})

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(
                "✧ Edit command option" if self.details else "✧ New command option"
            )
            available_categories = [
                name for name in self.categories if name != history.POPULAR_CATEGORY
            ]
            yield FormField(
                "Category",
                Select(
                    [(name, name) for name in available_categories],
                    value=self.initial_category
                    or (next(iter(available_categories), Select.BLANK)),
                    prompt="Choose a category",
                    id="category-name",
                    allow_blank=False,
                ),
            )
            yield FormField(
                "Title",
                Input(
                    self.original[1],
                    placeholder="e.g. Start development server",
                    id="command-title",
                ),
            )
            yield FormField(
                "Description",
                Input(
                    self.details.get("description", ""),
                    placeholder="Short description shown in the preview",
                    id="description",
                ),
            )
            yield FormField(
                "Starting path · optional",
                Input(
                    self.details.get("starting_path", ""),
                    placeholder="Blank keeps current directory · /path/to/start/in",
                    id="starting-path",
                ),
            )
            yield Label("Shell commands")
            yield TextArea(
                self.initial_command or "\n".join(self.details.get("commands", [])),
                id="commands",
            )
            yield Checkbox(
                "Confirm before running this command",
                value=self.details.get("confirm_before_run", False),
                id="confirm-before-run",
            )
            yield Checkbox(
                "Run in background · notification and live output, no Terminal",
                value=self.details.get("status_popup", False),
                id="status-popup",
            )
            yield Label(
                "Variables · optional TOML: [ip_address] then label/default/value"
            )
            yield TextArea(
                tomli_w.dumps(self.details.get("variables", {})), id="command-variables"
            )
            yield Static("", id="form-error")
            with Horizontal(classes="buttons"):
                yield Button("Save", variant="success", id="save")
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        if event.button.id == "cancel":
            self.dismiss(None)
            return
        category = self.query_one("#category-name", Select).value
        title = self.query_one("#command-title", Input).value.strip()
        commands = [
            line.strip()
            for line in self.query_one("#commands", TextArea).text.splitlines()
            if line.strip()
        ]
        starting_path = self.query_one("#starting-path", Input).value.strip()
        if "\x00" in starting_path or "\n" in starting_path or "\r" in starting_path:
            self.query_one("#form-error", Static).update(
                "Starting path must be a single-line path."
            )
            return
        if not category or not title or not commands:
            self.query_one("#form-error", Static).update(
                "Category, title, and at least one command are required."
            )
            return
        if (category, title) != self.original and title in self.categories.get(
            category, {}
        ):
            self.query_one("#form-error", Static).update(
                "That command title already exists in this category."
            )
            return
        try:
            variables = tomllib.loads(
                self.query_one("#command-variables", TextArea).text
            )
            validate_variables({"variables": variables, "commands": commands})
        except (ValueError, tomllib.TOMLDecodeError) as error:
            self.query_one("#form-error", Static).update(str(error))
            return
        self.dismiss(
            (
                category,
                title,
                {
                    **({"variables": variables} if variables else {}),
                    "description": self.query_one("#description", Input).value.strip(),
                    "starting_path": starting_path,
                    "commands": commands,
                    "confirm_before_run": self.query_one(
                        "#confirm-before-run", Checkbox
                    ).value,
                    "status_popup": self.query_one("#status-popup", Checkbox).value,
                },
            )
        )


class CategoryEditor(ModalScreen):
    def compose(self) -> ComposeResult:
        with Vertical(id="small-dialog"):
            yield Label("✧ New category")
            yield Input(placeholder="Category name", id="category-name")
            with Horizontal(classes="buttons"):
                yield Button("Create", variant="success", id="save")
                yield Button("Cancel", id="cancel")

    @on(Button.Pressed)
    def handle_button(self, event):
        self.dismiss(
            self.query_one(Input).value.strip() if event.button.id == "save" else None
        )
