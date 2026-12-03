import shlex
import unittest

from command_deck.core.variables import resolve_variables, validate_variables


class VariableTests(unittest.TestCase):
    def test_values_are_single_arguments_and_replacements_are_not_recursive(self):
        value = "space ' quote; $(echo unsafe) {{item}}"
        details = {
            "commands": ["echo {{item}} {{item}}"],
            "variables": {"item": {"default": "old"}},
        }
        result = resolve_variables(details, {"item": value})
        self.assertEqual(shlex.split(result["commands"][0]), ["echo", value, value])
        self.assertEqual(details["commands"], ["echo {{item}} {{item}}"])

    def test_invalid_fields_and_unsafe_template_contexts_are_rejected(self):
        for command in [
            "echo {{missing}}",
            "echo '{{item}}'",
            'echo "{{item}}"',
            "echo --value={{item}}",
            'sh -c "echo {{item}} "',
        ]:
            with self.subTest(command=command), self.assertRaises(ValueError):
                validate_variables({"commands": [command], "variables": {"item": {}}})
        for value in ["", "\nvalue", "nul\x00"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                resolve_variables(
                    {"commands": ["echo {{item}}"], "variables": {"item": {}}},
                    {"item": value},
                )
