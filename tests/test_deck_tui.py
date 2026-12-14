import subprocess
from unittest.mock import patch

from rich.cells import cell_len
from textual.app import App
from textual.geometry import Region
from textual.widgets import Button, Input, Label, Select, Static, TextArea

from command_deck.core import config
from command_deck.shell import history
from command_deck.core import theme as deck_theme
from command_deck.interface.tui import CommandDeck


from tests.deck_test_case import DeckTestCase


class TextualTests(DeckTestCase):
    async def test_import_opens_prefilled_editor_without_executing_and_can_save(self):
        from textual.widgets import Select

        app = CommandDeck()
        command = "printf '%s\\n' hello && echo done"
        with patch("command_deck.interface.tui_execution.launch_in_terminal") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                field = app.query_one("#import-command", Input)
                field.value = command
                await pilot.click("#import-submit")
                await pilot.pause()
                self.assertEqual(
                    app.screen.query_one("#commands", TextArea).text, command
                )
                self.assertEqual(
                    app.screen.query_one("#category-name", Select).value, "Development"
                )
                self.assertEqual(
                    app.screen.query_one("#command-title", Input).value, ""
                )
                launch.assert_not_called()
                app.screen.query_one("#command-title", Input).value = "Imported"
                await pilot.click("#save")
                await pilot.pause()
                self.assertEqual(
                    config.load_lists()["Development"]["Imported"]["commands"],
                    [command],
                )
                field.focus()
                field.value = "echo cancelled"
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(
                    app.screen.query_one("#commands", TextArea).text, "echo cancelled"
                )
                await pilot.click("#cancel")
                self.assertEqual(field.value, "echo cancelled")
                self.assertNotIn("echo cancelled", config.load_lists()["Development"])
                field.value = "   "
                await pilot.click("#import-submit")
                await pilot.pause()
                self.assertEqual(len(app.screen_stack), 1)

    async def test_options_icon_exposes_all_existing_actions(self):
        from command_deck.interface.sections import MAIN_ACTIONS

        app = CommandDeck()
        async with app.run_test(size=(100, 20)) as pilot:
            await pilot.click("#options")
            await pilot.pause()
            self.assertEqual(
                {button.id for button in app.screen.query("#menu-options Button")},
                {action.id for action in MAIN_ACTIONS} | {"cancel"},
            )
            await pilot.press("escape")
            self.assertEqual(len(app.screen_stack), 1)

    async def test_action_rows_wrap_without_hiding_buttons(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 24)) as pilot:
            for width, height in ((100, 24), (40, 18), (20, 16), (80, 24)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                actions = app.query_one("#main-actions")
                buttons = list(actions.query(Button))
                self.assertEqual(len(buttons), 2)
                self.assertEqual(actions.region.height, 1)
                for button in buttons:
                    self.assertTrue(actions.region.contains_region(button.region))
                    self.assertGreaterEqual(
                        button.region.width, len(button.label.plain)
                    )
                await pilot.click("#manage")
                await pilot.pause()
                self.assertTrue(app.screen.query("#small-dialog"))
                await pilot.press("escape")

    async def test_category_headings_are_unmarked_and_commands_use_dash(self):
        app = CommandDeck()
        async with app.run_test() as pilot:
            table = app.query_one("#command-table")
            for row, category in app.category_rows.items():
                self.assertEqual(table.get_row_at(row)[0].plain, category.upper())
            for row, entry in enumerate(app.table_rows):
                if entry:
                    self.assertEqual(table.get_row_at(row)[0].plain, "- " + entry[1])
            category_row = next(iter(app.category_rows))
            app.toggle_category(category_row)
            await pilot.pause()
            self.assertEqual(
                table.get_row_at(category_row)[0].plain,
                app.category_rows[category_row].upper(),
            )

    async def test_notifications_stay_within_deck_without_header(self):
        app = CommandDeck()
        async with app.run_test(size=(80, 24), notifications=True) as pilot:
            app.notify("Deck notification", timeout=10)
            await pilot.pause()
            self.assertFalse(app.query("#header, #banner"))
            self.assertTrue(app.screen.query("Toast"))
            for toast in app.screen.query("Toast"):
                self.assertTrue(app.screen.region.contains_region(toast.region))

    async def test_transparent_surfaces_render_with_terminal_default_background(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:

            def assert_terminal_background(widget):
                segments = [
                    segment
                    for strip in widget.render_lines(Region(0, 0, *widget.region.size))
                    for segment in strip
                    if segment.style and segment.style.bgcolor
                ]
                self.assertTrue(segments)
                self.assertTrue(
                    all(segment.style.bgcolor.is_default for segment in segments)
                )

            for selector in ("#preview", "#preview-card"):
                assert_terminal_background(app.query_one(selector))
            await pilot.click("#manage")
            await pilot.pause()
            self.assertEqual(app.screen.styles.background.a, 0)
            assert_terminal_background(app.screen.query_one("#small-dialog"))
            assert_terminal_background(app.screen.query_one("#new"))
            await pilot.press("escape")
            await pilot.press("ctrl+a")
            await pilot.pause()
            self.assertEqual(app.screen.styles.background.a, 0)
            assert_terminal_background(app.screen.query_one("#settings-dialog"))
            sample = app.screen.query_one("#settings-preview")
            segments = [
                segment
                for strip in sample.render_lines(Region(0, 0, *sample.region.size))
                for segment in strip
            ]
            command = next(segment for segment in segments if "Command" in segment.text)
            selected = next(
                segment for segment in segments if "Selected" in segment.text
            )
            self.assertIn("Command", command.text)
            self.assertEqual(
                selected.style.bgcolor.get_truecolor(),
                tuple(
                    int(app.theme_colors["selection_background"][i : i + 2], 16)
                    for i in (1, 3, 5)
                ),
            )

    async def test_stylesheet_parses_before_custom_theme_activation(self):
        app = CommandDeck()
        app.theme = "textual-dark"
        self.assertNotIn("deck-background", App.get_css_variables(app))
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            self.assertEqual(app.query_one("#browser").styles.background.a, 0)
            self.assertEqual(app.screen.styles.background.a, 0)
            self.assertEqual(app.theme_colors["background"], "#10141c")
            self.assertEqual(app.get_theme("command-deck").background, "#10141c")
            self.assertEqual(app.get_theme("command-deck").surface, "#131016")
            self.assertEqual(app.get_theme("command-deck").panel, "#111019")
            self.assertIn(
                "Config loaded",
                "\n".join(notification.message for notification in app._notifications),
            )

    async def test_preview_is_boxed_and_browser_stays_borderless(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            table = app.query_one("#command-table")
            table.focus()
            await pilot.pause()
            expected = app.theme_colors["terminal_focus_border"]
            self.assertEqual(app.query_one("#browser").styles.border_top[0], "")
            preview = app.query_one("#preview")
            self.assertEqual(preview.styles.background.a, 0)
            preview.focus()
            await pilot.pause()
            self.assertEqual(
                app.query_one("#preview-card").styles.border_top[0],
                "round",
            )
            self.assertEqual(app.query_one("#preview-card").styles.background.a, 0)
            self.assertEqual(app.query_one("#preview").styles.background.a, 0)
            await pilot.press("ctrl+n")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#dialog").styles.background.a, 0)
            editor = app.screen.query_one("#commands")
            editor.focus()
            await pilot.pause()
            self.assertEqual(editor.styles.border_top[1].hex.lower(), expected)
            self.assertEqual(editor.styles.background.a, 0)

    async def test_compact_icon_actions_and_headerless_table_scroll_without_bars(self):
        self.data["Development"] = {
            f"Command {index}": {
                "description": "Demo",
                "commands": ["echo demo"],
                "new_window": True,
            }
            for index in range(30)
        }
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            table = app.query_one("#command-table")
            self.assertFalse(table.show_header)
            for cell in table.get_row_at(1):
                self.assertFalse(cell.style and "bold" in str(cell.style))
            self.assertEqual(table.styles.scrollbar_size_vertical, 0)
            self.assertEqual(table.styles.scrollbar_size_horizontal, 0)
            table.focus()
            await pilot.press(*(["down"] * 29))
            await pilot.pause()
            self.assertEqual(table.cursor_row, 30)
            self.assertGreater(table.scroll_y, 0)
            actions = app.query_one("#main-actions")
            self.assertEqual(actions.region.height, 1)
            for button in actions.query(Button):
                self.assertIn(button.id, {"options", "import-submit"})
                self.assertGreaterEqual(button.region.y, actions.region.y)
                self.assertLessEqual(button.region.right, 80)
                self.assertGreaterEqual(button.region.width, len(str(button.label)))

    async def test_popup_actions_fit_labels_and_settings_inputs_show_text(self):
        app = CommandDeck()
        async with app.run_test(size=(80, 24)) as pilot:
            for trigger in ("#manage",):
                await pilot.click(trigger)
                await pilot.pause()
                for button in app.screen.query("#menu-options Button"):
                    self.assertLessEqual(
                        button.region.width, len(button.label.plain) + 4
                    )
                    self.assertGreaterEqual(button.content_size.height, 1)
                    self.assertIn(
                        button.label.plain,
                        "".join(
                            strip.text
                            for strip in button.render_lines(
                                Region(0, 0, *button.region.size)
                            )
                        ),
                    )
                await pilot.press("escape")
            await pilot.press("ctrl+a")
            await pilot.pause()
            field = app.screen.query_one(".settings-color-value", Input)
            self.assertEqual(field.content_size.height, 1)
            self.assertIn(
                field.value,
                "".join(
                    strip.text
                    for strip in field.render_lines(Region(0, 0, *field.region.size))
                ),
            )

    async def test_header_button_grid_is_uniform_and_uses_existing_actions(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            buttons = list(app.query("#main-actions Button"))
            self.assertEqual(len(buttons), 2)
            self.assertEqual(
                {button.id for button in buttons}, {"options", "import-submit"}
            )
            self.assertEqual(len({button.region.y for button in buttons}), 1)
            self.assertTrue(all(button.region.height == 1 for button in buttons))
            self.assertEqual(app.query_one("#main-actions").region.bottom, 35)
            self.assertFalse(app.query("#header Button"))
            panel_regions = [
                app.query_one(selector).region
                for selector in ("#workspace", "#browser", "#preview-card")
            ]
            await pilot.click("#settings")
            await pilot.pause()
            self.assertTrue(app.screen.query("#settings-dialog"))
            await pilot.press("escape")
            await pilot.click("#new-category")
            await pilot.pause()
            self.assertTrue(app.screen.query("#small-dialog"))
            await pilot.click("#cancel")
            await pilot.pause()
            self.assertEqual(
                [
                    app.query_one(selector).region
                    for selector in ("#workspace", "#browser", "#preview-card")
                ],
                panel_regions,
            )
            await pilot.click("#config")
            await pilot.pause()
            self.assertEqual(
                {button.id for button in app.screen.query(Button)},
                {"edit-toml", "refresh", "cancel"},
            )

    async def test_terminal_widgets_can_be_reordered_removed_and_added(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            self.assertEqual(
                config.load_layout()["preview_widgets"],
                ["description", "command"],
            )
            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Preview Sections"
            await pilot.pause()
            await pilot.pause()
            await pilot.click("#widget-down-description")
            await pilot.pause()
            self.assertEqual(
                app.layout_settings["preview_widgets"], ["command", "description"]
            )
            self.assertEqual(
                config.load_layout()["preview_widgets"], ["description", "command"]
            )
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(
                config.load_layout()["preview_widgets"], ["command", "description"]
            )
            preview = app.query_one("#preview", Static)
            rendered = "\n".join(
                strip.text
                for strip in preview.render_lines(Region(0, 0, *preview.region.size))
            )
            self.assertLess(rendered.index("Command"), rendered.index("Description"))

            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Preview Sections"
            await pilot.pause()
            await pilot.click("#widget-remove-description")
            await pilot.pause()
            self.assertEqual(app.layout_settings["preview_widgets"], ["command"])
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(config.load_layout()["preview_widgets"], ["command"])
            preview = app.query_one("#preview", Static)
            rendered = "\n".join(
                strip.text
                for strip in preview.render_lines(Region(0, 0, *preview.region.size))
            )
            self.assertNotIn("Description", rendered)

            await pilot.press("ctrl+a")
            app.screen.query_one("#settings-section", Select).value = "Preview Sections"
            await pilot.pause()
            await pilot.click("#widget-add-description")
            await pilot.pause()
            await pilot.click("#theme-save")
            await pilot.pause()
            self.assertEqual(
                config.load_layout()["preview_widgets"],
                ["command", "description"],
            )

    async def test_animation_opens_only_on_demand_and_closes(self):
        from PIL import Image
        from command_deck.interface.animation_widget import (
            AnimationFrame,
            TerminalAnimation,
        )

        app = CommandDeck()
        with patch.object(TerminalAnimation, "load_library"):
            async with app.run_test(size=(100, 35)) as pilot:
                self.assertFalse(app.query(TerminalAnimation))
                self.assertEqual(app.query_one("#workspace").region.y, 0)
                for close_with in ("escape", "button"):
                    await pilot.click("#animation")
                    await pilot.pause()
                    widget = app.screen.query_one(TerminalAnimation)
                    self.assertEqual(
                        widget.rotation_interval,
                        app.layout_settings["animation_rotation_seconds"],
                    )
                    widget._use_animation(
                        (
                            AnimationFrame(Image.new("RGBA", (8, 4), "red"), 0.05),
                            AnimationFrame(Image.new("RGBA", (8, 4), "blue"), 0.05),
                        ),
                        "local.apng",
                        0,
                    )
                    self.assertEqual(
                        app.screen.query_one("#animation-dialog").region,
                        app.screen.region,
                    )
                    self.assertGreater(app.screen.styles.background.a, 0)
                    widget._advance()
                    self.assertEqual(widget.frame_index, 1)
                    await pilot.resize_terminal(40, 18)
                    await pilot.pause()
                    self.assertLessEqual(widget.region.right, 40)
                    if close_with == "escape":
                        await pilot.press("escape")
                    else:
                        await pilot.click("#animation-close")
                    await pilot.pause()
                    self.assertEqual(len(app.screen_stack), 1)
                    self.assertFalse(app.query(TerminalAnimation))
                    self.assertTrue(widget._closed)
                    self.assertFalse(widget._rendered_frames)
                    await pilot.resize_terminal(100, 35)

    async def test_startup_toast_expiry_and_resize_do_not_reflow_menu(self):
        app = CommandDeck()
        async with app.run_test(size=(80, 14), notifications=True) as pilot:
            for width, height in ((80, 14), (60, 10), (100, 24), (80, 14)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                widgets = [
                    app.query_one(selector)
                    for selector in (
                        "#workspace",
                        "#browser",
                        "#preview-card",
                        "#main-actions",
                    )
                ]
                before = [widget.region for widget in widgets]
                app.notify("Layout check", timeout=0.1)
                await pilot.pause(0.05)
                self.assertEqual([widget.region for widget in widgets], before)
                await pilot.pause(0.2)
                self.assertEqual([widget.region for widget in widgets], before)
                self.assertEqual(
                    app.query_one("#workspace").region.bottom,
                    app.query_one("#main-actions").region.bottom,
                )
                self.assertTrue(
                    all(
                        toast.region.y >= 0 and toast.region.bottom <= height
                        for toast in app.screen.query("Toast")
                    )
                )
            app._notifications.clear()
            app._refresh_notifications()
            await pilot.pause()
            before = app.query_one("#workspace").region
            self.assertFalse(app.screen.query_one("ToastRack").display)
            await pilot.click("#manage")
            await pilot.pause()
            dialog = app.screen.query_one("#small-dialog")
            region = dialog.region
            app.notify("Menu notification", timeout=0.1)
            await pilot.pause(0.05)
            self.assertEqual(dialog.region, region)
            await pilot.pause(0.2)
            self.assertEqual(dialog.region, region)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.query_one("#workspace").region, before)

    async def test_real_toast_notifications_render_in_main_screen_and_popup(self):
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui.history.recent_terminal_commands",
            return_value=["echo demo"],
        ):
            async with app.run_test(size=(80, 24), notifications=True) as pilot:
                app.notify("Visible notification", title="Notice", timeout=1)
                await pilot.pause()
                toast = app.screen.query_one("Toast")
                rack = app.screen.query_one("ToastRack")
                self.assertEqual(rack.styles.dock, "none")
                self.assertEqual(rack.styles.position, "absolute")
                self.assertEqual(rack.styles.align_horizontal, "right")
                self.assertEqual(toast.styles.width.value, 60)
                self.assertEqual(toast.styles.background.a, 0)
                self.assertGreater(toast.region.width, 0)
                self.assertGreater(toast.region.height, 0)
                self.assertGreaterEqual(toast.region.y, rack.region.y)
                self.assertTrue(toast.display)
                self.assertGreater(toast.region.height, 0)
                self.assertLessEqual(toast.region.right, 80)
                self.assertLessEqual(toast.region.bottom, 24)
                await pilot.pause(1.2)
                self.assertFalse(
                    any(
                        "Visible notification" in str(toast.render())
                        for toast in app.screen.query("Toast")
                    )
                )
                app._notifications.clear()
                app._refresh_notifications()
                await pilot.pause()
                await pilot.click("#recent-commands")
                await pilot.pause(0.1)
                with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
                    "command_deck.interface.tui.subprocess.run"
                ):
                    await pilot.click("#recent-copy-0")
                await pilot.pause()
                self.assertTrue(app.screen.query("Toast"))
                self.assertTrue(app.screen.query("#recent-dialog"))

    async def test_appearance_shortcut_and_readable_modal_surfaces(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            base = app.screen
            for width, height in ((100, 35), (80, 24)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                self.assertFalse(
                    app.query("#shortcut, #run, #settings-button, #actions")
                )
                self.assertFalse(app.query("Footer, FooterKey"))
                await pilot.press("ctrl+a")
                await pilot.pause()
                self.assertTrue(app.screen.query("#settings-dialog"))
                self.assertEqual(base.styles.opacity, 1.0)
                self.assertEqual(app.screen.styles.background.a, 0)
                await pilot.press("escape")
                await pilot.pause()
                self.assertEqual(base.styles.opacity, 1.0)
            await pilot.click("#manage")
            await pilot.pause()
            self.assertEqual(base.styles.opacity, 1.0)
            await pilot.resize_terminal(100, 35)
            await pilot.click("#new")
            await pilot.pause()
            self.assertTrue(app.screen.query("#dialog"))
            self.assertEqual(base.styles.opacity, 1.0)
            await pilot.click("#cancel")
            await pilot.pause()
            self.assertEqual(base.styles.opacity, 1.0)

    async def test_foreground_selection_guard_and_small_tmux_pane(self):
        self.data["Development"]["Another"] = {"commands": ["echo another"]}
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(80, 14)) as pilot:
            await pilot.pause()
            self.assertFalse(app.query("#banner"))
            self.assertLessEqual(app.query_one("#workspace").region.bottom, 14)
            with patch(
                "command_deck.interface.tui_execution.launch_in_terminal"
            ) as launch:
                app.launch_confirmed(
                    [("Development", "Sample"), ("Development", "Another")]
                )
                launch.assert_not_called()
                await pilot.pause()
                self.assertIn(
                    "one foreground",
                    "\n".join(
                        notification.message for notification in app._notifications
                    ),
                )
            app.categories["Development"]["Another"]["status_popup"] = True
            with patch.object(app, "_launch_next") as next_command:
                app.launch_confirmed(
                    [("Development", "Sample"), ("Development", "Another")]
                )
                next_command.assert_not_called()
                app.launch_confirmed(
                    [("Development", "Another"), ("Development", "Sample")]
                )
                next_command.assert_called_once()

    async def test_status_messages_use_toasts_without_a_status_row(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35), notifications=True) as pilot:
            await pilot.pause()
            self.assertFalse(app.query("#status"))
            self.assertEqual(
                app.query_one("#workspace").region.y,
                0,
            )
            app.set_status("Could not save: [literal] settings")
            await pilot.pause()
            notice = next(
                notification
                for notification in app._notifications
                if "Could not save" in notification.message
            )
            self.assertFalse(notice.markup)
            self.assertTrue(app.screen.query("Toast"))
            await pilot.click("#manage")
            app.set_status("Category already exists.")
            await pilot.pause()
            self.assertTrue(app.screen.query("Toast"))

    async def test_keyboard_shortcuts_work_without_footer(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 24)) as pilot:
            self.assertFalse(app.query("#mini-terminal, Footer, FooterKey"))
            for key, action in (
                ("ctrl+r", "action_refresh"),
                ("ctrl+t", "action_top_commands"),
                ("ctrl+s", "action_save_history"),
                ("ctrl+a", "action_appearance"),
                ("ctrl+q", "action_quit"),
            ):
                with self.subTest(key=key), patch.object(app, action) as invoked:
                    app.query_one("#command-table").focus()
                    await pilot.press(key)
                    invoked.assert_called_once()

    async def test_right_borders_stay_single_cell_and_fit_narrow_windows(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            for width, height in ((100, 35), (80, 24), (60, 24), (40, 24), (100, 35)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                for selector in (
                    "#browser",
                    "#preview-card",
                ):
                    widget = app.query_one(selector)
                    self.assertLessEqual(widget.region.right, width, selector)
                    strips = widget.render_lines(Region(0, 0, *widget.region.size))
                    self.assertTrue(strips)
                    if selector == "#browser":
                        for strip in strips:
                            self.assertFalse(set(strip.text) & set("╭╮╰╯│─"), selector)
                    else:
                        self.assertIn("╭", strips[0].text)
                        self.assertIn("╮", strips[0].text)
                for button in app.query("#main-actions Button"):
                    button.focus()
                    await pilot.pause()
                    self.assertLessEqual(button.region.right, width)
                    self.assertGreaterEqual(button.region.x, 0)
                self.assertFalse(app.screen.show_horizontal_scrollbar)
                self.assertFalse(app.screen.show_vertical_scrollbar)

    async def test_docs_server_stops_when_textual_window_closes(self):
        app = CommandDeck()
        with patch.object(app.docs_server, "stop") as stop:
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.press("ctrl+q")
                await pilot.pause()
            stop.assert_called_once_with()

    async def test_docs_startup_button_and_failure_notifications(self):
        app = CommandDeck()
        with patch.object(
            app.docs_server, "start", return_value="http://127.0.0.1:54321/"
        ) as start, patch(
            "command_deck.interface.tui.webbrowser.open", return_value=True
        ) as browser:
            async with app.run_test(size=(80, 24)) as pilot:
                self.docs_start.assert_called_once_with()
                await pilot.pause()
                await pilot.click("#launch-docs")
                self.docs_start.assert_called_with(open_browser=True)
                with patch.object(app, "call_from_thread") as notify:
                    app.prepare_docs(False)
                    browser.assert_not_called()
                    app.prepare_docs(True)
                    browser.assert_called_once_with("http://127.0.0.1:54321/")
                    start.side_effect = OSError("Address already in use")
                    browser.reset_mock()
                    app.prepare_docs(True)
                    browser.assert_not_called()
                    self.assertIn("Address already in use", notify.call_args.args[1])
                    self.assertEqual(notify.call_args.kwargs["severity"], "warning")

    async def test_single_click_selects_double_click_and_enter_launch_once(self):
        self.data["Development"]["Another"] = {"commands": ["echo another"]}
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch.object(app, "launch") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                table = app.query_one("#command-table")
                await pilot.click(table, offset=(4, 1))
                await pilot.pause()
                launch.assert_not_called()
                await pilot.click(table, offset=(4, 2))
                await pilot.pause()
                self.assertEqual(app.selected(), ("Development", "Another"))
                launch.assert_not_called()
                await pilot.double_click(table, offset=(4, 2))
                await pilot.pause()
                launch.assert_called_once_with([("Development", "Another")])
                launch.reset_mock()
                table.focus()
                await pilot.press("enter")
                launch.assert_called_once_with([("Development", "Another")])

    async def test_button_labels_have_visible_content_rows(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            for control in app.query("Button, Input, Select"):
                self.assertEqual(
                    control.region.height,
                    1,
                    control.id,
                )
            for button in app.query(Button):
                self.assertGreaterEqual(button.content_size.height, 1, button.id)
                self.assertGreaterEqual(
                    button.content_size.width, len(str(button.label)), button.id
                )
                self.assertLessEqual(button.region.bottom, app.size.height, button.id)
                rendered = "".join(
                    strip.text
                    for strip in button.render_lines(Region(0, 0, *button.region.size))
                )
                self.assertIn(str(button.label), rendered, button.id)
            await pilot.resize_terminal(80, 24)
            await pilot.pause()
            for button in app.query(Button):
                self.assertGreaterEqual(button.content_size.height, 1, button.id)
                self.assertLessEqual(button.region.right, app.size.width, button.id)
                self.assertLessEqual(button.region.bottom, app.size.height, button.id)
            await pilot.resize_terminal(100, 45)
            await pilot.press("ctrl+n")
            await pilot.pause()
            for control in app.screen.query("Button, Input, Select"):
                self.assertEqual(control.region.height, 1, control.id)
            self.assertGreaterEqual(app.screen.query_one(TextArea).region.height, 10)
            dialog = app.screen.query_one("#dialog")
            fields = dialog.query(".editor-field")
            self.assertEqual(len(fields), 4)
            for field in fields:
                self.assertEqual(field.region.height, 2)
                self.assertEqual(field.query_one(Label).region.width, 20)
            self.assertGreaterEqual(app.screen.query_one(TextArea).region.height, 4)
            self.assertEqual(app.query_one("#main-actions").styles.background.a, 0)
            self.assertFalse(app.query("#copy, #preview-actions"))
            for button in app.screen.query(Button):
                self.assertGreaterEqual(button.content_size.height, 1, button.id)

    async def test_compact_browser_scrolls_and_preview_stays_transparent(self):
        self.data["Development"] = {
            f"Command {index}": {
                "description": "Readable description",
                "starting_path": "",
                "commands": [f"echo {index}"],
                "new_window": False,
            }
            for index in range(30)
        }
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            for width, height in ((100, 35), (80, 24), (140, 50)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                workspace = app.query_one("#workspace")
                self.assertGreaterEqual(workspace.region.height, 5)
                self.assertFalse(app.query("#mini-terminal"))
                self.assertEqual(
                    app.query_one("#workspace").region.bottom,
                    app.query_one("#main-actions").region.bottom,
                )
                preview = app.query_one("#preview", Static)
                for strip in preview.render_lines(Region(0, 0, *preview.region.size)):
                    for segment in strip:
                        if (
                            segment.text.strip()
                            and segment.style.bgcolor
                            and not segment.style.bgcolor.is_default
                        ):
                            self.assertNotEqual(
                                segment.style.bgcolor.get_truecolor(), (0, 0, 0)
                            )
                app.query_one("#command-table").focus()
                await pilot.press("ctrl+end")
                await pilot.pause()
                self.assertEqual(app.selected()[1], "Command 29")
                rendered = "\n".join(
                    strip.text
                    for strip in preview.render_lines(
                        Region(0, 0, *preview.region.size)
                    )
                )
                self.assertIn("echo 29", rendered)
                for button in app.query(Button):
                    self.assertLessEqual(button.region.right, width)
                    self.assertLessEqual(button.region.bottom, height)
            await pilot.press("ctrl+n")
            await pilot.pause()
            description = app.screen.query_one("#description", Input)
            self.assertEqual(description.styles.background.a, 0)
            self.assertEqual(app.screen.query_one(TextArea).styles.background.a, 0)

    async def test_categories_toggle_by_enter_and_click_and_survive_refresh(self):
        self.data["Utilities"] = {
            "Clear cache": self.data["Development"]["Sample"].copy()
        }
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch.object(app, "launch") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                table = app.query_one("#command-table")
                table.focus()
                await pilot.press("up", "enter")
                await pilot.pause()
                self.assertEqual(table.row_count, 3)
                self.assertEqual(table.get_row_at(0)[0].plain, "DEVELOPMENT")
                self.assertIsNone(app.selected())
                self.assertIsNone(app.preview_selection)
                self.assertFalse(app.query("#run"))
                launch.assert_not_called()
                app.action_refresh()
                await pilot.pause()
                self.assertEqual(table.row_count, 3)
                self.assertEqual(table.get_row_at(2)[0].plain, "- Clear cache")
                table.focus()
                await pilot.press("down", "down", "enter")
                launch.assert_called_once_with([("Utilities", "Clear cache")])
                launch.reset_mock()
                table.move_cursor(row=1)
                await pilot.pause()
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(table.row_count, 2)
                self.assertIsNone(app.selected())
                self.assertIn(
                    "expand/collapse", app.query_one("#preview").render().plain
                )
                table.scroll_home(animate=False)
                await pilot.pause()
                await pilot.click(table, offset=(3, 0))
                await pilot.pause()
                self.assertEqual(table.row_count, 3)
                self.assertEqual(table.get_row_at(1)[0].plain, "- Sample")
                self.assertEqual(app.collapsed_categories, {"Utilities"})
                launch.assert_not_called()
                table.focus()
                await pilot.press("down")
                app.action_refresh()
                await pilot.pause()
                self.assertEqual(app.selected(), ("Development", "Sample"))

    async def test_grouped_commands_navigate_headings_without_numbers(self):
        self.data["Utilities"] = {
            "Clear cache": self.data["Development"]["Sample"].copy()
        }
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch.object(app, "launch") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                table = app.query_one("#command-table")
                self.assertEqual(len(table.columns), 1)
                self.assertEqual(table.get_row_at(0)[0].plain, "DEVELOPMENT")
                self.assertEqual(table.get_row_at(2)[0].plain, "UTILITIES")
                self.assertEqual(table.get_row_at(3)[0].plain, "- Clear cache")
                table.focus()
                await pilot.press("down")
                await pilot.pause()
                self.assertIsNone(app.selected())
                await pilot.press("down")
                await pilot.pause()
                self.assertEqual(app.selected(), ("Utilities", "Clear cache"))
                await pilot.press("enter")
                launch.assert_called_once()
                self.assertEqual(
                    launch.call_args.args[0], [("Utilities", "Clear cache")]
                )
                await pilot.press("up", "up")
                await pilot.pause()
                self.assertEqual(app.selected(), ("Development", "Sample"))
                self.assertGreater(
                    app.query_one("#preview-panel").region.width,
                    app.query_one("#browser").region.width,
                )

    async def test_preview_abbreviates_path_and_only_shows_enabled_options(self):
        details = self.data["Development"]["Sample"]
        details["starting_path"] = "/Users/example/" + "long-folder/" * 8 + "project"
        details["description"] = "A long description " * 80
        details["confirm_before_run"] = True
        details["status_popup"] = True
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            preview = app.query_one("#preview", Static)
            text = "\n".join(
                strip.text
                for strip in preview.render_lines(Region(0, 0, *preview.region.size))
            )
            self.assertIn("Path:", text)
            self.assertIn("…/er/", text)
            self.assertEqual(preview.tooltip, details["starting_path"])
            self.assertIn("Path:", text)
            self.assertIn("…/er/", text)
            self.assertIn("Confirm · Popup", " ".join(text.split()))
            self.assertIn("echo demo", text)
            scroll = app.query_one("#preview-scroll")
            self.assertGreater(scroll.virtual_size.height, scroll.content_size.height)
            scroll.scroll_end(animate=False)
            await pilot.pause()
            self.assertGreater(scroll.scroll_y, 0)
            app.categories["Development"]["Sample"]["confirm_before_run"] = False
            app.categories["Development"]["Sample"]["status_popup"] = False
            app.preview("Development", "Sample")
            await pilot.pause()
            self.assertNotIn("Confirm", preview.render().plain)
            self.assertNotIn("Popup", preview.render().plain)
            self.assertEqual(scroll.scroll_y, 0)
            details = app.categories["Development"]["Sample"]
            details["starting_path"] = ""
            details["confirm_before_run"] = True
            details["status_popup"] = True
            app.preview("Development", "Sample")
            self.assertIn("Confirm · Popup", preview.render().plain)
            details["confirm_before_run"] = False
            details["status_popup"] = False
            app.preview("Development", "Sample")
            self.assertIn("Description", preview.render().plain)
            self.assertNotIn("Path:", preview.render().plain)

    async def test_preview_avoids_repeated_path_without_changing_saved_command(self):
        details = self.data["Development"]["Sample"]
        details["starting_path"] = "/tmp/demo"
        details["commands"] = ["cd /tmp/demo && echo ready"]
        details["confirm_before_run"] = True
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            preview = app.query_one("#preview", Static)
            text = preview.render().plain
            self.assertEqual(text.count("/tmp/demo"), 1)
            self.assertNotIn("Path:", text)
            self.assertIn("cd /tmp/demo && echo ready", text)
            self.assertLess(text.index("Description"), text.index("Command"))
            self.assertIn("Confirm", text)
            self.assertEqual(preview.tooltip, "/tmp/demo")
            app.categories["Development"]["Sample"]["commands"] = ["echo ready"]
            app.preview("Development", "Sample")
            self.assertEqual(preview.render().plain.count("/tmp/demo"), 1)
            self.assertIn("Path:", preview.render().plain)

    async def test_preview_shows_description_then_optional_starting_path(self):
        self.data["Development"]["Sample"]["starting_path"] = "/tmp/demo folder"
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            await pilot.pause()
            preview = app.query_one("#preview", Static)
            rendered = "\n".join(
                strip.text
                for strip in preview.render_lines(Region(0, 0, *preview.region.size))
            )
            self.assertEqual(
                app.query_one("#preview-title", Static).render().plain, "Sample"
            )
            self.assertLess(rendered.index("A demo"), rendered.index("Path:"))
            self.assertIn("echo demo", rendered)
            self.assertIn("/tmp/demo folder", rendered)
            await pilot.click("#manage")
            await pilot.pause()
            await pilot.click("#edit")
            await pilot.pause()
            path = app.screen.query_one("#starting-path", Input)
            self.assertEqual(path.value, "/tmp/demo folder")
            path.value = ""
            await pilot.click("#save")
            await pilot.pause()
            details = config.load_lists()["Development"]["Sample"]
            self.assertEqual(details["starting_path"], "")
            preview = app.query_one("#preview", Static)
            rendered = "\n".join(
                strip.text
                for strip in preview.render_lines(Region(0, 0, *preview.region.size))
            )
            self.assertNotIn("Path:", rendered)

    async def test_mouse_selected_preview_copies_to_macos_clipboard(self):
        app = CommandDeck()
        with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
            "command_deck.interface.tui.subprocess.run"
        ) as copy:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                preview = app.query_one("#preview", Static)
                rendered_lines = preview.render_lines(
                    Region(0, 0, *preview.region.size)
                )
                rendered = "\n".join(strip.text for strip in rendered_lines)
                self.assertIn("echo demo", rendered)
                description_line = next(
                    index
                    for index, strip in enumerate(rendered_lines)
                    if "A demo" in strip.text
                )
                command_line = next(
                    index
                    for index, strip in enumerate(rendered_lines)
                    if "echo demo" in strip.text
                )
                start = (
                    rendered_lines[description_line].text.index("A demo"),
                    description_line,
                )
                end = (
                    rendered_lines[command_line].text.index("echo demo")
                    + len("echo demo"),
                    command_line,
                )
                await pilot.mouse_down(preview, offset=start)
                await pilot.hover(preview, offset=end)
                await pilot.mouse_up(preview, offset=end)
                await pilot.pause()
                selected = app.screen.get_selected_text()
                self.assertIsNotNone(selected)
                self.assertIn("A demo", selected)
                self.assertIn("echo demo", selected)
                await pilot.press("ctrl+c")
                copy.assert_called_once_with(
                    ["/usr/bin/pbcopy"],
                    input=selected.encode("utf-8"),
                    capture_output=True,
                    check=True,
                    timeout=2,
                )
                self.assertEqual(app.clipboard, selected)

    async def test_copy_editor_selection(self):
        app = CommandDeck()
        with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
            "command_deck.interface.tui.subprocess.run"
        ) as copy:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.press("ctrl+n")
                editor = app.screen.query_one(TextArea)
                editor.text = "echo first\necho second"
                editor.focus()
                await pilot.press("f7", "ctrl+c")
                self.assertEqual(
                    copy.call_args.kwargs["input"], b"echo first\necho second"
                )

    async def test_preview_clicks_copy_path_or_command_without_changing_style(self):
        details = self.data["Development"]["Sample"]
        details["starting_path"] = "/tmp/Café folder's files"
        details["confirm_before_run"] = True
        details["status_popup"] = True
        details["commands"] = ["printf 'hello'", "echo done"]
        self.path.write_text(config.tomli_w.dumps(self.data))
        app = CommandDeck()
        with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
            "command_deck.interface.tui.subprocess.run"
        ) as clipboard, patch.object(app, "notify") as notify:
            async with app.run_test(size=(100, 50)) as pilot:
                for choice, text, label in (
                    ("copy-path", details["starting_path"], "Path"),
                    ("copy-command", "printf 'hello' && echo done", "Command"),
                ):
                    preview = app.query_one("#preview")
                    target = "Path:" if choice == "copy-path" else "printf"
                    rendered_lines = preview.render_lines(
                        Region(0, 0, *preview.region.size)
                    )
                    line = next(
                        index
                        for index, strip in enumerate(rendered_lines)
                        if target in strip.text
                    )
                    column = rendered_lines[line].text.index(target)
                    before = rendered_lines[line]
                    await pilot.click(preview, offset=(column, line))
                    await pilot.pause()
                    after = preview.render_lines(
                        Region(0, line, preview.region.width, 1)
                    )[0]
                    self.assertEqual(before.text, after.text)
                    self.assertEqual(
                        [
                            (s.style.color, s.style.bgcolor, s.style.underline)
                            for s in before
                        ],
                        [
                            (s.style.color, s.style.bgcolor, s.style.underline)
                            for s in after
                        ],
                    )
                    self.assertEqual(clipboard.call_args.kwargs["input"], text.encode())
                    self.assertEqual(app.clipboard, text)
                    notify.assert_called_with(f"{label} copied to clipboard.")
                clipboard.reset_mock()
                notify.reset_mock()
                await pilot.click(preview, offset=(2, 0))
                await pilot.pause()
                clipboard.assert_not_called()
                notify.assert_not_called()
                app.categories["Development"]["Sample"]["starting_path"] = ""
                app.action_copy_preview("copy-path")
                await pilot.pause()
                clipboard.assert_not_called()
                notify.assert_called_once_with(
                    "This command has no starting path configured.", severity="warning"
                )
                notify.reset_mock()
                clipboard.side_effect = subprocess.TimeoutExpired("/usr/bin/pbcopy", 2)
                command_lines = preview.render_lines(Region(0, 0, *preview.region.size))
                command_line = next(
                    index
                    for index, strip in enumerate(command_lines)
                    if "printf" in strip.text
                )
                command_column = command_lines[command_line].text.index("printf")
                await pilot.click(preview, offset=(command_column, command_line))
                await pilot.pause()
                notify.assert_called_once_with(
                    "Could not copy to the macOS clipboard.", severity="error"
                )
                app.categories = {}
                app.populate()
                await pilot.pause()
                clipboard.reset_mock()
                app.action_copy_preview("copy-command")
                await pilot.pause()
                clipboard.assert_not_called()
                self.assertFalse(app.query("#copy"))

    async def test_manage_menu_and_preview_actions_use_live_theme(self):
        app = CommandDeck()
        async with app.run_test(size=(100, 35)) as pilot:
            data = {
                "__theme__": {
                    "main_actions_background": "#123456",
                    "edit_button": "#abcdef",
                    "primary": "#654321",
                    "small_dialog_background": "#234567",
                },
                **self.data,
            }
            self.path.write_text(
                config.CONFIG_VERSION + "\n" + config.tomli_w.dumps(data)
            )
            app.action_refresh()
            await pilot.pause()
            self.assertEqual(
                {button.id for button in app.query("#main-actions Button")},
                {"options", "import-submit"},
            )
            self.assertFalse(app.query("#copy, #preview-actions"))
            for width, height in ((100, 35), (80, 24)):
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                actions = app.query_one("#main-actions")
                preview = app.query_one("#preview")
                heading = app.query_one("#preview-title")
                self.assertEqual(heading.region.x, preview.region.x)
                self.assertEqual(heading.region.right, preview.region.right)
                workspace = app.query_one("#workspace")
                self.assertEqual(actions.region.x, 0)
                self.assertEqual(actions.region.bottom, workspace.region.bottom)
                self.assertEqual(actions.styles.background.a, 0)
                await pilot.click("#manage")
                await pilot.pause()
                self.assertEqual(
                    {button.id for button in app.screen.query(Button)},
                    {
                        "new",
                        "edit",
                        "delete",
                        "new-category",
                        "delete-category",
                        "cancel",
                    },
                )
                self.assertEqual(
                    app.screen.query_one("#small-dialog").styles.background.a, 0
                )
                for button in app.screen.query(Button):
                    self.assertLessEqual(button.region.right, width)
                    self.assertLessEqual(button.region.bottom, height)
                await pilot.click("#cancel")
            await pilot.resize_terminal(100, 35)
            await pilot.pause()
            await pilot.click("#manage")
            await pilot.click("#new-category")
            await pilot.pause()
            app.screen.query_one(Input).value = "Added category"
            await pilot.click("#save")
            await pilot.pause()
            self.assertIn("Added category", config.load_lists())
            app.categories["Added category"]["Temporary command"] = self.data[
                "Development"
            ]["Sample"].copy()
            config.save_lists(
                {
                    name: entries
                    for name, entries in app.categories.items()
                    if name != history.POPULAR_CATEGORY
                }
            )
            app.action_refresh()
            category_row = next(
                index
                for index, entry in enumerate(app.table_rows)
                if entry is not None and entry[0] == "Added category"
            )
            app.query_one("#command-table").move_cursor(row=category_row)
            await pilot.pause()
            await pilot.click("#manage")
            await pilot.click("#delete-category")
            await pilot.pause()
            await pilot.click("#confirm")
            await pilot.pause()
            self.assertNotIn("Added category", config.load_lists())
            await pilot.click("#manage")
            await pilot.click("#new")
            await pilot.pause()
            app.screen.query_one("#command-title", Input).value = "From menu"
            app.screen.query_one(TextArea).text = "pwd"
            await pilot.click("#save")
            await pilot.pause()
            row = next(
                index
                for index, entry in enumerate(app.table_rows)
                if entry is not None and entry[1] == "From menu"
            )
            app.query_one("#command-table").move_cursor(row=row)
            await pilot.pause()
            await pilot.click("#manage")
            await pilot.click("#delete")
            await pilot.pause()
            await pilot.click("#confirm")
            await pilot.pause()
            self.assertNotIn("From menu", config.load_lists()["Development"])
            self.assertEqual(config.load_theme(), data["__theme__"])

    async def test_manage_opens_active_toml_in_text_editor(self):
        app = CommandDeck()
        with patch(
            "command_deck.interface.tui.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0),
        ) as opened:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                await pilot.click("#config")
                await pilot.click("#edit-toml")
                await pilot.pause()
                opened.assert_called_once_with(
                    ["open", "-t", str(self.path)], check=False
                )
                self.assertIn(
                    "Opened config in your text editor",
                    "\n".join(
                        notification.message for notification in app._notifications
                    ),
                )
                settings = self.path.read_text()
                self.assertIn("__theme__", settings)
                for color in deck_theme.DEFAULT_COLORS:
                    self.assertIn(color, settings)
                self.assertIn("Development", settings)
                await pilot.click("#config")
                await pilot.click("#refresh")
                await pilot.pause()
                self.assertIn(
                    "Config loaded",
                    "\n".join(
                        notification.message for notification in app._notifications
                    ),
                )

    async def test_removed_history_buttons_are_available_as_keyboard_shortcuts(self):
        app = CommandDeck()
        with patch.object(
            history, "save_history_text", return_value=self.path
        ) as save, patch(
            "command_deck.interface.tui.subprocess.run"
        ) as open_file, patch.object(
            history, "popular_commands", return_value=[("echo popular", 3)]
        ):
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.press("ctrl+t")
                await pilot.pause()
                self.assertTrue(
                    any(
                        "echo popular" in str(widget.render())
                        for widget in app.screen.query(Static)
                    )
                )
                await pilot.click("#close")
                await pilot.press("ctrl+s")
                await pilot.pause()
                save.assert_called_once()
                open_file.assert_called_once_with(["open", str(self.path)], check=False)
                self.path.write_text(
                    config.CONFIG_VERSION
                    + "\n"
                    + config.tomli_w.dumps({"Reloaded": {}})
                )
                await pilot.press("ctrl+r")
                await pilot.pause()
                self.assertIn("Reloaded", app.categories)

    async def test_clipboard_failure_is_reported_without_quitting(self):
        app = CommandDeck()
        with patch("command_deck.interface.tui.sys.platform", "darwin"), patch(
            "command_deck.interface.tui.subprocess.run",
            side_effect=subprocess.TimeoutExpired("/usr/bin/pbcopy", 2),
        ), patch.object(app, "notify") as notify:
            async with app.run_test():
                notify.reset_mock()
                app.copy_to_clipboard("echo demo")
                notify.assert_called_once_with(
                    "Could not copy to the macOS clipboard.", severity="error"
                )
                self.assertEqual(app.clipboard, "")
                self.assertTrue(app.is_running)

    async def test_command_preview_and_name_based_launch(self):
        app = CommandDeck()
        with patch.object(app, "launch") as launch:
            async with app.run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                entries = [row for row in app.table_rows if row is not None]
                self.assertEqual(entries[0], ("Development", "Sample"))
                self.assertFalse(app.query("#shortcut"))
                self.assertNotIn(history.POPULAR_CATEGORY, [row[0] for row in entries])
                preview = app.query_one("#preview")
                rendered = "\n".join(
                    strip.text
                    for strip in preview.render_lines(
                        Region(0, 0, *preview.region.size)
                    )
                )
                self.assertIn("echo demo", rendered)
                launch.assert_not_called()
                await pilot.press("1", "1")
                launch.assert_not_called()
                app.screen_stack[0].query_one("#command-table").focus()
                await pilot.press("enter")
                launch.assert_called_once_with([("Development", "Sample")])
