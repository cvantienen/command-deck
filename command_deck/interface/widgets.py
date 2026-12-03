"""Small reusable building blocks for compact Textual menus."""

from dataclasses import dataclass

from rich.cells import cell_len
from rich.color import Color as RichColor
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual.color import Color
from textual.filter import LineFilter
from textual import events, on
from textual.message import Message
from textual.reactive import reactive
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Button, DataTable, Label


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


class ColorSlider(Widget, can_focus=True):
    value = reactive(0)

    class Changed(Message):
        def __init__(self, slider):
            super().__init__()
            self.slider = slider
            self.value = slider.value

    def __init__(self, channel, **kwargs):
        super().__init__(**kwargs)
        self.channel = channel
        self.dragging = False
        self.tooltip = "Drag or click · ←/→ adjust · Home/End · Shift+arrow steps by 16"

    def validate_value(self, value):
        return max(0, min(255, int(value)))

    def watch_value(self):
        self.post_message(self.Changed(self))

    def set_from_mouse(self, event):
        width = max(1, self.content_size.width - 1)
        x = event.screen_x - self.content_region.x
        self.value = round(max(0, min(width, x)) * 255 / width)

    def on_mouse_down(self, event: events.MouseDown):
        if event.button == 1:
            event.stop()
            self.focus()
            self.dragging = True
            self.capture_mouse()
            self.set_from_mouse(event)

    def on_mouse_move(self, event: events.MouseMove):
        if self.dragging:
            self.set_from_mouse(event)

    def on_mouse_up(self, event: events.MouseUp):
        if self.dragging:
            self.set_from_mouse(event)
            self.dragging = False
            self.release_mouse()
            event.stop()

    def on_key(self, event: events.Key):
        steps = {
            "left": -1,
            "down": -1,
            "right": 1,
            "up": 1,
            "shift+left": -16,
            "shift+right": 16,
        }
        if event.key in steps:
            self.value += steps[event.key]
        elif event.key == "home":
            self.value = 0
        elif event.key == "end":
            self.value = 255
        else:
            return
        event.stop()
        event.prevent_default()

    def render(self):
        width = max(1, self.content_size.width)
        position = round(self.value * (width - 1) / 255)
        text = Text()
        for index in range(width):
            level = round(index * 255 / max(1, width - 1))
            rgb = [0, 0, 0]
            rgb[self.channel] = level
            text.append(
                "◆" if index == position else "━",
                style=f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}",
            )
        return text


class CommandTable(DataTable):
    async def _on_click(self, event: events.Click):
        event.prevent_default()
        event.stop()
        if event.button != 1 or event.style.meta.get("out_of_bounds", False):
            return
        row = int(event.y - self.gutter.top + self.scroll_y)
        if not 0 <= row < self.row_count:
            return
        self.focus()
        self.move_cursor(row=row)
        if row in self.app.category_rows:
            if event.chain == 1:
                self.app.toggle_category(row)
        elif event.chain == 2:
            self.app.run_selected()

    def on_resize(self):
        for column in self.columns.values():
            column.width = max(1, self.content_size.width - 2 * self.cell_padding)
        self.refresh(layout=True)


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    variant: str = "default"


class ActionBar(Horizontal):
    def __init__(self, *actions: Action, id: str | None = None):
        super().__init__(id=id, classes="buttons")
        self.actions = actions

    def compose(self) -> ComposeResult:
        for action in self.actions:
            button = Button(
                action.label,
                id=action.id,
                variant=action.variant,
                compact=self.id == "main-actions",
            )
            yield button

    def on_mount(self):
        if self.id == "main-actions":
            for button in self.query(Button):
                button.styles.line_pad = 0
                button.tooltip = {
                    "settings": "Appearance: theme and panel padding",
                    "config": "Open the config file or reload configuration",
                    "recent-history": "Top commands from shell history",
                    "save-history": "Export and open shell history",
                    "new-category": "Create a new category",
                }.get(button.id, button.label.plain)


    @on(events.DescendantFocus)
    def scroll_focused_action(self, event):
        if self.id == "main-actions":
            self.scroll_to_widget(event.widget, animate=False, force=True)


class FormField(Horizontal):
    def __init__(self, label: str, control: Widget):
        super().__init__(classes="editor-field")
        self.label = label
        self.control = control

    def compose(self) -> ComposeResult:
        yield Label(self.label)
        yield self.control
