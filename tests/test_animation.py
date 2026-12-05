import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from textual.app import App

from command_deck.interface.animation_widget import (
    MAX_DECODED_BYTES,
    MAX_FRAMES,
    AnimationFrame,
    TerminalAnimation,
    load_animation,
    render_frame,
)


class AnimationTests(unittest.IsolatedAsyncioTestCase):
    def test_loader_preserves_frames_and_timing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "original.apng"
            with Image.new("RGBA", (80, 40), "red") as first, Image.new(
                "RGBA", (80, 40), "blue"
            ) as second:
                first.save(
                    path,
                    format="PNG",
                    save_all=True,
                    append_images=[second],
                    duration=[80, 160],
                    loop=0,
                )
            frames = load_animation(path)
            self.assertEqual([frame.duration for frame in frames], [0.08, 0.16])
            self.assertEqual(
                [frame.image.size for frame in frames], [(80, 40), (80, 40)]
            )
            self.assertEqual(frames[1].image.getpixel((79, 39)), (0, 0, 255, 255))
            for frame in frames:
                frame.image.close()

    def test_render_covers_banner_for_wide_and_tall_images(self):
        for size, viewport, expected in (
            ((8, 4), (8, 4), ["▀" * 8] * 4),
            ((4, 8), (8, 4), ["▀" * 8] * 4),
        ):
            with self.subTest(size=size), Image.new("RGBA", size, "red") as image:
                original = image.tobytes()
                self.assertEqual(
                    render_frame(image, *viewport).plain.splitlines(), expected
                )
                self.assertEqual(image.tobytes(), original)
        for size, visible in (((12, 4), (4, 0, 8, 4)), ((4, 12), (0, 8, 4, 12))):
            with self.subTest(size=size), Image.new("RGBA", size, "red") as image:
                image.paste("blue", visible)
                colors = {
                    span.style.color.triplet.hex
                    for span in render_frame(image, 4, 2).spans
                }
                self.assertEqual(colors, {"#0000ff"})

    def test_render_transparency_black_and_empty_viewport(self):
        with Image.new("RGBA", (1, 2)) as image:
            image.putpixel((0, 1), (0, 0, 255, 255))
            self.assertEqual(render_frame(image, 1, 1).plain, "▄")
            self.assertEqual(render_frame(image, 0, 1).plain, "")
            self.assertEqual(render_frame(image, 1, 0).plain, "")
            image.paste("black", (0, 0, 1, 2))
            span = render_frame(image, 1, 1).spans[0]
            self.assertEqual(span.style.bgcolor.triplet.hex, "#000000")
            self.assertTrue(span.style.meta["animation_pixel"])

    async def test_standalone_banner_uses_entire_window_and_quits_independently(self):
        from command_deck.interface.banner_app import BannerApp

        app = BannerApp()
        with patch.object(TerminalAnimation, "load_library"):
            async with app.run_test(size=(40, 24)) as pilot:
                banner = app.query_one(TerminalAnimation)
                banner._use_animation(
                    (AnimationFrame(Image.new("RGBA", (8, 4), "red"), 10),),
                    "local.apng",
                    0,
                )
                await pilot.pause()
                self.assertEqual(tuple(banner.content_size), (40, 24))
                self.assertEqual(len(banner.render().plain.splitlines()), 24)
                await pilot.resize_terminal(30, 40)
                await pilot.pause()
                self.assertEqual(tuple(banner.content_size), (30, 40))
                self.assertEqual(len(banner.render().plain.splitlines()), 40)
                await pilot.resize_terminal(300, 100)
                await pilot.pause()
                self.assertEqual(tuple(banner.content_size), (160, 60))
                self.assertEqual((banner.region.x, banner.region.y), (70, 20))
                await pilot.press("q")
            self.assertFalse(banner._rendered_frames)

    def test_solid_color_runs_are_combined_without_losing_artwork(self):
        with Image.new("RGBA", (80, 48), "red") as image:
            rendered = render_frame(image, 80, 24)
            self.assertEqual(rendered.plain.splitlines(), ["▀" * 80] * 24)
            self.assertEqual(len(rendered.spans), 24)

    async def test_slow_rendering_increases_frame_delay(self):
        widget = TerminalAnimation()
        app = App()
        with patch.object(widget, "load_library"):
            async with app.run_test() as pilot:
                await app.mount(widget)
                widget._use_animation(
                    (AnimationFrame(Image.new("RGBA", (8, 4), "red"), 0.05),),
                    "local.apng",
                    0,
                )
                widget._render_duration = 0.12
                with patch.object(widget, "set_timer") as timer:
                    widget._show_frame()
                self.assertAlmostEqual(timer.call_args.args[0], 0.24)

    async def test_unicode_playback_resizes_and_cleans_cache(self):
        widget = TerminalAnimation()
        app = App()
        with patch.object(widget, "load_library"):
            async with app.run_test(size=(20, 12)) as pilot:
                await app.mount(widget)
                widget.styles.height = 4
                await pilot.pause()
                widget._use_animation(
                    (
                        AnimationFrame(Image.new("RGBA", (8, 4), "red"), 0.1),
                        AnimationFrame(Image.new("RGBA", (8, 4), "blue"), 0.1),
                    ),
                    "local.apng",
                    0,
                )
                first = widget.render().spans
                widget._advance()
                self.assertNotEqual(widget.render().spans, first)
                await pilot.resize_terminal(10, 12)
                await pilot.pause()
                self.assertEqual(
                    [len(line) for line in widget.render().plain.splitlines()], [10] * 4
                )
                self.assertLessEqual(len(widget._rendered_frames), 4)
                await widget.remove()
                self.assertFalse(widget._rendered_frames)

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

    async def test_local_library_loads_and_skips_invalid_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "broken.gif").write_bytes(b"invalid")
            path = folder / "original.gif"
            first = Image.new("RGB", (8, 8), "red")
            first.save(
                path,
                save_all=True,
                append_images=[Image.new("RGB", (8, 8), "blue")],
                duration=80,
                loop=0,
            )
            widget = TerminalAnimation(directory=folder)
            app = App()
            async with app.run_test() as pilot:
                await app.mount(widget)
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertEqual(widget.animation_name, "original.gif")
                self.assertEqual(len(widget.frames), 2)
                await pilot.resize_terminal(40, 20)
                await pilot.pause()
                self.assertIn("▀", widget.render().plain)
                frame_index = widget.frame_index
                widget._advance()
                self.assertNotEqual(widget.frame_index, frame_index)
                frame_index = widget.frame_index
                await widget.remove()
                await pilot.pause(0.2)
                self.assertEqual(widget.frame_index, frame_index)
                self.assertFalse(widget._rendered_frames)
            path.unlink()
            for missing_asset in ("invalid", "empty", "missing"):
                with self.subTest(assets=missing_asset):
                    if missing_asset == "empty":
                        (folder / "broken.gif").unlink()
                    elif missing_asset == "missing":
                        folder.rmdir()
                    widget = TerminalAnimation(directory=folder)
                    app = App()
                    async with app.run_test() as pilot:
                        await app.mount(widget)
                        await app.workers.wait_for_complete()
                        await pilot.resize_terminal(40, 20)
                        widget._advance()
                        await pilot.pause()
                        self.assertEqual(widget.render().plain, "")
                        self.assertFalse(widget.frames)
                        self.assertIsNone(widget._timer)
                        self.assertFalse(widget._loading_animation)

    async def test_banner_stays_blank_until_local_animation_loads(self):
        widget = TerminalAnimation()
        app = App()
        with patch.object(widget, "load_library"):
            async with app.run_test() as pilot:
                await app.mount(widget)
                await pilot.pause()
                self.assertEqual(widget.render().plain, "")
                self.assertIsNone(widget._timer)
                widget._use_animation(
                    (AnimationFrame(Image.new("RGBA", (8, 8), "red"), 0.1),),
                    "local.apng",
                    0,
                )
                self.assertIn("▀", widget.render().plain)
                self.assertIsNotNone(widget._timer)
