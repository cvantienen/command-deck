import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from textual.app import App

from command_deck.interface.animation_widget import (
    MAX_DECODED_BYTES,
    MAX_FRAMES,
    TerminalAnimation,
    load_animation,
    render_frame,
)


class AnimationTests(unittest.IsolatedAsyncioTestCase):
    def test_gif_frames_durations_and_transparency(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "original.gif"
            first = Image.new("RGB", (8, 8), "red")
            second = Image.new("RGB", (8, 8), "blue")
            first.save(path, save_all=True, append_images=[second], duration=[80, 160], loop=0)
            frames = load_animation(path)
            self.assertEqual([frame.duration for frame in frames], [0.08, 0.16])
            self.assertEqual(frames[0].image.getpixel((0, 0)), (255, 0, 0, 255))
            self.assertEqual(frames[1].image.getpixel((0, 0)), (0, 0, 255, 255))
            with patch("command_deck.interface.animation_widget.MAX_FRAMES", 1):
                with self.assertRaises(ValueError):
                    load_animation(path)
        transparent = Image.new("RGBA", (1, 2))
        transparent.putpixel((0, 1), (0, 0, 255, 255))
        rendered = render_frame(transparent, 1, 1)
        self.assertEqual(rendered.plain, "▄")
        self.assertEqual(render_frame(transparent, 0, 1).plain, "")

    def test_high_resolution_apng_is_preserved_until_terminal_render(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "high-quality.apng"
            first = Image.new("RGBA", (960, 480), (255, 0, 0, 255))
            second = Image.new("RGBA", (960, 480), (0, 0, 255, 255))
            first.save(
                path,
                format="PNG",
                save_all=True,
                append_images=[second],
                duration=[80, 120],
                loop=0,
            )
            frames = load_animation(path)
        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[0].image.size, (960, 480))
        self.assertEqual(frames[1].image.getpixel((959, 479)), (0, 0, 255, 255))
        self.assertEqual([frame.duration for frame in frames], [0.08, 0.12])
        rendered = render_frame(frames[0].image, 20, 8)
        self.assertEqual(len(rendered.plain.splitlines()), 8)
        self.assertEqual(set(rendered.plain.replace("\n", "")), {" ", "▀", "▄"})

    def test_render_frame_preserves_aspect_ratio_without_upscaling_or_cropping(self):
        image = Image.new("RGBA", (4, 2), (255, 0, 0, 255))
        image.putpixel((0, 0), (0, 0, 255, 255))

        rendered = render_frame(image, 8, 4)

        self.assertEqual(rendered.plain.splitlines(), ["        ", "  ▄▄▄▄  ", "  ▀▀▀▀  ", "        "])
        color = rendered.spans[0].style.color.triplet
        self.assertEqual((color.red, color.green, color.blue), (0, 0, 255))
        self.assertEqual(image.size, (4, 2))

    def test_animation_memory_limit_is_checked_before_frame_decoding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.apng"
            frame = Image.new("RGBA", (128, 128), (1, 2, 3, 255))
            later_frames = [
                Image.new("RGBA", (128, 128), (0, 0, 255, 255)),
                Image.new("RGBA", (128, 128), (0, 255, 0, 255)),
                Image.new("RGBA", (128, 128), (255, 255, 0, 255)),
            ]
            frame.save(
                path,
                format="PNG",
                save_all=True,
                append_images=later_frames,
                duration=80,
                loop=0,
            )
            with patch(
                "command_deck.interface.animation_widget.MAX_DECODED_BYTES",
                128 * 128 * 4 * 4 - 1,
            ):
                with self.assertRaisesRegex(ValueError, "memory budget"):
                    load_animation(path)
        self.assertEqual(MAX_DECODED_BYTES, 192 * 1024 * 1024)
        self.assertEqual(MAX_FRAMES, 240)

    async def test_local_library_loads_and_invalid_asset_falls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "broken.gif").write_bytes(b"invalid")
            path = folder / "original.gif"
            first = Image.new("RGB", (8, 8), "red")
            first.save(path, save_all=True, append_images=[Image.new("RGB", (8, 8), "blue")], duration=80, loop=0)
            widget = TerminalAnimation(directory=folder)
            app = App()
            async with app.run_test() as pilot:
                await app.mount(widget)
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertEqual(widget.animation_name, "original.gif")
                self.assertEqual(len(widget.frames), 2)
                frame_index = widget.frame_index
                await widget.remove()
                await pilot.pause(0.2)
                self.assertEqual(widget.frame_index, frame_index)
                self.assertFalse(widget._rendered_frames)
            path.unlink()
            fallback = TerminalAnimation(directory=folder)
            app = App()
            async with app.run_test() as pilot:
                await app.mount(fallback)
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertEqual(fallback.animation_name, "Original color wave")
                self.assertGreater(len(fallback.frames), 1)
