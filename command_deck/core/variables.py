"""Validated, shell-quoted command templates and remembered input values."""

import copy
import re
import shlex

PLACEHOLDER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")


def validate_variables(details):
    variables = details.get("variables", {})
    if not isinstance(variables, dict):
        raise ValueError("variables must be a table of named input fields")
    for name, field in variables.items():
        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*", name
        ):
            raise ValueError(
                "Variable names must contain letters, digits, or underscores"
            )
        if not isinstance(field, dict) or any(
            key not in {"label", "default", "value"} for key in field
        ):
            raise ValueError(
                f"Variable {name!r} needs label, default, and/or value text"
            )
        for value in field.values():
            if not isinstance(value, str) or any(
                character in value for character in "\x00\n\r"
            ):
                raise ValueError(f"Variable {name!r} must contain single-line text")
    for command in details.get("commands", []):
        for match in PLACEHOLDER.finditer(command):
            name = match[1]
            if name not in variables:
                raise ValueError(f"Undefined command variable: {name}")
            if (match.start() and not command[match.start() - 1].isspace()) or (
                match.end() < len(command) and not command[match.end()].isspace()
            ):
                raise ValueError(
                    "Use each {{variable}} as a standalone, unquoted shell argument"
                )
        if variables:
            try:
                tokens = shlex.split(command)
            except ValueError as error:
                raise ValueError(
                    f"Invalid variable command quoting: {error}"
                ) from error
            starts = {
                match.start(): match[0] for match in PLACEHOLDER.finditer(command)
            }
            quote = None
            escaped = False
            for position, character in enumerate(command):
                if position in starts and (
                    quote is not None or starts[position] not in tokens
                ):
                    raise ValueError(
                        "Variables cannot appear inside quoted strings or shell scripts"
                    )
                if escaped:
                    escaped = False
                elif character == "\\" and quote != "'":
                    escaped = True
                elif character in "\"'":
                    if quote is None:
                        quote = character
                    elif quote == character:
                        quote = None
    return variables


def variable_values(details):
    return {
        name: field.get("value", field.get("default", ""))
        for name, field in validate_variables(details).items()
    }


def resolve_variables(details, values):
    variables = validate_variables(details)
    if set(values) != set(variables):
        raise ValueError("Provide a value for every configured variable")
    for name, value in values.items():
        if (
            not isinstance(value, str)
            or not value.strip()
            or any(character in value for character in "\x00\n\r")
        ):
            raise ValueError(f"Enter a non-empty, single-line value for {name}")
    resolved = copy.deepcopy(details)
    resolved["commands"] = [
        PLACEHOLDER.sub(lambda match: shlex.quote(values[match[1]]), command)
        for command in details["commands"]
    ]
    resolved.pop("variables", None)
    return resolved
