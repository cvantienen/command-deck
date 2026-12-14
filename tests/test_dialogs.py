import tempfile
from pathlib import Path
from unittest.mock import patch

from textual.geometry import Region
from textual.widgets import Button, Checkbox, Input, Label, Select, Static, TextArea

from command_deck.core import config
from command_deck.shell import history
from command_deck.core import theme as deck_theme
from command_deck.interface.tui import CommandDeck


from tests.deck_test_case import DeckTestCase


class DialogTests(DeckTestCase):
    async def test_settings_sections_cancel_reset_empty_save_and_boundaries(self):
        app = CommandDeck()
        async with app.run_test(size=(70, 24)) as pilot:
            await pilot.click("#options")
            ids = {button.id for button in app.screen.query("#menu-options Button")}
            self.assertFalse(
                ids & {"config", "launch-docs", "new-category", "terminal-widgets"}
            )
            await pilot.click("#settings")
            screen = app.screen
            screen.query_one("#settings-section", Select).value = "Preview Sections"
            await pilot.pause()
            self.assertFalse(screen.query_one("#settings-editor").display)
            self.assertTrue(screen.query_one("#widget-up-description", Button).disabled)
            self.assertTrue(screen.query_one("#widget-down-command", Button).disabled)
            await pilot.click("#widget-remove-description")
            await pilot.click("#widget-remove-command")
            await pilot.pause()
            self.assertEqual(app.layout_settings["preview_widgets"], [])
            self.assertEqual(
                config.load_layout()["preview_widgets"], ["description", "command"]
            )
            await pilot.click("#theme-cancel")
            await pilot.pause()
            self.assertEqual(
                app.layout_settings["preview_widgets"], ["description", "command"]
            )
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Preview Sections"
            await pilot.pause()
            await pilot.click("#widget-remove-description")
            app.screen.query_one("#sections-reset").scroll_visible(animate=False)
            await pilot.pause()
            await pilot.click("#sections-reset")
            await pilot.pause()
            self.assertEqual(
                app.layout_settings["preview_widgets"], ["description", "command"]
            )
            await pilot.click("#widget-remove-description")
            await pilot.click("#widget-remove-command")
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_layout()["preview_widgets"], [])
            self.assertEqual(
                config.load_lists()["Development"]["Sample"]["commands"], ["echo demo"]
            )

    async def test_settings_tools_restore_draft_before_config_and_docs_keep_it(self):
        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("ctrl+a")
            screen = app.screen
            screen.query_one("#settings-preset", Select).value = "Ocean"
            screen.query_one("#settings-section", Select).value = "Tools"
            await pilot.pause()
            await pilot.click("#launch-docs")
            self.docs_start.assert_any_call(open_browser=True)
            self.assertIs(app.screen, screen)
            self.assertEqual(app.theme_colors["background"], "#0b1825")
            await pilot.click("#config")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())
            self.assertEqual(
                {button.id for button in app.screen.query(Button)},
                {"edit-toml", "refresh", "cancel"},
            )
            self.assertEqual(config.load_theme(), {})

    async def test_dark_presets_replace_complete_palette_and_preserve_transparency(
        self,
    ):
        from command_deck.interface.dialogs import ThemeSettings

        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            screen = app.screen
            for name in ThemeSettings.PRESETS:
                screen.query_one("#settings-preset", Select).value = name
                await pilot.pause()
                colors = app.theme_colors
                self.assertEqual(colors, ThemeSettings.preset_colors(name))
                self.assertNotEqual(colors["text"], deck_theme.DEFAULT_COLORS["text"])
                self.assertEqual(colors["preview_text"], colors["text"])
                self.assertEqual(colors["dialog_background"], colors["background"])
                self.assertEqual(colors["preview_border"], colors["accent"])
                self.assertEqual(
                    screen.query_one("#settings-dialog").styles.background.a, 0
                )
                self.assertEqual(
                    app.screen_stack[0].query_one("#preview-card").styles.background.a,
                    0,
                )
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(
                deck_theme.palette(config.load_theme()),
                ThemeSettings.preset_colors("High contrast"),
            )

    async def test_workspace_settings_preview_save_reset_cancel_and_resize(self):
        app = CommandDeck()
        changes = {
            "animation_rotation_seconds": 120,
            "workspace_shell_percent": 55,
        }
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            screen = app.screen
            screen.query_one("#settings-section", Select).value = "Workspace"
            await pilot.pause()
            self.assertFalse(screen.query_one("#settings-editor").display)
            self.assertIn(
                "update live",
                str(screen.query_one("#settings-workspace-help").render()),
            )
            for key, value in changes.items():
                screen.query_one(f"#layout-{key.replace('_', '-')}", Select).value = (
                    value
                )
            await pilot.pause()
            self.assertEqual(app.layout_settings, config.DEFAULT_LAYOUT | changes)
            self.assertEqual(config.load_layout(), config.DEFAULT_LAYOUT)
            await pilot.resize_terminal(70, 24)
            await pilot.pause()
            control = screen.query_one("#layout-workspace-shell-percent", Select)
            control.scroll_visible(animate=False)
            await pilot.pause()
            self.assertTrue(control.is_on_screen)
            self.assertLessEqual(control.region.right, 70)
            for selector in ("#theme-save", "#theme-cancel"):
                self.assertTrue(screen.query_one(selector).is_on_screen)
                self.assertLessEqual(screen.query_one(selector).region.bottom, 24)
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_layout(), config.DEFAULT_LAYOUT | changes)
            self.assertEqual(
                config.load_lists()["Development"]["Sample"]["commands"], ["echo demo"]
            )
            await pilot.press("ctrl+a")
            screen = app.screen
            screen.query_one("#settings-section", Select).value = "Workspace"
            await pilot.pause()
            screen.query_one("#workspace-reset", Button).focus()
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.layout_settings, config.DEFAULT_LAYOUT)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.layout_settings, config.DEFAULT_LAYOUT | changes)
            self.assertEqual(config.load_layout(), config.DEFAULT_LAYOUT | changes)

    async def test_appearance_invalid_direct_save_preserves_file_and_draft(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            screen = app.screen
            screen.query_one("#theme-primary", Input).value = "#123456"
            await pilot.pause()
            screen.query_one("#theme-primary", Input).value = "#123"
            await pilot.pause()
            before = self.path.read_bytes()
            with patch.object(config, "save_theme") as save:
                screen.handle_button(
                    Button.Pressed(screen.query_one("#theme-save", Button))
                )
                save.assert_not_called()
            self.assertIs(app.screen, screen)
            self.assertEqual(self.path.read_bytes(), before)
            self.assertEqual(screen.query_one("#theme-primary", Input).value, "#123")
            self.assertEqual(app.theme_colors["primary"], "#123456")
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())

    async def test_panel_padding_live_preview_save_reset_and_cancel(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Panel padding"
            await pilot.pause()
            app.screen.query_one("#layout-browser-padding-x", Select).value = 2
            app.screen.query_one("#layout-preview-padding-y", Select).value = 1
            await pilot.pause()
            self.assertEqual(
                app.screen_stack[0].query_one("#browser").styles.padding.left, 2
            )
            self.assertEqual(
                app.screen_stack[0].query_one("#preview-card").styles.padding.top, 1
            )
            self.assertIn(
                "Unsaved", str(app.screen.query_one("#settings-state").render())
            )
            await pilot.press("escape")
            self.assertEqual(app.layout_settings, config.DEFAULT_LAYOUT)
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Panel padding"
            await pilot.pause()
            app.screen.query_one("#layout-browser-padding-x", Select).value = 2
            await pilot.pause()
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_layout()["browser_padding_x"], 2)
            self.assertEqual(
                config.load_lists()["Development"]["Sample"]["commands"], ["echo demo"]
            )
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Panel padding"
            await pilot.pause()
            app.screen.query_one("#layout-reset").focus()
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.layout_settings, config.DEFAULT_LAYOUT)
            await pilot.click("#theme-cancel")
            await pilot.pause()
            self.assertEqual(app.layout_settings["browser_padding_x"], 2)

    async def test_command_variables_remember_values_quote_and_cancel(self):
        self.data["Development"]["Sample"]["variables"] = {
            "ip": {"label": "IP address", "default": "192.168.1.105"},
            "version": {"default": "3.3.9"},
        }
        self.data["Development"]["Sample"]["commands"] = ["echo {{ip}} {{version}}"]
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui_execution.launch_in_terminal"
        ) as launch, patch.object(app, "suspend"), patch.object(
            app, "notify"
        ) as notices:
            async with app.run_test(size=(100, 35)) as pilot:
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(
                    app.screen.query_one("#variable-0", Input).value, "192.168.1.105"
                )
                app.screen.query_one("#variable-0", Input).value = "host; echo unsafe"
                await pilot.click("#variables-run")
                await pilot.pause()
                self.assertIsNotNone(launch.call_args, notices.call_args_list)
                details = launch.call_args.args[0]["Development"]["Sample"]
                self.assertEqual(
                    details["commands"], ["echo 'host; echo unsafe' 3.3.9"]
                )
                self.assertEqual(
                    config.load_lists()["Development"]["Sample"]["variables"]["ip"][
                        "value"
                    ],
                    "host; echo unsafe",
                )
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(
                    app.screen.query_one("#variable-0", Input).value,
                    "host; echo unsafe",
                )
                app.screen.query_one("#variable-1", Input).value = ""
                await pilot.click("#variables-run")
                await pilot.pause()
                self.assertIn(
                    "non-empty", str(app.screen.query_one("#variables-error").render())
                )
                await pilot.press("escape")
                await pilot.pause()
                self.assertEqual(launch.call_count, 1)

    async def test_variable_editor_preserves_fields_and_background_launch_resolves(
        self,
    ):
        details = self.data["Development"]["Sample"]
        details["variables"] = {"version": {"default": "3.3.9", "value": "3.4.0"}}
        details["commands"] = ["printf '%s\\n' {{version}}"]
        details["status_popup"] = True
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(100, 45)) as pilot:
            await pilot.press("ctrl+n")
            await pilot.pause()
            await pilot.click("#cancel")
            app.edit_command(("Development", "Sample"))
            await pilot.pause()
            self.assertIn(
                'value = "3.4.0"',
                app.screen.query_one("#command-variables", TextArea).text,
            )
            await pilot.click("#save")
            await pilot.pause()
            self.assertEqual(
                config.load_lists()["Development"]["Sample"]["variables"],
                details["variables"],
            )
            with patch.object(app, "launch_details") as launch:
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(
                    app.screen.query_one("#variable-0", Input).value, "3.4.0"
                )
                await pilot.click("#variables-run")
                await pilot.pause()
                self.assertEqual(
                    launch.call_args.args[2]["commands"], ["printf '%s\\n' 3.4.0"]
                )
                self.assertTrue(launch.call_args.args[2]["status_popup"])

    async def test_theme_settings_preview_save_reset_and_cancel(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            self.assertEqual(
                len(app.screen.query(".settings-color-value")),
                len(deck_theme.DEFAULT_COLORS),
            )
            primary = app.screen.query_one("#theme-primary", Input)
            primary.value = "#123456"
            await pilot.pause(0.3)
            self.assertEqual(app.theme_colors["primary"], "#123456")
            self.assertEqual(
                app.screen_stack[0].query_one("#browser").styles.border_top[0],
                "",
            )
            primary.value = "invalid"
            await pilot.pause(0.3)
            self.assertIn(
                "#RRGGBB", str(app.screen.query_one("#settings-error").render())
            )
            await pilot.click("#theme-cancel")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())
            self.assertEqual(config.load_theme(), {})
            await pilot.press("ctrl+a")
            await pilot.pause()
            app.screen.query_one("#theme-primary", Input).value = "#123456"
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_theme()["primary"], "#123456")
            self.assertEqual(app.theme_colors["primary"], "#123456")
            saved_config = self.path.read_text(encoding="utf-8")
            self.assertIn("[__theme__]", saved_config)
            self.assertIn('primary = "#123456"', saved_config)
            self.assertIn("[Development.Sample]", saved_config)
            self.assertEqual(
                config.load_lists()["Development"]["Sample"]["commands"], ["echo demo"]
            )
            await pilot.press("ctrl+a")
            await pilot.pause()
            await pilot.click("#theme-reset")
            self.assertEqual(app.theme_colors, deck_theme.palette())
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_theme(), {})

    async def test_appearance_swatches_presets_sections_and_cancel(self):
        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            screen = app.screen
            screen.query_one("#swatch-accent").scroll_visible(animate=False)
            await pilot.pause()
            await pilot.click("#swatch-accent")
            await pilot.pause()
            await pilot.click("#palette-color-0")
            await pilot.pause()
            self.assertEqual(app.theme_colors["accent"], "#f2cdcd")
            self.assertEqual(
                app.theme_colors["primary"], deck_theme.DEFAULT_COLORS["primary"]
            )
            before = dict(app.theme_colors)
            screen.query_one("#settings-palette", Select).value = "Vivid"
            await pilot.pause()
            self.assertEqual(app.theme_colors, before)
            screen.query_one("#palette-color-1", Button).focus()
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.theme_colors["accent"], "#ec4899")
            self.assertEqual(
                str(screen.query_one("#palette-color-1", Button).label), "✓"
            )
            self.assertEqual(
                screen.query_one("#palette-color-1", Button).styles.background.rgb,
                (236, 72, 153),
            )
            screen.query_one("#settings-palette", Select).value = "Neutral"
            await pilot.pause()
            screen.query_one("#palette-color-11", Button).focus()
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.theme_colors["accent"], "#000000")
            screen.query_one("#settings-palette", Select).value = "Vivid"
            await pilot.pause()
            screen.query_one("#pick-primary").scroll_visible(animate=False)
            await pilot.pause()
            await pilot.click("#pick-primary")
            screen.query_one("#theme-primary", Input).value = "#123456"
            await pilot.pause()
            self.assertEqual(
                screen.query_one("#settings-selected-hex", Input).value, "#123456"
            )
            screen.query_one("#settings-selected-hex", Input).value = "#123"
            await pilot.pause()
            self.assertTrue(screen.query_one("#theme-save", Button).disabled)
            self.assertEqual(app.theme_colors["primary"], "#123456")
            await pilot.click("#palette-color-0")
            await pilot.pause()
            self.assertFalse(screen.query_one("#theme-save", Button).disabled)
            self.assertEqual(
                screen.query_one("#settings-selected-hex", Input).value, "#ef4444"
            )
            screen.query_one("#settings-selected-hex", Input).value = "#654321"
            await pilot.pause()
            self.assertEqual(app.theme_colors["primary"], "#654321")
            await pilot.click("#theme-reset-color")
            await pilot.pause()
            self.assertEqual(
                app.theme_colors["primary"], deck_theme.DEFAULT_COLORS["primary"]
            )
            screen.query_one("#settings-preset", Select).value = "Ocean"
            await pilot.pause()
            self.assertEqual(app.theme_colors["primary"], "#7dcfff")
            screen.query_one("#settings-section", Select).value = "Selection and focus"
            await pilot.pause()
            self.assertEqual(screen.selected_color, "terminal_focus_border")
            self.assertTrue(
                screen.query_one("#theme-terminal-focus-border").is_on_screen
            )
            for selector in (
                "#theme-save",
                "#theme-cancel",
                "#palette-color-11",
                "#settings-selected-hex",
            ):
                widget = screen.query_one(selector)
                self.assertLess(widget.region.bottom, 24)
                self.assertLessEqual(widget.region.right, 80)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())
            self.assertEqual(config.load_theme(), {})

    async def test_appearance_preview_warns_for_low_popup_contrast(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            self.assertIn(
                "contrast",
                str(app.screen.query_one("#settings-contrast").render()).lower(),
            )
            app.screen.query_one("#theme-dialog-background", Input).value = "#eeeeee"
            app.screen.query_one("#theme-small-dialog-background", Input).value = (
                "#eeeeee"
            )
            app.screen.query_one("#theme-text", Input).value = "#ffffff"
            await pilot.pause()
            self.assertIn(
                "low contrast",
                str(app.screen.query_one("#settings-contrast").render()).lower(),
            )
            await pilot.press("escape")

    async def test_appearance_responsive_editor_and_validation_recovery(self):
        app = CommandDeck()
        async with app.run_test(size=(120, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            screen = app.screen
            content = screen.query_one("#settings-content")
            editor = screen.query_one("#settings-editor")
            self.assertGreaterEqual(editor.region.x, content.region.right)
            screen.query_one("#settings-section", Select).value = "Selection and focus"
            await pilot.pause()
            self.assertIn(
                "keyboard focus",
                str(screen.query_one("#settings-section-help").render()),
            )
            color = screen.query_one("#theme-selection-background", Input)
            color.value = "#123"
            await pilot.pause()
            self.assertTrue(screen.query_one("#theme-save", Button).disabled)
            self.assertEqual(
                app.theme_colors["selection_background"],
                deck_theme.DEFAULT_COLORS["selection_background"],
            )
            color.value = "#123456"
            await pilot.pause()
            self.assertFalse(screen.query_one("#theme-save", Button).disabled)
            self.assertIn("Unsaved", str(screen.query_one("#settings-state").render()))
            await pilot.resize_terminal(70, 24)
            await pilot.pause()
            self.assertTrue(screen.query_one("#settings-body").has_class("compact"))
            self.assertGreaterEqual(editor.region.y, content.region.bottom)
            for selector in (
                "#theme-save",
                "#theme-cancel",
                "#palette-color-11",
                "#settings-selected-hex",
            ):
                widget = screen.query_one(selector)
                self.assertTrue(widget.is_on_screen)
                self.assertLessEqual(widget.region.right, 70)
                self.assertLessEqual(widget.region.bottom, 24)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())

    async def test_appearance_save_failure_keeps_draft_and_cancel_restores(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            app.screen.query_one("#settings-preset", Select).value = "Slate"
            await pilot.pause()
            with patch.object(config, "save_theme", side_effect=OSError("Cannot save")):
                await pilot.click("#theme-save")
                await pilot.pause()
            self.assertIn(
                "Cannot save", str(app.screen.query_one("#settings-error").render())
            )
            self.assertEqual(app.theme_colors["primary"], "#a5b9ef")
            await pilot.click("#theme-cancel")
            await pilot.pause()
            self.assertEqual(app.theme_colors, deck_theme.palette())

    async def test_theme_setting_invalid_values_do_not_save(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.press("ctrl+a")
            await pilot.pause()
            app.screen.query_one("#theme-browser-border", Input).value = "not-color"
            with patch.object(config, "save_theme") as save:
                await pilot.click("#theme-save")
                await pilot.pause()
                save.assert_not_called()
            self.assertTrue(app.screen.query("#settings-dialog"))

    async def test_recent_shell_commands_copy_and_paste_without_execution(self):
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui.history.recent_terminal_commands",
            return_value=["echo older", "printf 'Café'"],
        ) as recent:
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.click("#recent-commands")
                await pilot.pause()
                recent.assert_called_once_with(10)
                commands = app.screen.query(".recent-command")
                self.assertIn("Café", str(commands.first().render()))
                with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
                    "command_deck.interface.tui.subprocess.run"
                ) as clipboard:
                    await pilot.click("#recent-copy-0")
                    await pilot.pause()
                    self.assertEqual(
                        clipboard.call_args.kwargs["input"], "printf 'Café'".encode()
                    )
                    self.assertTrue(app.screen.query("#recent-dialog"))
                with patch(
                    "command_deck.interface.tui_execution.paste_into_shell"
                ) as send:
                    await pilot.click("#recent-paste-1")
                    await pilot.pause()
                    send.assert_called_once_with("echo older")
                self.assertFalse(app.screen.query("#recent-dialog"))

    async def test_recent_commands_long_history_scrolls_with_visible_close(self):
        app = CommandDeck()
        commands = ["echo " + "long argument " * 20 + str(index) for index in range(10)]
        with patch(
            "command_deck.interface.tui.history.recent_terminal_commands",
            return_value=commands,
        ):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.click("#recent-commands")
                await pilot.pause()
                self.assertEqual(len(app.screen.query(".recent-row")), 10)
                close = app.screen.query_one("#recent-close")
                self.assertLess(close.region.bottom, 24)
                last = app.screen.query_one("#recent-copy-9")
                last.scroll_visible()
                await pilot.pause()
                with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
                    "command_deck.interface.tui.subprocess.run"
                ) as clipboard:
                    await pilot.click(last)
                    await pilot.pause()
                    self.assertEqual(
                        clipboard.call_args.kwargs["input"], commands[0].encode()
                    )
                await pilot.click(close)
                await pilot.pause()
                self.assertFalse(app.screen.query("#recent-dialog"))

    async def test_recent_commands_empty_history_and_unsafe_paste(self):
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui.history.recent_terminal_commands",
            return_value=[],
        ):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.click("#recent-commands")
                await pilot.pause()
                self.assertFalse(app.screen.query(".recent-row"))
                await pilot.press("escape")
                await pilot.pause()
                with patch(
                    "command_deck.interface.tui_execution.paste_into_shell",
                    side_effect=ValueError("control characters"),
                ), patch.object(app, "notify") as notify:
                    app.paste_recent_command("echo first\necho second")
                    self.assertIn("control characters", notify.call_args.args[0])
                with patch(
                    "command_deck.interface.tui_execution.paste_into_shell",
                    side_effect=RuntimeError("bottom pane is busy"),
                ), patch.object(app, "notify") as notify:
                    app.paste_recent_command("echo safe")
                    self.assertIn("busy", notify.call_args.args[0])

    async def test_theme_automatic_reload_focus_and_reset_across_panels(self):
        app = CommandDeck()
        overrides = {
            "primary": "#112233",
            "preview_text": "#445566",
            "preview_background": "#102030",
            "browser_border": "#123456",
            "preview_border": "#234567",
            "terminal_text": "#556677",
            "terminal_background": "#203040",
            "terminal_border": "#345678",
            "button_focus_background": "#456789",
            "selection_text": "#abcdef",
            "history_button": "#6789ab",
            "small_dialog_background": "#314151",
        }
        async with app.run_test(size=(100, 35)) as pilot:
            self.path.write_text(
                config.CONFIG_VERSION
                + "\n"
                + config.tomli_w.dumps({"__theme__": overrides, **self.data})
            )
            await pilot.pause(1.2)
            self.assertEqual(app.theme_colors["primary"], overrides["primary"])
            self.assertEqual(
                app.theme_colors["preview_border"],
                overrides["preview_border"],
            )
            self.assertEqual(app.screen.styles.background.a, 0)
            self.assertEqual(app.theme_colors["background"], "#10141c")
            preview = app.query_one("#preview")
            strips = preview.render_lines(Region(0, 0, *preview.region.size))
            description_word = app.categories["Development"]["Sample"][
                "description"
            ].split()[0]
            description_segment = next(
                segment
                for strip in strips
                for segment in strip
                if description_word in segment.text
            )
            self.assertEqual(description_segment.style.color.triplet, (68, 85, 102))
            self.assertFalse(app.query("#mini-terminal"))
            self.assertEqual(
                app.theme_colors["terminal_text"], overrides["terminal_text"]
            )
            self.assertEqual(
                app.theme_colors["terminal_background"],
                overrides["terminal_background"],
            )
            await pilot.click("#options")
            await pilot.pause()
            for button_id in (
                "manage",
                "recent-commands",
            ):
                button = app.screen.query_one(f"#{button_id}")
                button.focus()
                await pilot.hover(button)
                await pilot.pause()
                self.assertEqual(
                    button.styles.background.hex.lower(),
                    overrides["button_focus_background"],
                    button_id,
                )
                self.assertEqual(
                    button.styles.color.hex.lower(),
                    overrides["selection_text"],
                    button_id,
                )
            await pilot.click("#manage")
            await pilot.pause()
            await pilot.press("escape")
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Tools"
            await pilot.pause()
            button = app.screen.query_one("#launch-docs", Button)
            button.focus()
            await pilot.hover(button)
            await pilot.pause()
            self.assertEqual(
                button.styles.background.hex.lower(),
                overrides["button_focus_background"],
            )
            self.assertEqual(
                button.styles.color.hex.lower(), overrides["selection_text"]
            )
            await pilot.press("escape")
            self.path.write_text(
                config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
            )
            await pilot.pause(1.2)
            self.assertEqual(app.theme_colors, deck_theme.palette())
            self.path.write_text(
                config.CONFIG_VERSION + '\n[__theme__]\nprimary = "invalid"\n'
            )
            await pilot.pause(1.2)
            self.assertEqual(app.theme_colors, deck_theme.palette())
            self.assertIn(
                "Config error",
                "\n".join(notification.message for notification in app._notifications),
            )
            app.set_status("Other message")
            await pilot.pause(1.2)
            self.assertIn(
                "Other message",
                "\n".join(notification.message for notification in app._notifications),
            )

    async def test_theme_live_reload_and_invalid_colors_retain_last_valid_ui(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            data = {
                "__theme__": {"browser_border": "#123456", "preview_text": "#abcdef"},
                **self.data,
            }
            self.path.write_text(
                config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(data)
            )
            app.action_refresh()
            app.query_one("#preview").focus()
            await pilot.pause()
            self.assertNotIn("__theme__", app.categories)
            self.assertEqual(app.theme_colors["browser_border"], "#123456")
            self.assertEqual(app.theme_colors["preview_text"], "#abcdef")
            await pilot.press("ctrl+n")
            app.screen.query_one("#command-title", Input).value = "Themed command"
            app.screen.query_one(TextArea).text = "pwd"
            await pilot.click("#save")
            app.query_one("#preview").focus()
            await pilot.pause()
            self.assertEqual(config.load_theme(), data["__theme__"])
            data["__theme__"]["browser_border"] = "invalid; color: red"
            self.path.write_text(
                config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(data)
            )
            app.action_refresh()
            await pilot.pause()
            self.assertEqual(app.theme_colors["browser_border"], "#123456")
            self.assertIn("Themed command", app.categories["Development"])
            self.assertIn(
                "Config error",
                "\n".join(notification.message for notification in app._notifications),
            )

    async def test_new_command_does_not_save_obsolete_window_setting(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause()
            self.assertFalse(app.screen.query("#new-window"))
            app.screen.query_one("#command-title", Input).value = "Local tab"
            app.screen.query_one(TextArea).text = "pwd"
            await pilot.click("#save")
            await pilot.pause()
            self.assertNotIn(
                "new_window", config.load_lists()["Development"]["Local tab"]
            )

    async def test_status_popup_changes_relative_directory_once_and_renders_literal_output(
        self,
    ):
        with tempfile.TemporaryDirectory(dir=".") as directory:
            self.data["Development"]["Sample"].update(
                status_popup=True,
                starting_path=directory,
                commands=[
                    "printf '[bold]literal[/bold]\\n'; pwd; echo COMMAND_DECK_SUCCESS"
                ],
            )
            self.path.write_text(
                config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
            )
            app = CommandDeck()
            async with app.run_test(size=(100, 35)) as pilot:
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                app.action_view_command_output(1)
                for _ in range(50):
                    await pilot.pause(0.05)
                    if app.command_runs[1].finished:
                        break
                self.assertIn(
                    "completed successfully",
                    str(app.screen.query_one("#command-status").render()),
                )
                result = str(app.screen.query_one("#command-result").render())
                self.assertIn("[bold]literal[/bold]", result)
                self.assertIn(str(Path(directory).resolve()), result)

    async def test_background_toast_opens_live_output_and_close_keeps_running(self):
        self.data["Development"]["Sample"].update(
            status_popup=True,
            commands=[
                "i=0; while [ $i -lt 40 ]; do echo line-$i; i=$((i+1)); done; sleep 10; echo COMMAND_DECK_SUCCESS"
            ],
        )
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui_execution.launch_in_terminal"
        ) as terminal:
            async with app.run_test(size=(100, 35), notifications=True) as pilot:
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause(0.1)
                self.assertEqual(len(app.screen_stack), 1)
                run = app.command_runs[1]
                self.assertIn("line-39", run.output_text)
                toast = next(
                    toast
                    for toast in app.query("Toast")
                    if "View output" in str(toast.render())
                )
                self.assertGreaterEqual(toast.region.y, app.size.height // 2)
                self.assertIn("View output", str(toast.render()))
                rendered = toast.render_lines(Region(0, 0, *toast.region.size))
                self.assertTrue(
                    any("View output" in line.text for line in rendered),
                    [line.text for line in rendered],
                )
                link_row = next(
                    index
                    for index, line in enumerate(rendered)
                    if "View output" in line.text
                )
                link_column = rendered[link_row].text.index("View output")
                await pilot.click(toast, offset=(link_column + 2, link_row))
                await pilot.pause()
                self.assertIs(app.screen, run)
                scroll = run.query_one("#command-output-scroll")
                self.assertGreater(scroll.scroll_y, 0)
                self.assertEqual(scroll.scroll_y, scroll.max_scroll_y)
                await pilot.click("#close-status")
                await pilot.pause()
                self.assertIsNone(run.process.returncode)
                for _ in range(160):
                    await pilot.pause(0.1)
                    if run.finished:
                        break
                self.assertTrue(run.successful)
                terminal.assert_not_called()

    async def test_status_popup_detects_success_after_output_limit(self):
        from command_deck.interface.dialogs import CommandStatus

        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            status = CommandStatus(
                "Output", "printf '0123456789\\nCOMMAND_DECK_SUCCESS'"
            )
            status.output_limit = 5
            app.push_screen(status)
            for _ in range(50):
                await pilot.pause(0.05)
                if not status.query_one("#close-status", Button).disabled:
                    break
            self.assertEqual(bytes(status.output), b"CCESS")
            self.assertIn(
                "completed successfully",
                str(status.query_one("#command-status").render()),
            )

    async def test_status_popup_markers_require_exact_lines_across_chunks(self):
        from command_deck.interface.dialogs import CommandStatus

        for chunks, expected in (
            ([b"COMMAND_DECK_SU", b"CCESS\r", b"\n"], (True, False)),
            ([b"echo COMMAND_DECK_SUCCESS\n"], (False, False)),
            ([b"COMMAND_DECK_SUCCESS\nCOMMAND_DECK_FAIL"], (True, True)),
            ([b"x" * 10000, b"\nCOMMAND_DECK_FAIL\n"], (False, True)),
        ):
            with self.subTest(chunks=chunks):
                status = CommandStatus("Markers", "true")
                for chunk in chunks:
                    status._scan_markers(chunk)
                status._finish_marker_line()
                self.assertEqual((status.success_found, status.fail_found), expected)

    async def test_status_popup_fail_marker_overrides_success_and_zero_exit(self):
        from command_deck.interface.dialogs import CommandStatus

        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            status = CommandStatus(
                "Failure", "printf 'COMMAND_DECK_SUCCESS\\nCOMMAND_DECK_FAIL\\n'"
            )
            app.push_screen(status)
            for _ in range(50):
                await pilot.pause(0.05)
                if not status.query_one("#close-status", Button).disabled:
                    break
            self.assertIn("failed", str(status.query_one("#command-status").render()))
            self.assertIn(
                "Script reported COMMAND_DECK_FAIL",
                str(status.query_one("#command-result").render()),
            )
            await pilot.pause(status.SUCCESS_DELAY + 0.1)
            self.assertIs(app.screen, status)
            self.assertLessEqual(
                status.query_one("#status-dialog").region.right, app.size.width
            )
            self.assertGreater(status.query_one("#status-dialog").region.y, 0)

    async def test_status_popup_stops_running_process_on_shutdown(self):
        from command_deck.interface.dialogs import CommandStatus

        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            status = CommandStatus("Long command", "sleep 30")
            app.push_screen(status)
            for _ in range(50):
                await pilot.pause(0.05)
                if status.process is not None:
                    break
            process = status.process
            self.assertIsNotNone(process)
            self.assertIsNone(process.returncode)
        self.assertIsNotNone(process.returncode)

    async def test_status_popup_shows_success_briefly_without_terminal(self):
        self.data["Development"]["Sample"].update(
            status_popup=True,
            popup_success_text="Installed:",
            commands=["printf 'Installed: demo.app\\nCOMMAND_DECK_SUCCESS\\n'"],
        )
        self.path.write_text(
            config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
        )
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui_execution.launch_in_terminal"
        ) as terminal:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                app.action_view_command_output(1)
                for _ in range(50):
                    await pilot.pause(0.05)
                    if app.screen.query(
                        "#command-status"
                    ) and "completed successfully" in str(
                        app.screen.query_one("#command-status", Label).render()
                    ):
                        break
                status = app.screen.query_one("#command-status", Label)
                result = app.screen.query_one("#command-result", Static)
                self.assertIn("🟢", str(status.render()))
                self.assertIn("Installed: demo.app", str(result.render()))
                self.assertFalse(app.screen.query_one("#close-status", Button).disabled)
                terminal.assert_not_called()

    async def test_status_popup_shows_running_then_nonzero_exit_and_closes(self):
        self.data["Development"]["Sample"].update(
            status_popup=True,
            commands=["printf 'working'; sleep 2; printf 'failed' >&2; exit 7"],
        )
        self.path.write_text(
            config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
        )
        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            app.screen_stack[0].query_one("#command-table").focus()
            await pilot.press("enter")
            app.action_view_command_output(1)
            await pilot.pause(0.1)
            status = app.screen.query_one("#command-status", Label)
            self.assertIn("Running", str(status.render()))
            self.assertFalse(app.screen.query_one("#close-status", Button).disabled)
            for _ in range(40):
                await pilot.pause(0.05)
                if app.command_runs[1].finished:
                    break
            self.assertIn("failed", str(status.render()))
            self.assertIn(
                "status 7", str(app.screen.query_one("#command-result").render())
            )
            close = app.screen.query_one("#close-status", Button)
            self.assertLess(close.region.bottom, 24)
            await pilot.click(close)
            await pilot.pause()
            self.assertFalse(app.screen.query("#command-status"))

    async def test_status_popup_success_stays_until_notification_is_dismissed(self):
        self.data["Development"]["Sample"].update(
            status_popup=True,
            popup_close_on_success=True,
            commands=["printf 'COMMAND_DECK_SUCCESS\\n'"],
        )
        self.path.write_text(
            config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
        )
        app = CommandDeck()
        async with app.run_test(size=(100, 35), notifications=True) as pilot:
            await pilot.pause()
            app.screen_stack[0].query_one("#command-table").focus()
            await pilot.press("enter")
            for _ in range(50):
                await pilot.pause(0.05)
                if app.command_runs[1].finished:
                    break
            await pilot.pause(app.command_runs[1].SUCCESS_DELAY + 0.1)
            self.assertTrue(list(app._notifications))
            toast = next(
                toast
                for toast in app.query("Toast")
                if "completed successfully" in str(toast.render())
            )
            self.assertIn("completed successfully", str(toast.render()))
            await pilot.click(toast, offset=(2, 0))
            await pilot.pause()
            self.assertNotIn(app.command_notifications[1], list(app._notifications))
            self.assertFalse(app.screen.query("#command-status"))
            self.assertIn(
                "Selection submitted",
                "\n".join(notification.message for notification in app._notifications),
            )

    async def test_status_popup_keeps_failure_visible_and_editor_saves_options(self):
        self.data["Development"]["Sample"].update(
            status_popup=True,
            popup_success_text="Missing phrase",
            commands=["printf 'Installed: demo.app\\n'"],
        )
        self.path.write_text(
            config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
        )
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            app.screen_stack[0].query_one("#command-table").focus()
            await pilot.press("enter")
            app.action_view_command_output(1)
            for _ in range(50):
                await pilot.pause(0.05)
                if app.screen.query("#command-status") and "failed" in str(
                    app.screen.query_one("#command-status", Label).render()
                ):
                    break
            self.assertIn(
                "🔴", str(app.screen.query_one("#command-status", Label).render())
            )
            self.assertIn(
                "Script did not report COMMAND_DECK_SUCCESS",
                str(app.screen.query_one("#command-result", Static).render()),
            )
            await pilot.click("#close-status")
            await pilot.press("ctrl+n")
            await pilot.pause()
            app.screen.query_one("#command-title", Input).value = "Popup command"
            app.screen.query_one(TextArea).text = "printf 'Installed: demo.app\\n'"
            app.screen.query_one("#status-popup", Checkbox).value = True
            self.assertFalse(app.screen.query("#popup-success-text"))
            self.assertFalse(app.screen.query("#popup-close-on-success"))
            await pilot.click("#save")
            await pilot.pause()
            details = config.load_lists()["Development"]["Popup command"]
            self.assertTrue(details["status_popup"])
            self.assertNotIn("popup_success_text", details)
            self.assertNotIn("popup_close_on_success", details)

    async def test_run_confirmation_can_be_enabled_cancelled_and_approved(self):
        app = CommandDeck()
        self.data["Development"]["Sample"].update(
            starting_path="/tmp/folder with spaces", confirm_before_run=True
        )
        self.path.write_text(
            config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(self.data)
        )
        with patch.object(app, "launch_confirmed") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(
                    str(app.screen.query_one(Label).render()), "Run Sample?"
                )
                preview = str(
                    app.screen.query_one("#run-confirm-command", Static).render()
                )
                self.assertIn("cd -- '/tmp/folder with spaces' && echo demo", preview)
                self.assertFalse(launch.called)
                await pilot.click("#cancel-run")
                await pilot.pause()
                self.assertFalse(launch.called)
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                await pilot.pause()
                await pilot.click("#confirm-run")
                await pilot.pause()
                launch.assert_called_once_with([("Development", "Sample")])

    async def test_dialog_category_is_selected_from_existing_options(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause()
            category = app.screen.query_one("#category-name", Select)
            self.assertEqual(category.value, "Development")
            self.assertNotEqual(category.value, history.POPULAR_CATEGORY)

    async def test_dialog_create_and_live_reload_retains_invalid_config(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause()
            app.screen.query_one("#command-title", Input).value = "New item"
            from textual.widgets import TextArea

            app.screen.query_one("#commands", TextArea).text = "echo clean"
            await pilot.click("#save")
            await pilot.pause()
            self.assertIn("New item", config.load_lists()["Development"])
            self.path.write_text("{unfinished")
            app.action_refresh()
            self.assertIn("New item", app.categories["Development"])
            self.path.write_text(config.tomli_w.dumps({"External": {}}))
            app.action_refresh()
            await pilot.pause()
            self.assertEqual(app.categories["External"], {})
            self.assertIn(history.POPULAR_CATEGORY, app.categories)
            self.assertNotIn(
                history.POPULAR_CATEGORY,
                [row[0] for row in app.table_rows if row is not None],
            )

    async def test_new_command_requires_an_editable_category(self):
        self.path.write_text("")
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause()
            self.assertFalse(app.screen.query("#dialog"))
            self.assertIn(
                "Create a category",
                "\n".join(notification.message for notification in app._notifications),
            )

    async def test_dialog_does_not_overwrite_external_changes(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            snapshot = app.categories.copy()
            self.path.write_text(config.tomli_w.dumps({"External": {}}))
            app.persist(snapshot, {"Overwrite": {}})
            self.assertEqual(config.load_lists(), {"External": {}})
