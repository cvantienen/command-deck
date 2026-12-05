"""Standalone animation window, independent of the command workspace."""

from textual.app import App, ComposeResult
from textual.binding import Binding

from command_deck.interface.animation_widget import TerminalAnimation
from command_deck.interface.widgets import TerminalBackgroundFilter


class BannerApp(App):
    TITLE = "Command Deck Animation"
    CSS = """
    Screen { background: transparent; align: center middle; }
    TerminalAnimation {
        width: 100%; height: 100%; max-width: 160; max-height: 60;
        background: transparent;
    }
    """
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("ctrl+q", "quit", "Quit", priority=True),
    ]

    def get_line_filters(self):
        return [*super().get_line_filters(), TerminalBackgroundFilter()]

    def compose(self) -> ComposeResult:
        yield TerminalAnimation(id="banner")


def run_banner() -> int:
    BannerApp().run()
    return 0
