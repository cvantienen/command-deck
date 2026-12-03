#!/usr/bin/env python3
"""
textual_showcase.py - a bunch of compact Textual mini-examples in ONE file.

Run:
    pip install -U textual
    python textual_showcase.py            # normal
    textual run --dev textual_showcase.py # live CSS reload + `textual console` logging

Keys:  1-8 jump to a tab | t cycle theme | ctrl+p command palette | q quit

Patterns shown (each one is small enough to copy/paste into your own widgets):
  1  Dashboard : CSS grid layout, StatCard, Sparkline, DataTable live-update + sort, RichLog
  2  Widget Kit: custom render() widgets (Gauge, HBars, Heatmap), CSS-only badges, component classes
  3  Forms     : Input validators, Switch, Select (theme), RadioSet, Collapsible, Markdown, tooltips
  4  Messages  : custom Message, @on(selector), reactive + compute_, focusable widget + BINDINGS
  5  Workers   : @work async background job, ProgressBar, RichLog, `loading` overlay
  6  Explorer  : DirectoryTree + Rich Syntax preview
  7  Effects   : styles.animate (opacity/width/background + easing), Digits clock, Pretty
  8  Modals    : ModalScreen[bool] with callback, notify() toasts, custom command-palette provider

Efficiency tips baked in:
  * render() widgets return ONE Rich Text (cheap) instead of mounting dozens of child widgets
  * reactive attributes auto-refresh only the widget that changed
  * one shared App-level reactive (`live`) pauses every timer at once
  * DataTable.update_cell() by key instead of clearing/rebuilding tables
  * deque(maxlen=N) for rolling series; RichLog(max_lines=N) to cap memory
"""
from __future__ import annotations

import asyncio
import random
import time
from collections import deque
from functools import partial
from pathlib import Path

from rich.syntax import Syntax
from rich.text import Text

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.color import Color
from textual.command import DiscoveryHit, Hit, Hits, Provider
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.validation import Number
from textual.widget import Widget
from textual.widgets import (
    Button, Collapsible, DataTable, Digits, DirectoryTree, Footer, Header,
    Input, Label, Markdown, Pretty, ProgressBar, RadioSet, RichLog, Select,
    Sparkline, Static, Switch,
)


def clamp(v: float, lo: float = 0, hi: float = 100) -> float:
    return max(lo, min(hi, v))


# ═════════════════════════════════════════════════════════════════════════════
# Reusable mini-widgets (steal these)
# ═════════════════════════════════════════════════════════════════════════════
class Gauge(Widget):
    """Single-line gauge. Pure render() -> Rich Text; reactive `value` repaints it."""

    DEFAULT_CSS = "Gauge { width: 1fr; height: 1; }"
    value = reactive(0.0)

    def __init__(self, label: str, **kw) -> None:
        super().__init__(**kw)
        self.label = label

    def render(self) -> Text:
        w = max(self.size.width - len(self.label) - 9, 1)
        filled = int(w * self.value / 100)
        color = "green" if self.value < 60 else "yellow" if self.value < 85 else "red"
        t = Text(f"{self.label} ", style="bold")
        t.append("█" * filled, style=color)
        t.append("░" * (w - filled), style="grey35")
        t.append(f" {self.value:5.1f}%")
        return t


class StatCard(Static):
    """Bordered number with a delta arrow. Assign `.value` and it updates itself."""

    DEFAULT_CSS = """
    StatCard { border: round $primary; height: 5; content-align: center middle;
               text-style: bold; background: $boost; }
    """
    value = reactive(0)

    def __init__(self, title: str, **kw) -> None:
        super().__init__(**kw)
        self.border_title = title

    def watch_value(self, old: int, new: int) -> None:
        arrow = "[green]▲[/]" if new > old else "[red]▼[/]" if new < old else "[dim]•[/]"
        self.update(f"{new:,} {arrow}")


class HBars(Widget):
    """Horizontal bar chart using unicode eighth-blocks for sub-cell precision."""

    DEFAULT_CSS = "HBars { width: 1fr; }"
    PARTIAL = " ▏▎▍▌▋▊▉"
    COLORS = ("cyan", "magenta", "yellow", "green", "red")
    values = reactive(list)

    def __init__(self, names: list[str], **kw) -> None:
        super().__init__(**kw)
        self.names = names
        self.styles.height = len(names)
        self.values = [random.random() for _ in names]

    def render(self) -> Text:
        w = max(self.size.width - 16, 1)
        t = Text(no_wrap=True)
        for i, (name, v) in enumerate(zip(self.names, self.values)):
            cells = v * w
            full = int(cells)
            bar = "█" * full + self.PARTIAL[int((cells - full) * 8)]
            t.append(f"{name:<9}", style="bold")
            t.append(bar, style=self.COLORS[i % len(self.COLORS)])
            t.append(f" {v:4.0%}")
            if i < len(self.names) - 1:
                t.append("\n")
        return t


class Heatmap(Widget):
    """Colored-background cells in a single Text object: hundreds of 'pixels', one widget."""

    DEFAULT_CSS = "Heatmap { width: 1fr; height: 6; }"
    ROWS, MAXCOLS = 6, 120

    def __init__(self, **kw) -> None:
        super().__init__(**kw)
        self.vals = [[random.random() for _ in range(self.MAXCOLS)] for _ in range(self.ROWS)]

    def step(self) -> None:
        for row in self.vals:
            for i, v in enumerate(row):
                row[i] = clamp(v + random.uniform(-0.15, 0.15), 0, 1)
        self.refresh()

    def render(self) -> Text:
        cols = min(self.size.width // 2, self.MAXCOLS)
        out = Text(no_wrap=True)
        for r, row in enumerate(self.vals):
            for v in row[:cols]:
                out.append("  ", style=f"on rgb({int(20 + v * 40)},{int(40 + v * 190)},{int(60 + v * 20)})")
            if r < self.ROWS - 1:
                out.append("\n")
        return out


class Stepper(Static, can_focus=True):
    """Focusable widget with its own BINDINGS and a custom Message."""

    BINDINGS = [("up,k", "step(1)", "+1"), ("down,j", "step(-1)", "-1")]
    DEFAULT_CSS = """
    Stepper { width: 22; height: 3; border: round $primary; content-align: center middle; }
    Stepper:focus { border: round $accent; background: $boost; }
    """
    value = reactive(1)

    class Changed(Message):
        def __init__(self, stepper: "Stepper", value: int) -> None:
            super().__init__()
            self.stepper, self.value = stepper, value

        @property
        def control(self) -> "Stepper":  # lets @on(Stepper.Changed, "#id") filter by selector
            return self.stepper

    def __init__(self, caption: str, **kw) -> None:
        super().__init__(**kw)
        self.caption = caption

    def watch_value(self, v: int) -> None:
        self.update(f"{self.caption}: ◂ {v} ▸")
        self.post_message(self.Changed(self, v))

    def action_step(self, delta: int) -> None:
        self.value = max(0, self.value + delta)

    def on_click(self) -> None:
        self.focus()
        self.value += 1


# ═════════════════════════════════════════════════════════════════════════════
# 1 · Dashboard
# ═════════════════════════════════════════════════════════════════════════════
SERVICES = ["api", "db", "cache", "queue", "auth", "web"]


class Dashboard(Grid):
    BINDINGS = [Binding("s", "sort", "Sort by CPU")]
    DEFAULT_CSS = """
    Dashboard { grid-size: 3 3; grid-rows: 5 1fr 1fr; grid-gutter: 1; }
    Dashboard > .box { border: round $accent; padding: 0 1; }
    Dashboard #spark-box { column-span: 2; }
    Dashboard #tbl { column-span: 2; border: round $accent; }
    Dashboard #log { border: round $accent; }
    Dashboard Sparkline { height: 1fr; margin-top: 1; }
    """

    def compose(self) -> ComposeResult:
        yield StatCard("Requests/s", id="c1")
        yield StatCard("Latency ms", id="c2")
        yield StatCard("Errors", id="c3")
        with Vertical(id="spark-box", classes="box") as v:
            v.border_title = "Throughput (last 60 ticks)"
            yield Sparkline([], id="spark")
        with Vertical(classes="box") as v:
            v.border_title = "Resources"
            yield Gauge("CPU ")
            yield Gauge("MEM ")
            yield Gauge("DISK")
            yield Gauge("NET ")
        yield DataTable(id="tbl")
        yield RichLog(id="log", markup=True, max_lines=200)

    def on_mount(self) -> None:
        self.series = deque((random.randint(40, 80) for _ in range(60)), maxlen=60)
        t = self.query_one(DataTable)
        t.border_title = "Services  (press s to sort)"
        t.cursor_type, t.zebra_stripes = "row", True
        for key, label in (("svc", "Service"), ("cpu", "CPU %"), ("mem", "Mem %"), ("st", "Status")):
            t.add_column(label, key=key)
        for s in SERVICES:
            t.add_row(s, Text("0.0"), Text("0.0"), Text("●"), key=s)
        self.query_one("#log", RichLog).border_title = "Events"
        self.set_interval(0.5, self.tick)

    def tick(self) -> None:
        if not self.app.live:
            return
        self.series.append(clamp(self.series[-1] + random.uniform(-12, 12), 5, 120))
        self.query_one(Sparkline).data = list(self.series)

        self.query_one("#c1", StatCard).value = int(self.series[-1] * 12.5)
        self.query_one("#c2", StatCard).value = random.randint(20, 90)
        c3 = self.query_one("#c3", StatCard)
        c3.value = max(0, c3.value + random.choice((-1, 0, 0, 1, 2)))

        for g in self.query(Gauge):
            g.value = clamp(g.value + random.uniform(-9, 9))

        t = self.query_one(DataTable)
        for s in SERVICES:  # update_cell by key: no rebuild, no flicker
            cpu, mem = random.uniform(0, 100), random.uniform(10, 95)
            color = "red" if cpu > 85 else "yellow" if cpu > 60 else "green"
            t.update_cell(s, "cpu", Text(f"{cpu:5.1f}", style=color))
            t.update_cell(s, "mem", Text(f"{mem:5.1f}"))
            t.update_cell(s, "st", Text("●", style=color))
            if cpu > 97:
                self.query_one("#log", RichLog).write(f"[red]ALERT[/] {s} CPU {cpu:.0f}% @ {time.strftime('%X')}")

    def action_sort(self) -> None:
        self.query_one(DataTable).sort("cpu", key=lambda c: float(c.plain), reverse=True)


# ═════════════════════════════════════════════════════════════════════════════
# 2 · Widget Kit
# ═════════════════════════════════════════════════════════════════════════════
class Kit(VerticalScroll):
    DEFAULT_CSS = """
    Kit .h { color: $text-muted; text-style: bold; margin-top: 1; }
    Kit .row { height: auto; }
    Kit .badge { padding: 0 1; margin-right: 1; text-style: bold; color: $text; }
    Kit .ok   { background: $success; }
    Kit .warn { background: $warning; }
    Kit .err  { background: $error; }
    Kit .info { background: $primary; }
    Kit Sparkline { height: 2; margin-bottom: 1; }
    Kit Sparkline.hot > .sparkline--max-color { color: $error; }
    Kit Sparkline.hot > .sparkline--min-color { color: $warning; }
    """

    def compose(self) -> ComposeResult:
        yield Label("Gauge · custom render() widget", classes="h")
        yield Gauge("CPU ")
        yield Gauge("MEM ")
        yield Label("Badges · pure CSS classes on Labels", classes="h")
        with Horizontal(classes="row"):
            yield Label("OK", classes="badge ok")
            yield Label("WARN", classes="badge warn")
            yield Label("FAIL", classes="badge err")
            yield Label("v2.4.1", classes="badge info")
        yield Label("HBars · eighth-block bars", classes="h")
        yield HBars(["python", "rust", "go", "zig"])
        yield Label("Heatmap · 1 widget, hundreds of colored cells", classes="h")
        yield Heatmap()
        yield Label("Sparklines · summary_function=max / min / mean", classes="h")
        data = [random.random() * 10 for _ in range(100)]
        yield Sparkline(data, summary_function=max, classes="hot")
        yield Sparkline(data, summary_function=min)

    def on_mount(self) -> None:
        self.set_interval(0.4, self.tick)

    def tick(self) -> None:
        if not self.app.live:
            return
        for g in self.query(Gauge):
            g.value = clamp(g.value + random.uniform(-10, 10))
        bars = self.query_one(HBars)
        bars.values = [clamp(v + random.uniform(-0.1, 0.1), 0, 1) for v in bars.values]
        self.query_one(Heatmap).step()


# ═════════════════════════════════════════════════════════════════════════════
# 3 · Forms
# ═════════════════════════════════════════════════════════════════════════════
class Forms(VerticalScroll):
    DEFAULT_CSS = """
    Forms > * { margin-bottom: 1; }
    Forms Input, Forms Select { width: 40; }
    Forms .row { height: auto; }
    Forms .row Label { margin-left: 2; padding-top: 1; }
    Forms #num-msg { color: $text-muted; }
    """

    def compose(self) -> ComposeResult:
        yield Label("Number 0-100 (validated live):")
        yield Input(placeholder="42", validators=[Number(minimum=0, maximum=100)], id="num")
        yield Static("", id="num-msg")
        with Horizontal(classes="row"):
            yield Switch(value=True, id="live")
            yield Label("Live updates (shared App reactive: pauses ALL timers)")
        yield Label("Theme:")
        yield Select(((t, t) for t in sorted(self.app.available_themes)),
                     value=self.app.theme, allow_blank=False, id="theme")
        yield Label("Density:")
        yield RadioSet("Cozy", "Compact", id="density")
        btn = Button("Hover me", variant="primary")
        btn.tooltip = "Tooltips are one attribute: widget.tooltip = '...'"
        yield btn
        with Collapsible(title="Markdown inside a Collapsible", collapsed=True):
            yield Markdown("### Hello\n- **bold**, `code`, [links](https://textual.textualize.io)\n"
                           "- renders full Markdown, scrolls, supports tables")

    @on(Input.Changed, "#num")
    def validate(self, e: Input.Changed) -> None:
        msg = self.query_one("#num-msg", Static)
        if not e.value:
            msg.update("")
        elif e.validation_result and e.validation_result.is_valid:
            msg.update("[green]✔ valid[/]")
        else:
            reasons = e.validation_result.failure_descriptions if e.validation_result else []
            msg.update(f"[red]✘ {'; '.join(reasons)}[/]")

    @on(Switch.Changed, "#live")
    def toggle_live(self, e: Switch.Changed) -> None:
        self.app.live = e.value
        self.app.notify("Live updates " + ("ON" if e.value else "paused"))

    @on(Select.Changed, "#theme")
    def pick_theme(self, e: Select.Changed) -> None:
        if isinstance(e.value, str):
            self.app.theme = e.value

    @on(RadioSet.Changed, "#density")
    def density(self, e: RadioSet.Changed) -> None:
        self.screen.set_class(e.index == 1, "compact")  # CSS in App reacts to Screen.compact


# ═════════════════════════════════════════════════════════════════════════════
# 4 · Messages / reactive / compute
# ═════════════════════════════════════════════════════════════════════════════
class Calc(Vertical):
    DEFAULT_CSS = """
    Calc Horizontal { height: auto; }
    Calc #out { margin-top: 1; text-style: bold; color: $accent; }
    Calc Label { margin-bottom: 1; }
    """
    a = reactive(1)
    b = reactive(1)
    total = reactive(1)

    def compose(self) -> ComposeResult:
        yield Label("Focus a stepper → ↑/↓ (or j/k), or click it.\n"
                    "Stepper posts Changed; Calc listens with @on(Stepper.Changed, '#a').\n"
                    "`total` is a compute_ reactive: it recalculates when a or b change.")
        with Horizontal():
            yield Stepper("A", id="a")
            yield Stepper("B", id="b")
        yield Static("A × B = 1", id="out")

    @on(Stepper.Changed, "#a")
    def _a(self, e: Stepper.Changed) -> None:
        self.a = e.value

    @on(Stepper.Changed, "#b")
    def _b(self, e: Stepper.Changed) -> None:
        self.b = e.value

    def compute_total(self) -> int:
        return self.a * self.b

    def watch_total(self, v: int) -> None:
        for out in self.query("#out"):  # query() is safe before children are mounted
            out.update(f"{self.a} × {self.b} = {v}")


# ═════════════════════════════════════════════════════════════════════════════
# 5 · Workers
# ═════════════════════════════════════════════════════════════════════════════
class WorkerDemo(Vertical):
    DEFAULT_CSS = """
    WorkerDemo > * { margin-bottom: 1; }
    WorkerDemo Horizontal { height: auto; }
    WorkerDemo Button { margin-right: 1; }
    WorkerDemo #panel { height: 5; border: round $accent; content-align: center middle; }
    WorkerDemo #wlog { border: round $primary; height: 1fr; }
    """

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Button("Run background job", id="go", variant="primary")
            yield Button("Toggle loading overlay", id="load")
        yield ProgressBar(total=100, id="bar")
        yield Static("Any widget has a `.loading` flag → instant spinner overlay", id="panel")
        yield RichLog(id="wlog", markup=True)

    @on(Button.Pressed, "#go")
    def start(self) -> None:
        self.job()

    @work(exclusive=True)  # async worker: UI stays responsive; exclusive cancels a previous run
    async def job(self) -> None:
        go, bar, log = self.query_one("#go", Button), self.query_one(ProgressBar), self.query_one(RichLog)
        go.disabled = True
        bar.update(total=100, progress=0)
        try:
            for i in range(1, 101):
                await asyncio.sleep(0.03)
                bar.advance(1)
                if i % 25 == 0:
                    log.write(f"[green]✔[/] checkpoint {i}%")
            self.app.notify("Job finished", title="Worker")
        finally:
            go.disabled = False

    @on(Button.Pressed, "#load")
    def load(self) -> None:
        panel = self.query_one("#panel")
        panel.loading = True
        self.set_timer(1.5, lambda: setattr(panel, "loading", False))


# ═════════════════════════════════════════════════════════════════════════════
# 6 · Explorer
# ═════════════════════════════════════════════════════════════════════════════
class Explorer(Horizontal):
    DEFAULT_CSS = """
    Explorer #dt { width: 35%; }
    Explorer #preview { border-left: solid $primary; padding-left: 1; }
    """

    def compose(self) -> ComposeResult:
        yield DirectoryTree(Path.cwd(), id="dt")
        with VerticalScroll(id="preview"):
            yield Static("← pick a file", id="code")

    @on(DirectoryTree.FileSelected)
    def show(self, e: DirectoryTree.FileSelected) -> None:
        code = self.query_one("#code", Static)
        try:
            if e.path.stat().st_size > 200_000:
                raise ValueError("file too large to preview")
            code.update(Syntax.from_path(str(e.path), line_numbers=True, theme="monokai"))
        except Exception as exc:  # binary files, permissions, etc.
            code.update(f"[red]Can't preview:[/] {exc}")


# ═════════════════════════════════════════════════════════════════════════════
# 7 · Effects
# ═════════════════════════════════════════════════════════════════════════════
class Effects(Vertical):
    DEFAULT_CSS = """
    Effects #clock { text-align: center; color: $accent; }
    Effects #btns { height: auto; margin: 1 0; }
    Effects #btns Button { margin-right: 1; }
    Effects #box { width: 20; height: 3; background: $primary; content-align: center middle; }
    Effects Pretty { margin-top: 1; border: round $primary; padding: 0 1; }
    """

    def compose(self) -> ComposeResult:
        yield Digits("00:00:00", id="clock")
        with Horizontal(id="btns"):
            yield Button("Fade", id="fade")
            yield Button("Grow (bounce)", id="grow")
            yield Button("Recolor", id="color")
        yield Static("✨ animate me", id="box")
        yield Pretty({}, id="pretty")

    def on_mount(self) -> None:
        self.t0 = time.time()
        self.set_interval(1, self.tick)
        self.tick()

    def tick(self) -> None:
        self.query_one(Digits).update(time.strftime("%H:%M:%S"))
        self.query_one(Pretty).update({
            "uptime_s": int(time.time() - self.t0),
            "theme": self.app.theme,
            "live": self.app.live,
            "rand": round(random.random(), 3),
        })

    @on(Button.Pressed, "#fade")
    def fade(self) -> None:
        box = self.query_one("#box")
        box.styles.animate("opacity", 0.2 if box.styles.opacity == 1 else 1.0, duration=0.6)

    @on(Button.Pressed, "#grow")
    def grow(self) -> None:
        box = self.query_one("#box")
        box.styles.animate("width", 60 if box.size.width < 40 else 20, duration=0.9, easing="out_bounce")

    @on(Button.Pressed, "#color")
    def recolor(self) -> None:
        color = Color(random.randint(30, 255), random.randint(30, 255), random.randint(30, 255))
        self.query_one("#box").styles.animate("background", color, duration=0.8)


# ═════════════════════════════════════════════════════════════════════════════
# 8 · Modals, toasts, command palette
# ═════════════════════════════════════════════════════════════════════════════
class Confirm(ModalScreen[bool]):
    """Typed modal: dismiss(True/False) delivers the result to the push_screen callback."""

    BINDINGS = [("escape", "dismiss(False)", "Cancel")]
    DEFAULT_CSS = """
    Confirm { align: center middle; }
    Confirm > Vertical { width: 44; height: auto; border: thick $primary;
                         background: $surface; padding: 1 2; }
    Confirm Horizontal { height: auto; align-horizontal: right; margin-top: 1; }
    Confirm Button { margin-left: 1; }
    """

    def __init__(self, question: str) -> None:
        super().__init__()
        self.question = question

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(self.question)
            with Horizontal():
                yield Button("No", id="no")
                yield Button("Yes", id="yes", variant="error")

    def on_button_pressed(self, e: Button.Pressed) -> None:
        self.dismiss(e.button.id == "yes")


class ModalDemo(Vertical):
    DEFAULT_CSS = "ModalDemo Button { margin: 0 1 1 0; }"

    def compose(self) -> ComposeResult:
        yield Label("Modals, toasts and the command palette (ctrl+p)\n")
        with Horizontal(classes="row"):
            yield Button("Confirm dialog", id="ask", variant="primary")
            yield Button("Info toast", id="info")
            yield Button("Warning toast", id="warn", variant="warning")
            yield Button("Error toast", id="err", variant="error")
        yield Button("Open command palette", id="palette")

    @on(Button.Pressed, "#ask")
    def ask(self) -> None:
        self.app.push_screen(Confirm("Delete all the things?"), self.answered)

    def answered(self, ok: bool | None) -> None:
        self.app.notify("Deleted!" if ok else "Cancelled", severity="error" if ok else "information")

    @on(Button.Pressed, "#info")
    def info(self) -> None:
        self.app.notify("Everything is fine", title="Info")

    @on(Button.Pressed, "#warn")
    def warn(self) -> None:
        self.app.notify("Disk at 91%", title="Warning", severity="warning", timeout=6)

    @on(Button.Pressed, "#err")
    def err(self) -> None:
        self.app.notify("Connection lost", title="Error", severity="error", timeout=8)

    @on(Button.Pressed, "#palette")
    def palette(self) -> None:
        self.app.action_command_palette()


TABS = [  # (id, label, widget class) - add your own widgets here!
    ("dash", "Dashboard", Dashboard),
    ("kit", "Widget Kit", Kit),
    ("forms", "Forms", Forms),
    ("msgs", "Messages", Calc),
    ("work", "Workers", WorkerDemo),
    ("files", "Explorer", Explorer),
    ("fx", "Effects", Effects),
    ("modal", "Modals", ModalDemo),
]


class AppCommands(Provider):
    """Custom command-palette entries: discover() lists them, search() fuzzy-matches."""

    def _cmds(self):
        app: Showcase = self.app  # type: ignore[assignment]
        for tid, label, _ in TABS:
            yield f"Go to: {label}", partial(app.action_tab, tid), f"Switch to the {label} tab"
        yield "Cycle theme", app.action_cycle_theme, "Next colour theme"
        yield "Toast: hello", partial(app.notify, "Hello from the palette!"), "Show a toast"

    async def discover(self) -> Hits:
        for name, cb, hint in self._cmds():
            yield DiscoveryHit(name, cb, help=hint)

    async def search(self, query: str) -> Hits:
        matcher = self.matcher(query)
        for name, cb, hint in self._cmds():
            score = matcher.match(name)
            if score > 0:
                yield Hit(score, matcher.highlight(name), cb, help=hint)


# ═════════════════════════════════════════════════════════════════════════════
# App
# ═════════════════════════════════════════════════════════════════════════════
class Showcase(App):
    TITLE = "Textual Mini-Showcase"
    SUB_TITLE = "1-8 tabs · t theme · ctrl+p palette"
    COMMANDS = App.COMMANDS | {AppCommands}
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("t", "cycle_theme", "Theme"),
        *[Binding(str(i + 1), f"tab('{tid}')", label, show=False) for i, (tid, label, _) in enumerate(TABS)],
    ]
    CSS = """
    TabbedContent { height: 1fr; }
    TabbedContent > ContentSwitcher { height: 1fr; }
    TabPane { height: 1fr; padding: 1 1 0 1; }
    Screen.compact TabPane { padding: 0; }
    Screen.compact Dashboard { grid-gutter: 0; }
    """

    live = reactive(True)  # shared state: every widget timer checks self.app.live

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with TabbedContent(initial="dash"):
            for tid, label, cls in TABS:
                with TabPane(f"{label}", id=tid):
                    yield cls()
        yield Footer()

    def action_tab(self, tab_id: str) -> None:
        self.query_one(TabbedContent).active = tab_id

    def action_cycle_theme(self) -> None:
        names = sorted(self.available_themes)
        self.theme = names[(names.index(self.theme) + 1) % len(names)]
        self.notify(f"Theme: {self.theme}", timeout=1.5)


if __name__ == "__main__":
    Showcase().run()
