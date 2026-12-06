"""Textual command browser, previews, keyboard shortcuts, and editing dialogs."""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.notifications import Notification, Notify
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static
from textual.widgets._toast import ToastRack

from command_deck.core import config
from command_deck.core.theme import palette, textual_theme
from command_deck.docs.server import DOCS_ERRORS, DocsServer
from command_deck.interface.sections import (
    ButtonBox,
    CommandBox,
    DescriptionBox,
    HeaderBox,
)
from command_deck.interface.styles import LAYOUT_CSS
from command_deck.interface.tui_actions import TuiActionsMixin
from command_deck.interface.tui_browser import TuiBrowserMixin
from command_deck.interface.tui_execution import TuiExecutionMixin
from command_deck.interface.widgets import TerminalBackgroundFilter
from command_deck.shell import history
from command_deck.shell.terminal import owned_session, resize_workspace, tmux
from command_deck.shell.workspace import ROLE_ENV, publish_state, read_notification_actions


class CommandDeck(TuiActionsMixin, TuiExecutionMixin, TuiBrowserMixin, App):
    TITLE = ""

    AUTO_FOCUS = "#command-table"
    CSS = LAYOUT_CSS
    CSS += """
    ToastRack Toast.-information { border-left: outer $deck-success; }
    ToastRack Toast.-warning { border-left: outer $deck-warning; }
    ToastRack Toast.-error { border-left: outer $deck-error; }
    """
    BINDINGS = [
        Binding("ctrl+r", "refresh", "Refresh", priority=True),
        Binding("ctrl+n", "new_command", "New command", show=False),
        Binding("ctrl+t", "top_commands", "Top commands", priority=True),
        Binding("ctrl+s", "save_history", "History", priority=True),
        Binding("ctrl+a", "appearance", "Appearance", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
    ]

    def __init__(self):
        super().__init__()
        self.pane_mode = os.environ.get(ROLE_ENV) == "browser"
        self._dialog_zoomed = False
        self.theme_colors = palette()
        self.layout_settings = dict(config.DEFAULT_LAYOUT)
        self.register_theme(textual_theme(self.theme_colors))
        self.theme = "command-deck"
        self.categories = {}
        self.table_rows = []
        self.category_rows = {}
        self.collapsed_categories = set()
        self.observed_config_text = None
        self.preview_selection = None
        self._clipboard_copy_succeeded = False
        self.docs_server = DocsServer()
        self.docs_worker = None
        self.command_runs = {}
        self.command_notifications = {}
        self.terminal_background_filter = TerminalBackgroundFilter()

    def get_line_filters(self):
        return [*super().get_line_filters(), self.terminal_background_filter]

    def get_css_variables(self) -> dict[str, str]:
        # Stylesheets may be parsed before Textual activates the registered theme.
        colors = getattr(self, "theme_colors", None) or palette()
        return super().get_css_variables() | {
            "deck-" + key.replace("_", "-"): value for key, value in colors.items()
        }

    def copy_to_clipboard(self, text: str) -> None:
        self._clipboard_copy_succeeded = False
        if sys.platform == "darwin":
            try:
                subprocess.run(
                    ["/usr/bin/pbcopy"],
                    input=text.encode("utf-8"),
                    capture_output=True,
                    check=True,
                    timeout=2,
                )
            except (OSError, subprocess.SubprocessError):
                self.notify("Could not copy to the macOS clipboard.", severity="error")
                return
        super().copy_to_clipboard(text)
        self._clipboard_copy_succeeded = True

    def compose(self) -> ComposeResult:
        with Vertical(id="root"):
            if not self.pane_mode:
                yield HeaderBox()
            with Horizontal(id="workspace"):
                yield CommandBox(id="browser")
                yield DescriptionBox()
            yield ButtonBox()

    def sync_workspace(self):
        if not self.pane_mode:
            return
        try:
            publish_state(
                {
                    "colors": self.theme_colors,
                    "layout": self.layout_settings,
                    "categories": self.categories,
                    "selection": self.preview_selection,
                    "notifications": [
                        {
                            "message": notification.message,
                            "title": notification.title,
                            "severity": notification.severity,
                            "timeout": notification.timeout if notification.timeout != float("inf") else None,
                            "markup": notification.markup,
                            "raised_at": notification.raised_at,
                            "identity": notification.identity,
                        }
                        for notification in self._notifications
                    ],
                }
            )
        except OSError as error:
            self.notify(f"Preview synchronization failed: {error}", severity="warning")

    def _refresh_notifications(self):
        if self.pane_mode:
            self.sync_workspace()
            if self.is_mounted:
                for rack in self.screen.query(ToastRack):
                    rack.display = False
            return
        super()._refresh_notifications()
        if self.is_mounted:
            header = self.screen_stack[0].query_one("#header")
            for rack in self.screen.query(ToastRack):
                rack.styles.offset = (header.region.x, header.region.y)
                rack.styles.width = header.region.width
                rack.styles.height = header.region.height

    def poll_notification_actions(self):
        for action in read_notification_actions():
            if action.get("action") == "notify":
                values = action.get("notification")
                if isinstance(values, dict):
                    if values.get("timeout") is None:
                        values["timeout"] = float("inf")
                    self._on_notify(Notify(Notification(**values)))
                continue
            identity = action.get("identity")
            notification = next(
                (item for item in self._notifications if item.identity == identity), None
            )
            if notification is None:
                continue
            if action.get("action") == "dismiss":
                self._unnotify(notification)
            elif action.get("action") == "view":
                run_id = next(
                    (key for key, value in self.command_notifications.items() if value.identity == identity), None
                )
                if run_id is not None:
                    self.action_view_command_output(run_id)
        self.sync_workspace()

    def push_screen(self, screen, callback=None, **kwargs):
        if self.pane_mode and not self._dialog_zoomed:
            try:
                owned_session()
                pane = os.environ.get("TMUX_PANE", "")
                zoomed = tmux(
                    "display-message", "-p", "-t", pane, "#{window_zoomed_flag}"
                )
                if zoomed == "0":
                    tmux("resize-pane", "-Z", "-t", pane)
                    self._dialog_zoomed = True
            except RuntimeError as error:
                self.notify(str(error), severity="warning")
        return super().push_screen(screen, callback, **kwargs)

    def on_screen_resume(self):
        if self.pane_mode and self._dialog_zoomed and len(self.screen_stack) == 1:
            try:
                owned_session()
                pane = os.environ.get("TMUX_PANE", "")
                if (
                    tmux("display-message", "-p", "-t", pane, "#{window_zoomed_flag}")
                    == "1"
                ):
                    tmux("resize-pane", "-Z", "-t", pane)
            except RuntimeError:
                pass
            self._dialog_zoomed = False

    def on_resize(self, event):
        self.query_one("#workspace").set_class(event.size.width < 80, "narrow")
        self.query_one("#workspace").styles.min_height = (
            1 if event.size.height < 12 else 2 if event.size.height < 20 else 6
        )
        self.update_banner_height(event.size.height, event.size.width)
        self.call_after_refresh(self._refresh_notifications)
        preview_selection = getattr(self, "preview_selection", None)
        if preview_selection:
            scroll = self.query_one("#preview-scroll")
            scroll_y = scroll.scroll_y
            self.preview(*preview_selection, scroll_to_top=False)
            scroll.scroll_y = scroll_y

    def on_mount(self):
        if self.pane_mode:
            self.query_one("#preview-panel").display = False
            self.query_one("#browser").styles.width = "1fr"
            self.query_one("#browser").styles.margin = 0
            self.set_interval(0.25, self.on_screen_resume)
            self.set_interval(0.2, self.poll_notification_actions)
        self.query_one(DataTable).add_column("Commands", width=1)
        self.action_refresh()
        self.set_interval(1, self.check_config_changes)
        self.start_docs()

    def check_config_changes(self):
        try:
            text = config.CONFIG_PATH.read_text(encoding="utf-8")
        except OSError:
            return
        if text != self.observed_config_text:
            self.action_refresh()

    def start_docs(self, open_browser=False):
        if self.docs_worker is not None and not self.docs_worker.is_finished:
            if open_browser:
                self.notify("Documentation is starting; try Launch Docs again shortly.")
            return
        self.docs_worker = self.run_worker(
            lambda: self.prepare_docs(open_browser), thread=True, exit_on_error=False
        )

    def prepare_docs(self, open_browser):
        try:
            url = self.docs_server.start()
            if open_browser and not webbrowser.open(url):
                self.call_from_thread(
                    self.notify, f"Open documentation at {url}", severity="warning"
                )
        except DOCS_ERRORS as error:
            self.call_from_thread(
                self.notify, f"Documentation unavailable: {error}", severity="warning"
            )

    def action_refresh(self):
        try:
            self.observed_config_text = (
                config.CONFIG_PATH.read_text(encoding="utf-8")
                if config.CONFIG_PATH.exists()
                else None
            )
            categories = config.load_lists()
            colors = palette(config.load_theme())
            layout = config.load_layout()
            text = config.CONFIG_PATH.read_text(encoding="utf-8")
        except (RuntimeError, OSError, ValueError) as error:
            self.set_status(f"Config error — last valid menu retained: {error}")
            return
        if colors != self.theme_colors:
            self.theme_colors = colors
            self.register_theme(textual_theme(colors))
            self.refresh_css(animate=False)
        self.apply_layout_settings(layout)
        categories[history.POPULAR_CATEGORY] = history.popular_category()
        self.categories = categories
        self.observed_config_text = text
        self.populate()
        self.set_status(f"Config loaded · {config.CONFIG_PATH}")

    def apply_theme_colors(self, colors):
        self.theme_colors = palette(colors)
        self.register_theme(textual_theme(self.theme_colors))
        if self.is_mounted:
            self.refresh_css(animate=False)
            base_screen = self.screen_stack[0]
            table = base_screen.query_one("#command-table", DataTable)
            row = table.cursor_row
            if 0 <= row < len(self.table_rows) and self.table_rows[row] is not None:
                self.preview(*self.table_rows[row][:2])
        self.sync_workspace()

    def update_banner_height(self, terminal_height=None, terminal_width=None):
        if self.pane_mode:
            return
        height = self.size.height if terminal_height is None else terminal_height
        preferred = self.layout_settings["banner_height"]
        width = self.size.width if terminal_width is None else terminal_width
        columns = max(1, min(8, width // 10))
        action_rows = (8 + columns - 1) // columns
        banner_height = min(preferred, max(1, height - action_rows - 1), max(8, height - 9))
        for selector in ("#header", "#banner"):
            self.screen_stack[0].query_one(selector).styles.height = banner_height

    def apply_layout_settings(self, layout):
        previous = self.layout_settings
        self.layout_settings = config.DEFAULT_LAYOUT | config.validate_layout(layout)
        if (
            self.is_mounted
            and self.pane_mode
            and any(
                previous[key] != self.layout_settings[key]
                for key in (
                    "banner_height",
                    "workspace_shell_percent",
                    "workspace_browser_percent",
                )
            )
        ):
            try:
                resize_workspace(self.layout_settings)
            except RuntimeError as error:
                self.notify(str(error), severity="warning")
        if self.is_mounted:
            self.update_banner_height()
            for prefix, selector in (
                ("browser", "#browser"),
                ("preview", "#preview-card"),
            ):
                self.screen_stack[0].query_one(selector).styles.padding = (
                    self.layout_settings[f"{prefix}_padding_y"],
                    self.layout_settings[f"{prefix}_padding_x"],
                )
        self.sync_workspace()

    @on(DataTable.RowHighlighted)
    def highlighted(self, event):
        TuiBrowserMixin.highlighted(self, event)

    @on(DataTable.RowSelected)
    def row_selected(self, event):
        TuiBrowserMixin.row_selected(self, event)

    @on(Button.Pressed)
    def button_pressed(self, event):
        TuiActionsMixin.button_pressed(self, event)

    def set_status(self, message):
        self.notify(message, markup=False)

    async def _shutdown(self):
        try:
            await super()._shutdown()
        finally:
            for status in self.command_runs.values():
                await status.stop_process()
            self.docs_server.stop()


def run_tui() -> int:
    app = CommandDeck()
    try:
        app.run()
    finally:
        app.docs_server.stop()
    return 0
