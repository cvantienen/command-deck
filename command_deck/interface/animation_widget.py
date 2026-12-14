"""Bounded local GIF/APNG playback using colored Unicode half-blocks."""

from collections import OrderedDict
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from random import shuffle
from time import perf_counter

from PIL import Image
from rich.style import Style
from rich.text import Text
from textual import on, work
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class AnimationViewer(ModalScreen):
    """Full-deck animation overlay, with playback scoped to its lifetime."""

    BINDINGS = [Binding("escape", "close", "Close", priority=True)]
    DEFAULT_CSS = """
    AnimationViewer { background: $background; align: center middle; }
    AnimationViewer #animation-dialog { width: 100%; height: 100%; background: $background; }
    AnimationViewer TerminalAnimation { width: 100%; height: 1fr; }
    AnimationViewer #animation-close { width: 100%; height: 1; margin: 0; }
    """

    def __init__(self, rotation_interval=60):
        super().__init__()
        self.rotation_interval = rotation_interval

    def compose(self):
        with Vertical(id="animation-dialog"):
            yield TerminalAnimation(
                id="animation-image",
                square=False,
                fixed_width=160,
                rotation_interval=self.rotation_interval,
            )
            yield Button("Close · Escape", id="animation-close", compact=True)

    @on(Button.Pressed, "#animation-close")
    def close_pressed(self, event):
        event.stop()
        self.action_close()

    def action_close(self):
        self.dismiss()


ANIMATION_DIRECTORY = Path(__file__).resolve().parents[2] / "assets" / "animations"
MAX_FRAMES = 240
MAX_PIXELS = 24_000_000
MAX_DECODED_BYTES = 192 * 1024 * 1024


@dataclass(frozen=True)
class AnimationFrame:
    image: Image.Image
    duration: float


def load_animation(path: Path) -> tuple[AnimationFrame, ...]:
    frames = []
    decoded_bytes = 0
    with Image.open(path) as source:
        if source.format not in ("GIF", "PNG"):
            raise ValueError("Only GIF and APNG/PNG animations are supported")
        if source.width * source.height > MAX_PIXELS:
            raise ValueError(
                f"Animation exceeds the {MAX_PIXELS:,}-pixel per-frame limit"
            )
        first_frame = 1 if source.info.get("default_image", False) else 0
        frame_count = getattr(source, "n_frames", 1) - first_frame
        if frame_count > MAX_FRAMES:
            raise ValueError(f"Animation exceeds the {MAX_FRAMES}-frame limit")
        frame_bytes = source.width * source.height * 4
        if frame_bytes * frame_count >= MAX_DECODED_BYTES:
            raise ValueError(
                f"Animation exceeds the {MAX_DECODED_BYTES / (1024 * 1024):g} MiB decoded-frame memory budget"
            )
        # Pillow composites GIF disposal and APNG blend/dispose operations while seeking.
        # An APNG default image is a still preview, not part of the animation.
        for index in range(first_frame, first_frame + frame_count):
            source.seek(index)
            image = source.convert("RGBA")
            decoded_bytes += image.width * image.height * 4
            if decoded_bytes > MAX_DECODED_BYTES:
                image.close()
                for frame in frames:
                    frame.image.close()
                raise ValueError("Animation exceeds the decoded-frame memory budget")
            duration = max(0.05, min(10.0, source.info.get("duration", 100) / 1000))
            frames.append(AnimationFrame(image, duration))
    return tuple(frames)


def render_frame(
    image: Image.Image,
    width: int,
    height: int,
    *,
    square=True,
    source_pixels=False,
    fixed_width: int | None = None,
) -> Text:
    """Render fitted artwork or centered source pixels clipped to the viewport."""
    text = Text(no_wrap=True, overflow="crop")
    if width <= 0 or height <= 0:
        return text
    if fixed_width is not None:
        target_width = max(1, min(fixed_width, image.width))
        target_height = max(1, round(image.height * target_width / image.width))
        with image.resize(
            (target_width, target_height), resample=Image.Resampling.LANCZOS
        ) as fitted:
            return render_frame(fitted, width, height, source_pixels=True)
    side = min(width, height * 2)
    canvas_width, canvas_height = (
        (side, side) if square and not source_pixels else (width, height * 2)
    )
    styles = {}
    scale = min(canvas_width / image.width, canvas_height / image.height)
    fitted_size = (
        max(1, min(canvas_width, round(image.width * scale))),
        max(1, min(canvas_height, round(image.height * scale))),
    )
    with ExitStack() as stack:
        original = stack.enter_context(image.convert("RGBA"))
        pixels = stack.enter_context(
            Image.new("RGBA", (canvas_width, canvas_height + canvas_height % 2))
        )
        if source_pixels:
            visible_width = min(canvas_width, original.width)
            visible_height = min(canvas_height, original.height)
            left = (original.width - visible_width) // 2
            top = (original.height - visible_height) // 2
            fitted = stack.enter_context(
                original.crop((left, top, left + visible_width, top + visible_height))
            )
            position = (
                (canvas_width - visible_width) // 2,
                (canvas_height - visible_height) // 2,
            )
        else:
            fitted = stack.enter_context(
                original.resize(fitted_size, resample=Image.Resampling.LANCZOS)
            )
            position = (
                (canvas_width - fitted.width) // 2,
                (canvas_height - fitted.height) // 2,
            )
        pixels.paste(fitted, position)
        data = pixels.load()
        for row in range((canvas_height + 1) // 2):
            if row:
                text.append("\n")
            run_character = None
            run_style = None
            run_length = 0
            for column in range(canvas_width):
                top = data[column, row * 2]
                bottom = data[column, row * 2 + 1]
                foreground = top[:3] if top[3] >= 128 else None
                background = bottom[:3] if bottom[3] >= 128 else None
                key = (foreground, background)
                if key not in styles:
                    color = "#%02x%02x%02x" % foreground if foreground else None
                    bgcolor = "#%02x%02x%02x" % background if background else None
                    styles[key] = Style(
                        color=color if foreground else bgcolor,
                        bgcolor=bgcolor if foreground else None,
                        meta=(
                            {"animation_pixel": True}
                            if foreground and background
                            else None
                        ),
                    )
                style = styles[key]
                character = "▀" if foreground else "▄" if background else " "
                if character == run_character and style == run_style:
                    run_length += 1
                else:
                    if run_length:
                        text.append(run_character * run_length, run_style)
                    run_character, run_style, run_length = character, style, 1
            if run_length:
                text.append(run_character * run_length, run_style)
    return text


class TerminalAnimation(Static):
    """Unicode animation playback with a rotation interval measured in seconds."""

    def __init__(
        self,
        directory: Path = ANIMATION_DIRECTORY,
        rotation_interval: float = 60,
        square: bool = True,
        source_pixels: bool = False,
        fixed_width: int | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.directory = directory
        self.rotation_interval = rotation_interval
        self.square = square
        self.source_pixels = source_pixels
        self.fixed_width = fixed_width
        self.frames: tuple[AnimationFrame, ...] = ()
        self.frame_index = 0
        self.animation_name = ""
        self._timer = None
        self._rotation_timer = None
        self._displayed_key = None
        self._rendered_frames = OrderedDict()
        self._prepared_frames = OrderedDict()
        self.animation_paths = []
        self.animation_path_index = -1
        self._loading_animation = False
        self._render_duration = 0.0
        self._closed = False

    def on_mount(self):
        self._show_frame()
        self._loading_animation = True
        self.load_library()

    @work(thread=True, exit_on_error=False)
    def load_library(self):
        try:
            paths = [
                path
                for path in self.directory.iterdir()
                if path.suffix.lower() in (".gif", ".png", ".apng") and path.is_file()
            ]
        except OSError:
            self.app.call_from_thread(self._finish_loading)
            return
        shuffle(paths)
        self.animation_paths = paths
        if not self._load_from_index(0):
            self.app.call_from_thread(self._finish_loading)

    @work(thread=True, exit_on_error=False)
    def load_next_animation(self, start_index):
        if not self._load_from_index(start_index):
            self.app.call_from_thread(self._finish_loading)

    def _load_from_index(self, start_index):
        if not self.animation_paths:
            return False
        count = len(self.animation_paths)
        for offset in range(count):
            index = (start_index + offset) % count
            path = self.animation_paths[index]
            try:
                frames = load_animation(path)
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
            self.app.call_from_thread(self._use_animation, frames, path.name, index)
            return True
        return False

    def _finish_loading(self):
        self._loading_animation = False

    def _rotate_animation(self):
        if self._loading_animation or not self.animation_paths:
            return
        self._loading_animation = True
        next_index = (self.animation_path_index + 1) % len(self.animation_paths)
        self.load_next_animation(next_index)

    def _clear_prepared_frames(self):
        for image in self._prepared_frames.values():
            image.close()
        self._prepared_frames.clear()

    def _use_animation(self, frames, name, path_index):
        if self._closed:
            for frame in frames:
                frame.image.close()
            return
        self._clear_prepared_frames()
        for frame in self.frames:
            frame.image.close()
        self.frames = frames
        self.frame_index = 0
        self.animation_name = name
        self.animation_path_index = path_index
        self._loading_animation = False
        self._displayed_key = None
        self._rendered_frames.clear()
        self._show_frame()
        if self._rotation_timer is not None:
            self._rotation_timer.stop()
        self._rotation_timer = self.set_timer(
            self.rotation_interval, self._rotate_animation
        )

    def on_resize(self):
        self._displayed_key = None
        self._rendered_frames.clear()
        self._render_current_frame()

    def _show_frame(self):
        if not self.is_mounted:
            return
        if self._timer is not None:
            self._timer.stop()
        if not self.frames:
            self.update(Text())
            return
        self._render_current_frame()
        self._timer = self.set_timer(
            max(self.frames[self.frame_index].duration, self._render_duration * 2),
            self._advance,
        )

    def _render_current_frame(self):
        if not self.is_mounted or not self.frames:
            return
        width, height = self.content_size
        key = (self.frame_index, width, height)
        if key == self._displayed_key:
            return
        if key not in self._rendered_frames:
            started = perf_counter()
            image = self.frames[self.frame_index].image
            if self.fixed_width is not None:
                prepared_key = (self.frame_index, self.fixed_width)
                if prepared_key not in self._prepared_frames:
                    target_width = max(1, min(self.fixed_width, image.width))
                    target_height = max(
                        1, round(image.height * target_width / image.width)
                    )
                    self._prepared_frames[prepared_key] = image.resize(
                        (target_width, target_height), resample=Image.Resampling.LANCZOS
                    )
                self._prepared_frames.move_to_end(prepared_key)
                while len(self._prepared_frames) > 4:
                    _, oldest = self._prepared_frames.popitem(last=False)
                    oldest.close()
                image = self._prepared_frames[prepared_key]
            self._rendered_frames[key] = render_frame(
                image,
                width,
                height,
                square=self.square,
                source_pixels=self.source_pixels or self.fixed_width is not None,
            )
            self._render_duration = perf_counter() - started
        self._rendered_frames.move_to_end(key)
        while len(self._rendered_frames) > 4:
            self._rendered_frames.popitem(last=False)
        self.update(self._rendered_frames[key])
        self._displayed_key = key

    def _advance(self):
        if not self.frames:
            return
        self.frame_index = (self.frame_index + 1) % len(self.frames)
        self._show_frame()

    def on_unmount(self):
        self._closed = True
        if self._timer is not None:
            self._timer.stop()
        if self._rotation_timer is not None:
            self._rotation_timer.stop()
        self._rendered_frames.clear()
        self._clear_prepared_frames()
        for frame in self.frames:
            frame.image.close()
