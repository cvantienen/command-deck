import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_deck.core import config


class ConfigTests(unittest.TestCase):
    def test_workspace_layout_ranges_require_integers(self):
        for key, minimum, maximum in (
            ("animation_columns", 16, 80),
            ("animation_rotation_seconds", 5, 600),
            ("workspace_shell_percent", 20, 70),
            ("workspace_browser_percent", 20, 70),
        ):
            for value in (minimum, config.DEFAULT_LAYOUT[key], maximum):
                with self.subTest(key=key, value=value):
                    self.assertEqual(config.validate_layout({key: value}), {key: value})
            for value in (minimum - 1, maximum + 1, True, str(minimum), float(minimum)):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(
                    ValueError, key
                ):
                    config.validate_layout({key: value})

    def test_workspace_layout_persists_without_changing_legacy_banner(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "commands.toml"
            saved.write_text(
                config.CONFIG_VERSION
                + '\n[__layout__]\nbanner_height = 12\n[Tools.Sample]\ncommands = ["pwd"]\n'
            )
            with patch.object(config, "CONFIG_PATH", saved):
                layout = config.load_layout()
                self.assertEqual(layout, config.DEFAULT_LAYOUT | {"banner_height": 12})
                layout.update(
                    animation_columns=80,
                    animation_rotation_seconds=5,
                    workspace_shell_percent=70,
                    workspace_browser_percent=20,
                )
                config.save_theme({}, layout=layout)
                config.save_lists(config.load_lists())
                config.save_theme({"primary": "#123456"})
                self.assertEqual(config.load_layout(), layout)
                before = saved.read_bytes()
                for key in (
                    "animation_columns",
                    "animation_rotation_seconds",
                    "workspace_shell_percent",
                    "workspace_browser_percent",
                ):
                    with self.subTest(key=key), self.assertRaises(ValueError):
                        config.save_theme({}, layout=layout | {key: 0})
                    self.assertEqual(saved.read_bytes(), before)
                config.save_theme({}, layout=config.DEFAULT_LAYOUT)
                self.assertNotIn(
                    config.LAYOUT_TABLE, config.tomllib.loads(saved.read_text())
                )

    def test_banner_height_range_validation(self):
        for height in (8, 16, 20):
            self.assertEqual(
                config.validate_layout({"banner_height": height}),
                {"banner_height": height},
            )
        for height in (7, 21, True, "16", 16.0):
            with self.subTest(height=height), self.assertRaises(ValueError):
                config.validate_layout({"banner_height": height})

    def test_layout_preserved_by_command_and_theme_saves(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "commands.toml"
            saved.write_text(
                config.CONFIG_VERSION + '\n[Tools.Sample]\ncommands = ["pwd"]\n'
            )
            with patch.object(config, "CONFIG_PATH", saved):
                config.save_theme(
                    {"primary": "#123456"},
                    layout={
                        "browser_padding_x": 2,
                        "preview_widgets": ["command", "description"],
                    },
                )
                commands = config.load_lists()
                self.assertNotIn(config.LAYOUT_TABLE, commands)
                config.save_lists(commands)
                config.save_theme({"primary": "#abcdef"})
                self.assertEqual(config.load_layout()["browser_padding_x"], 2)
                self.assertEqual(
                    config.load_layout()["preview_widgets"],
                    ["command", "description"],
                )
                before = saved.read_text()
                for invalid in (
                    {"preview_padding_y": 2},
                    {"browser_padding_x": True},
                    {"unknown": 1},
                    {"preview_widgets": ["description", "description"]},
                    {"preview_widgets": ["unknown"]},
                ):
                    with self.assertRaises(ValueError):
                        config.save_theme({}, layout=invalid)
                self.assertEqual(saved.read_text(), before)

    def test_theme_is_preserved_by_command_saves_and_not_loaded_as_a_category(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "commands.toml"
            saved.write_text(
                config.CONFIG_VERSION
                + '\n[__theme__]\nprimary = "#123456"\n[Tools.Sample]\ncommands = ["pwd"]\nnew_window = false\n'
            )
            with patch.object(config, "CONFIG_PATH", saved):
                data = config.load_lists()
                self.assertNotIn("__theme__", data)
                self.assertNotIn("new_window", data["Tools"]["Sample"])
                data["Tools"]["Sample"]["description"] = "Changed"
                config.save_lists(data)
                self.assertEqual(config.load_theme(), {"primary": "#123456"})
                before = saved.read_text()
                config.load_lists()
                self.assertEqual(saved.read_text(), before)

    def test_confirmation_setting_defaults_off_and_requires_boolean(self):
        legacy = {"Tools": {"Example": {"commands": ["pwd"]}}}
        normalized = config.normalize_categories(legacy)
        self.assertFalse(normalized["Tools"]["Example"]["confirm_before_run"])
        legacy["Tools"]["Example"]["confirm_before_run"] = True
        self.assertTrue(
            config.normalize_categories(legacy)["Tools"]["Example"][
                "confirm_before_run"
            ]
        )
        legacy["Tools"]["Example"]["confirm_before_run"] = "yes"
        with self.assertRaisesRegex(ValueError, "boolean launch settings"):
            config.normalize_categories(legacy)

    def test_invalid_theme_is_rejected_without_overwriting_config(self):
        for theme in ({"unknown": "#123456"}, {"primary": "red"}, {"primary": 42}):
            with self.subTest(theme=theme), tempfile.TemporaryDirectory() as directory:
                saved = Path(directory) / "commands.toml"
                saved.write_text(
                    config.CONFIG_VERSION
                    + "\n"
                    + config.tomli_w.dumps({"__theme__": theme})
                )
                before = saved.read_text()
                with patch.object(config, "CONFIG_PATH", saved):
                    with self.assertRaises(RuntimeError):
                        config.load_lists()
                    self.assertEqual(saved.read_text(), before)

    def test_missing_config_is_seeded_once_and_preserves_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            seed = Path(directory) / "seed.toml"
            saved = Path(directory) / "user" / "command_lists.toml"
            seed.write_text(config.tomli_w.dumps({"Development": {}}))
            with patch.object(config, "SEED_CONFIG_PATH", seed), patch.object(
                config, "CONFIG_PATH", saved
            ):
                self.assertEqual(config.load_lists(), {"Development": {}})
                saved.write_text(config.tomli_w.dumps({"My edits": {}}))
                self.assertEqual(config.load_lists(), {"My edits": {}})

    def test_json_migration_preserves_commands_and_toml_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "command_lists.toml"
            legacy = saved.with_suffix(".json")
            data = {
                'Tools.with "quotes"': {
                    "Café": {
                        "description": "Line one\nLine two",
                        "commands": ['printf "hello"', r"echo C:\\files"],
                    }
                },
                "Empty": {},
            }
            expected = {
                'Tools.with "quotes"': {
                    "Café": {
                        **data['Tools.with "quotes"']["Café"],
                        "starting_path": "",
                        "confirm_before_run": False,
                        "status_popup": False,
                    }
                },
                "Empty": {},
            }
            original = json.dumps(data)
            legacy.write_text(original)
            with patch.object(config, "CONFIG_PATH", saved):
                self.assertEqual(config.load_lists(), expected)
                self.assertEqual(config.tomllib.loads(saved.read_text()), expected)
                self.assertEqual(legacy.read_text(), original)
                config.save_lists({"My edits": {}})
                self.assertEqual(config.load_lists(), {"My edits": {}})
                saved.write_text("[unfinished")
                with self.assertRaises(RuntimeError):
                    config.load_lists()

    def test_json_migration_preserves_appearance_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "commands.toml"
            saved.with_suffix(".json").write_text(
                json.dumps(
                    {
                        config.THEME_TABLE: {"primary": "#123456"},
                        config.LAYOUT_TABLE: {"banner_height": 12},
                        "Tools": {},
                    }
                )
            )
            with patch.object(config, "CONFIG_PATH", saved):
                self.assertEqual(config.load_lists(), {"Tools": {}})
                self.assertEqual(config.load_theme(), {"primary": "#123456"})
                self.assertEqual(config.load_layout()["banner_height"], 12)
                self.assertEqual(config.load_lists(), {"Tools": {}})

    def test_missing_seed_returns_the_same_defaults_as_subsequent_loads(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "commands.toml"
            seed = Path(directory) / "missing.toml"
            with patch.object(config, "CONFIG_PATH", saved), patch.object(
                config, "SEED_CONFIG_PATH", seed
            ):
                first = config.load_lists()
                self.assertEqual(first, config.load_lists())
                details = first["Development"]["Foundry Cost Report"]
                self.assertFalse(details["confirm_before_run"])
                self.assertFalse(details["status_popup"])

    def test_invalid_legacy_config_is_not_replaced_with_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "command_lists.toml"
            saved.with_suffix(".json").write_text("{unfinished")
            with patch.object(config, "CONFIG_PATH", saved):
                with self.assertRaises(RuntimeError):
                    config.load_lists()
            self.assertFalse(saved.exists())

    def test_obsolete_settings_are_removed_without_changing_commands(self):
        details = {
            "description": "Keep this",
            "commands": ["pwd"],
            "status_popup": True,
            "confirm_before_run": True,
            "new_window": False,
            "popup_success_text": "old marker",
            "popup_close_on_success": False,
        }
        normalized = config.normalize_categories({"Tools": {"Example": details}})
        cleaned = normalized["Tools"]["Example"]
        self.assertEqual(cleaned["commands"], ["pwd"])
        self.assertTrue(cleaned["status_popup"])
        self.assertTrue(cleaned["confirm_before_run"])
        for key in ("new_window", "popup_success_text", "popup_close_on_success"):
            self.assertNotIn(key, cleaned)
            self.assertIn(key, details)

    def test_normalize_starting_path_requires_text_and_preserves_blank_default(self):
        legacy = {"Tools": {"Example": {"description": "", "commands": ["pwd"]}}}
        normalized = config.normalize_categories(legacy)
        self.assertEqual(normalized["Tools"]["Example"]["starting_path"], "")
        legacy["Tools"]["Example"]["starting_path"] = 5
        with self.assertRaisesRegex(ValueError, "starting path"):
            config.normalize_categories(legacy)
        legacy["Tools"]["Example"]["starting_path"] = "bad\x00path"
        with self.assertRaisesRegex(ValueError, "starting path"):
            config.normalize_categories(legacy)
        legacy["Tools"]["Example"]["starting_path"] = "bad\npath"
        with self.assertRaisesRegex(ValueError, "single-line"):
            config.normalize_categories(legacy)

    def test_load_removes_obsolete_settings_once_and_save_does_not_restore_them(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "command_lists.toml"
            saved.write_text(
                '[Tools.Default]\ncommands = ["pwd"]\nnew_window = false\n'
                'popup_success_text = "done"\npopup_close_on_success = false\n'
            )
            with patch.object(config, "CONFIG_PATH", saved):
                loaded = config.load_lists()
                self.assertIn(config.CONFIG_VERSION, saved.read_text())
                for key in (
                    "new_window",
                    "popup_success_text",
                    "popup_close_on_success",
                ):
                    self.assertNotIn(key, saved.read_text())
                before = saved.read_text()
                self.assertEqual(config.load_lists(), loaded)
                self.assertEqual(saved.read_text(), before)
                loaded["Tools"]["Default"]["new_window"] = False
                config.save_lists(loaded)
                self.assertNotIn("new_window", saved.read_text())
