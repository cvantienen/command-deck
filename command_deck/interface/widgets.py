"""Small reusable building blocks for compact Textual menus."""

from dataclasses import dataclass

from rich.color import Color as RichColor
from rich.segment import Segment
from rich.style import Style
from textual.color import Color
from textual.filter import LineFilter
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label


class TerminalBackgroundFilter(LineFilter):
    def apply(self, segments: list[Segment], background: Color) -> list[Segment]:
        if background.a:
            return segments
        # Textual converts zero-alpha surfaces to RGB black before line filtering.
        result = []
        for segment in segments:
            style = segment.style
            if (
                style is not None
                and style.bgcolor is not None
                and not style.meta.get("animation_pixel", False)
                and style.bgcolor.get_truecolor() == (0, 0, 0)
            ):
                style += Style(bgcolor=RichColor.default())
                segment = Segment(segment.text, style, segment.control)
            result.append(segment)
        return result


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    variant: str = "default"


class FormField(Horizontal):
    def __init__(self, label: str, control: Widget):
        super().__init__(classes="editor-field")
        self.label = label
        self.control = control

    def compose(self) -> ComposeResult:
        yield Label(self.label)
        yield self.control
