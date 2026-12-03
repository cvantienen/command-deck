"""Bounded local GIF/APNG playback rendered as colored terminal half-blocks."""

from collections import OrderedDict
from dataclasses import dataclass
import colorsys
from pathlib import Path
from random import shuffle

from PIL import Image
from rich.style import Style
from rich.text import Text
from textual import work
from textual.widgets import Static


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
            raise ValueError(f"Animation exceeds the {MAX_PIXELS:,}-pixel per-frame limit")
        frame_count = getattr(source, "n_frames", 1)
        if frame_count > MAX_FRAMES:
            raise ValueError(f"Animation exceeds the {MAX_FRAMES}-frame limit")
        frame_bytes = source.width * source.height * 4
        if frame_bytes * frame_count >= MAX_DECODED_BYTES:
            raise ValueError(
                f"Animation exceeds the {MAX_DECODED_BYTES / (1024 * 1024):g} MiB decoded-frame memory budget"
            )
        # Pillow composites GIF disposal and APNG blend/dispose operations while seeking.
        for index in range(frame_count):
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


def fallback_animation() -> tuple[AnimationFrame, ...]:
    frames = []
    for phase in range(24):
        image = Image.new("RGBA", (80, 8))
        pixels = image.load()
        for y in range(8):
            for x in range(80):
                hue = (x / 80 + phase / 24 + y / 16) % 1
                rgb = colorsys.hsv_to_rgb(hue, 0.75, 0.6 + 0.4 * ((x + y + phase) % 8) / 7)
                pixels[x, y] = tuple(round(channel * 255) for channel in rgb) + (255,)
        frames.append(AnimationFrame(image, 0.1))
    return tuple(frames)


def render_frame(image: Image.Image, width: int, height: int) -> Text:
    text = Text(no_wrap=True, overflow="crop")
    if width <= 0 or height <= 0:
        return text
    target = (width, height * 2)
    scale = min(target[0] / image.width, target[1] / image.height, 1)
    size = (
        max(1, round(image.width * scale)),
        max(1, round(image.height * scale)),
    )
    scaled = image.resize(size, Image.Resampling.LANCZOS)
    left = (target[0] - scaled.width) // 2
    top = (target[1] - scaled.height) // 2
    pixels = Image.new("RGBA", target)
    pixels.paste(scaled, (left, top))
    scaled.close()
    for row in range(height):
        if row:
            text.append("\n")
        for column in range(width):
            top = pixels.getpixel((column, row * 2))
            bottom = pixels.getpixel((column, row * 2 + 1))
            foreground = "#%02x%02x%02x" % top[:3] if top[3] >= 128 else None
            background = "#%02x%02x%02x" % bottom[:3] if bottom[3] >= 128 else None
            if foreground and background:
                text.append("▀", Style(color=foreground, bgcolor=background, meta={"animation_pixel": True}))
            elif foreground:
                text.append("▀", Style(color=foreground))
            elif background:
                text.append("▄", Style(color=background))
            else:
                text.append(" ")
    return text


class TerminalAnimation(Static):
    def __init__(self, directory: Path = ANIMATION_DIRECTORY, **kwargs):
        super().__init__(**kwargs)
        self.directory = directory
        self.frames = fallback_animation()
        self.frame_index = 0
        self.animation_name = "Original color wave"
        self._timer = None
        self._rendered_frames = OrderedDict()

    def on_mount(self):
        self._show_frame()
        self.load_library()

    @work(thread=True, exit_on_error=False)
    def load_library(self):
        try:
            paths = [path for path in self.directory.iterdir() if path.suffix.lower() in (".gif", ".png", ".apng") and path.is_file()]
        except OSError:
            return
        shuffle(paths)
        for path in paths:
            try:
                frames = load_animation(path)
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
            self.app.call_from_thread(self._use_animation, frames, path.name)
            return

    def _use_animation(self, frames, name):
        self.frames = frames
        self.frame_index = 0
        self.animation_name = name
        self._rendered_frames.clear()
        self._show_frame()

    def on_resize(self):
        self._rendered_frames.clear()
        self._show_frame()

    def _show_frame(self):
        if not self.is_mounted:
            return
        if self._timer is not None:
            self._timer.stop()
        frame = self.frames[self.frame_index]
        if self.frame_index not in self._rendered_frames:
            self._rendered_frames[self.frame_index] = render_frame(
                frame.image, self.content_size.width, self.content_size.height
            )
        self._rendered_frames.move_to_end(self.frame_index)
        while len(self._rendered_frames) > 4:
            self._rendered_frames.popitem(last=False)
        self.update(self._rendered_frames[self.frame_index])
        self._timer = self.set_timer(frame.duration, self._advance)

    def _advance(self):
        self.frame_index = (self.frame_index + 1) % len(self.frames)
        self._show_frame()

    def on_unmount(self):
        if self._timer is not None:
            self._timer.stop()
        self._rendered_frames.clear()
