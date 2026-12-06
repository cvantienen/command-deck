"""Animation and preview processes inside the owned Command Deck workspace."""

from textual.app import App
from textual.binding import Binding
from textual.notifications import Notification

from command_deck.core import config
from command_deck.core.theme import palette, textual_theme
from command_deck.interface.animation_widget import TerminalAnimation
from command_deck.interface.sections import DescriptionBox
from command_deck.interface.styles import LAYOUT_CSS
from command_deck.interface.tui_browser import TuiBrowserMixin
from command_deck.interface.widgets import TerminalBackgroundFilter
from command_deck.shell.workspace import read_state, send_notification_action


class WorkspacePane(TuiBrowserMixin, App):
    CSS = LAYOUT_CSS + """
    WorkspacePane { background: transparent; }
    #preview-panel { width: 100%; height: 100%; }
    #preview-card { border: none; }
    #animation-box { width: 100%; height: 100%; align: center middle; }
    #animation-image { width: 100%; height: 100%; border: none; }
    """
    BINDINGS = [Binding("ctrl+q", "focus_browser", "Focus commands", priority=True)]

    def action_focus_browser(self):
        from command_deck.shell.terminal import owned_session, tmux

        try:
            session, _ = owned_session()
            browser = tmux(
                "show-options", "-qv", "-t", session, "@command-deck-browser"
            )
            if (
                browser
                and tmux("display-message", "-p", "-t", browser, "#{session_id}")
                == session
            ):
                tmux("select-pane", "-t", browser)
        except RuntimeError as error:
            self.notify(str(error), severity="warning")

    def __init__(self, role):
        super().__init__()
        self.role = role
        self.theme_colors = palette()
        self.layout_settings = dict(config.DEFAULT_LAYOUT)
        self.categories = {}
        self.preview_selection = None
        self._state = None
        self._forwarded_notifications = set()
        self.register_theme(textual_theme(self.theme_colors))
        self.theme = "command-deck"

    def get_css_variables(self):
        return super().get_css_variables() | {
            "deck-" + key.replace("_", "-"): value
            for key, value in (getattr(self, "theme_colors", None) or palette()).items()
        }

    def get_line_filters(self):
        return [*super().get_line_filters(), TerminalBackgroundFilter()]

    def compose(self):
        if self.role == "preview":
            yield DescriptionBox()
        else:
            from textual.containers import Container

            with Container(id="animation-box"):
                yield TerminalAnimation(
                    id="animation-image", square=False, fixed_width=160
                )

    def on_mount(self):
        self.poll_state()
        self.set_interval(0.2, self.poll_state)

    def on_resize(self):
        if self.role == "preview" and self.preview_selection:
            self.preview(*self.preview_selection, scroll_to_top=False)

    def _on_notify(self, event):
        if self.role == "preview":
            notification = event.notification
            send_notification_action("notify", notification.identity, {
                "message": notification.message,
                "title": notification.title,
                "severity": notification.severity,
                "timeout": notification.timeout if notification.timeout != float("inf") else None,
                "markup": notification.markup,
                "raised_at": notification.raised_at,
                "identity": notification.identity,
            })
        else:
            super()._on_notify(event)

    def _unnotify(self, notification, refresh=True):
        if notification.identity in self._forwarded_notifications:
            send_notification_action("dismiss", notification.identity)
        super()._unnotify(notification, refresh)

    def action_view_command_output(self, run_id):
        for notification in self._notifications:
            if f"app.view_command_output({run_id})" in notification.message:
                send_notification_action("view", notification.identity)
                self.action_focus_browser()
                return

    def sync_notifications(self, state):
        entries = state.get("notifications", [])
        identities = {entry["identity"] for entry in entries}
        for notification in list(self._notifications):
            if notification.identity in self._forwarded_notifications and notification.identity not in identities:
                super()._unnotify(notification, refresh=False)
        self._forwarded_notifications = identities
        for entry in entries:
            values = dict(entry)
            if values["timeout"] is None:
                values["timeout"] = float("inf")
            self._notifications.add(Notification(**values))
        self._refresh_notifications()

    def poll_state(self):
        state = read_state()
        if not isinstance(state, dict) or state == self._state:
            return
        self._state = state
        self.theme_colors = palette(state["colors"])
        self.layout_settings = config.DEFAULT_LAYOUT | config.validate_layout(
            state["layout"]
        )
        self.categories = state["categories"]
        self.register_theme(textual_theme(self.theme_colors))
        self.refresh_css(animate=False)
        if self.role == "animation":
            self.sync_notifications(state)
            widget = self.query_one(TerminalAnimation)
            widget.styles.width = "100%"
            widget.styles.height = "100%"
            widget.styles.max_width = "100%"
            widget.styles.max_height = "100%"
            interval = self.layout_settings["animation_rotation_seconds"]
            if widget.rotation_interval != interval:
                widget.rotation_interval = interval
                if widget._rotation_timer is not None:
                    widget._rotation_timer.stop()
                    widget._rotation_timer = widget.set_timer(
                        interval, widget._rotate_animation
                    )
        else:
            self.query_one("#preview-card").styles.padding = (
                self.layout_settings["preview_padding_y"],
                self.layout_settings["preview_padding_x"],
            )
            selection = state["selection"]
            if selection and selection[1] in self.categories.get(selection[0], {}):
                self.preview(*selection)
            else:
                self.preview_category(None)

    def action_copy_preview(self, choice):
        if not self.preview_selection:
            return
        details = self.categories[self.preview_selection[0]][self.preview_selection[1]]
        text = (
            str(details.get("starting_path", ""))
            if choice == "copy-path"
            else " && ".join(details["commands"])
        )
        import subprocess
        import sys

        if sys.platform == "darwin":
            try:
                subprocess.run(
                    ["/usr/bin/pbcopy"],
                    input=text,
                    text=True,
                    capture_output=True,
                    check=True,
                    timeout=2,
                )
            except (OSError, subprocess.SubprocessError):
                self.notify("Could not copy to the macOS clipboard", severity="error")
                return
        self.copy_to_clipboard(text)
        self.notify("Copied to clipboard")


def run_pane(role):
    WorkspacePane(role).run()
    return 0
