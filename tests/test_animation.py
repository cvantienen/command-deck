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

    def test_loader_excludes_apng_default_still_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preview.apng"
            with Image.new("RGBA", (8, 4), "green") as preview, Image.new(
                "RGBA", (8, 4), "red"
            ) as first, Image.new("RGBA", (8, 4), "blue") as second:
                preview.save(
                    path,
                    format="PNG",
                    save_all=True,
                    default_image=True,
                    append_images=[first, second],
                    duration=[80, 160],
                    loop=0,
                )
            frames = load_animation(path)
            try:
                self.assertEqual([frame.duration for frame in frames], [0.08, 0.16])
                self.assertEqual(
                    [frame.image.getpixel((0, 0)) for frame in frames],
                    [(255, 0, 0, 255), (0, 0, 255, 255)],
                )
            finally:
                for frame in frames:
                    frame.image.close()

    async def test_workspace_pane_keeps_fixed_image_scale_on_resize(self):
        from command_deck.interface.panes import WorkspacePane

        app = WorkspacePane("animation")
        with patch.object(TerminalAnimation, "load_library"), patch(
            "command_deck.interface.panes.read_state", return_value=None
        ):
            async with app.run_test(size=(120, 16)) as pilot:
                widget = app.query_one(TerminalAnimation)
                image = Image.new("RGBA", (180, 40), "green")
                for y in range(40):
                    for x in range(180):
                        image.putpixel((x, y), (x, y, 123, 255))
                original = image.tobytes()
                widget._use_animation((AnimationFrame(image, 10),), "scene.apng", 0)
                prepared = widget._prepared_frames[(0, 160)]
                self.assertEqual(prepared.size, (160, 36))
                for width, height in ((120, 16), (60, 20), (160, 24)):
                    with patch.object(
                        Image.Image, "resize", side_effect=AssertionError("must not rescale on resize")
                    ):
                        await pilot.resize_terminal(width, height)
                        await pilot.pause()
                    self.assertIs(widget._prepared_frames[(0, 160)], prepared)
                    rendered = widget._rendered_frames[widget._displayed_key]
                    self.assertEqual(len(rendered.plain.splitlines()), height)
                    self.assertTrue(
                        all(len(line) == width for line in rendered.plain.splitlines())
                    )
                    colored = [span for span in rendered.spans if span.style.color]
                    left = max(0, (160 - width) // 2)
                    top = max(0, (36 - height * 2) // 2)
                    self.assertEqual(
                        tuple(colored[0].style.color.triplet), prepared.getpixel((left, top))[:3]
                    )
                    self.assertEqual(
                        tuple(colored[-1].style.bgcolor.triplet),
                        prepared.getpixel((left + min(160, width) - 1, top + min(36, height * 2) - 1))[:3],
                    )
                    self.assertEqual(image.tobytes(), original)
                widget._use_animation(
                    (AnimationFrame(Image.new("RGBA", (2, 2), "red"), 10),),
                    "replacement.apng", 1,
                )
                with self.assertRaises(ValueError):
                    prepared.getpixel((0, 0))
                await widget.remove()
                self.assertFalse(widget._prepared_frames)

    async def test_embedded_banner_keeps_prepared_scale_on_resize(self):
        from command_deck.interface.sections import HeaderBox

        app = App()
        with patch.object(TerminalAnimation, "load_library"):
            async with app.run_test(size=(160, 24)) as pilot:
                await app.mount(HeaderBox())
                widget = app.query_one(TerminalAnimation)
                widget.styles.width = "100%"
                widget.styles.height = "100%"
                image = Image.new("RGBA", (180, 48))
                for y in range(image.height):
                    for x in range(image.width):
                        image.putpixel((x, y), (x, y, 123, 255))
                original = image.tobytes()
                widget._use_animation((AnimationFrame(image, 10),), "scene.apng", 0)
                prepared = widget._prepared_frames[(0, 160)]
                self.assertEqual(prepared.size, (160, 43))
                with patch.object(
                    Image.Image, "resize", side_effect=AssertionError("must not rescale on resize")
                ):
                    for size in ((160, 24), (80, 16), (200, 30)):
                        await pilot.resize_terminal(*size)
                        await pilot.pause()
                        width, height = widget.content_size
                        rendered = widget._rendered_frames[widget._displayed_key]
                        colored = [span for span in rendered.spans if span.style.color]
                        self.assertIs(widget._prepared_frames[(0, 160)], prepared)
                        expected = render_frame(prepared, width, height, source_pixels=True)
                        self.assertEqual(rendered.plain, expected.plain)
                        self.assertEqual(rendered.spans, expected.spans)
                        self.assertEqual(image.tobytes(), original)

    def test_fixed_width_downsamples_whole_scene_independently_of_viewport(self):
        with Image.new("RGB", (720, 405), "green") as image:
            image.paste("red", (0, 0, 720, 100))
            image.paste("blue", (0, 305, 720, 405))
            original = image.tobytes()
            resize = Image.Image.resize
            sizes = []

            def record_resize(source, size, *args, **kwargs):
                sizes.append(size)
                return resize(source, size, *args, **kwargs)

            with patch.object(Image.Image, "resize", record_resize):
                wide = render_frame(image, 160, 40, fixed_width=120)
                narrow = render_frame(image, 60, 16, fixed_width=120)
            self.assertEqual(sizes, [(120, 68), (120, 68)])
            colors = {
                tuple(color.triplet)
                for span in wide.spans
                for color in (span.style.color, span.style.bgcolor)
                if color is not None
            }
            self.assertTrue({(255, 0, 0), (0, 128, 0), (0, 0, 255)} <= colors)
            self.assertEqual(wide.plain.splitlines()[:3], [" " * 160] * 3)
            self.assertEqual(wide.plain.splitlines()[-3:], [" " * 160] * 3)
            self.assertTrue(all(len(line) == 60 for line in narrow.plain.splitlines()))
            self.assertEqual(image.tobytes(), original)

    async def test_workspace_panes_have_no_opaque_background(self):
        from command_deck.interface.panes import WorkspacePane

        for role in ("animation", "preview"):
            with self.subTest(role=role), patch.object(TerminalAnimation, "load_library"), patch(
                "command_deck.interface.panes.read_state", return_value=None
            ):
                app = WorkspacePane(role)
                async with app.run_test(size=(160, 24)) as pilot:
                    if role == "animation":
                        app.query_one(TerminalAnimation)._use_animation(
                            (AnimationFrame(Image.new("RGBA", (2, 2), "black"), 10),),
                            "black.apng", 0,
                        )
                    else:
                        app.categories = {"Example": {"Test": {
                            "commands": ["echo test"], "description": "Sample description"
                        }}}
                        app.preview("Example", "Test")
                        rendered = app.query_one("#preview").render().plain
                        self.assertIn("Description", rendered)
                        self.assertIn("Command", rendered)
                        self.assertFalse(set(rendered) & set("╭╮╰╯│─┌┐└┘"))
                    await pilot.pause()
                    self.assertEqual(app.styles.background.a, 0)
                    strips = app.screen._compositor.render_full_update().strips
                    segments = [segment for row in strips for strip in row for segment in strip]
                    self.assertTrue(segments)
                    for segment in segments:
                        if segment.style and segment.style.meta.get("animation_pixel"):
                            self.assertEqual(segment.style.bgcolor.triplet, (0, 0, 0))
                        elif segment.style and segment.style.bgcolor:
                            self.assertTrue(segment.style.bgcolor.is_default,
                                            (segment.text, segment.style))

    def test_render_contains_wide_and_tall_images_without_crop(self):
        for size, expected in (
            ((8, 4), [" " * 8, "▀" * 8, "▀" * 8, " " * 8]),
            ((4, 8), ["  " + "▀" * 4 + "  "] * 4),
        ):
            with self.subTest(size=size), Image.new("RGBA", size, "red") as image:
                original = image.tobytes()
                self.assertEqual(render_frame(image, 8, 4).plain.splitlines(), expected)
                self.assertEqual(image.tobytes(), original)
        for size, edges in (
            ((24, 8), ((0, 0, 8, 8), (16, 0, 24, 8))),
            ((8, 24), ((0, 0, 8, 8), (0, 16, 8, 24))),
        ):
            with self.subTest(size=size), Image.new("RGBA", size, "green") as image:
                image.paste("red", edges[0])
                image.paste("blue", edges[1])
                rendered = render_frame(image, 12, 6)
                colors = {
                    tuple(color.triplet)
                    for span in rendered.spans
                    for color in (span.style.color, span.style.bgcolor)
                    if color is not None
                }
                for channel in range(3):
                    self.assertTrue(
                        any(
                            color[channel] > 100
                            and color[channel]
                            > max(color[(channel + 1) % 3], color[(channel + 2) % 3])
                            * 2
                            for color in colors
                        ),
                        (channel, colors),
                    )

    def test_source_pixels_clip_center_without_resampling(self):
        with Image.new("RGBA", (6, 8)) as image:
            for y in range(8):
                for x in range(6):
                    image.putpixel((x, y), (x * 30, y * 20, 123, 255))
            original = image.tobytes()
            with patch.object(
                Image.Image, "resize", side_effect=AssertionError("must not resize")
            ):
                rendered = render_frame(image, 4, 2, source_pixels=True)
            self.assertEqual(rendered.plain.splitlines(), ["▀" * 4] * 2)
            self.assertEqual(
                tuple(rendered.spans[0].style.color.triplet), (30, 40, 123)
            )
            self.assertEqual(
                tuple(rendered.spans[-1].style.bgcolor.triplet), (120, 100, 123)
            )
            self.assertEqual(image.tobytes(), original)

    def test_centered_source_handles_odd_sizes_and_mixed_crop_padding(self):
        with Image.new("RGBA", (7, 9)) as image:
            for y in range(image.height):
                for x in range(image.width):
                    image.putpixel((x, y), (x * 30, y * 20, 123, 255))
            with patch.object(
                Image.Image, "resize", side_effect=AssertionError("must not resize")
            ):
                for viewport, first, last in (
                    ((4, 3), (30, 20, 123), (120, 120, 123)),
                    ((10, 2), (0, 40, 123), (180, 100, 123)),
                ):
                    with self.subTest(viewport=viewport):
                        rendered = render_frame(image, *viewport, source_pixels=True)
                        colored = [span for span in rendered.spans if span.style.color]
                        self.assertEqual(tuple(colored[0].style.color.triplet), first)
                        self.assertEqual(tuple(colored[-1].style.bgcolor.triplet), last)
                        self.assertTrue(
                            all(len(line) == viewport[0] for line in rendered.plain.splitlines())
                        )

    def test_small_source_stays_unscaled_centered_with_transparent_space(self):
        with Image.new("RGBA", (2, 2), "red") as image:
            rendered = render_frame(image, 6, 3, source_pixels=True)
            self.assertEqual(rendered.plain.splitlines(), [" " * 6, "  ▀▀  ", " " * 6])
            self.assertTrue(
                all(
                    span.style.bgcolor is None
                    for span in rendered.spans
                    if span.style.color is None
                )
            )

    def test_full_viewport_preserves_source_ratio_and_uses_more_samples(self):
        for size, viewport, expected in (
            ((120, 40), (120, 20), ["▀" * 120] * 20),
            ((40, 120), (40, 60), ["▀" * 40] * 60),
            ((12, 4), (12, 4), [" " * 12, "▀" * 12, "▀" * 12, " " * 12]),
        ):
            with self.subTest(size=size), Image.new("RGBA", size, "red") as image:
                rendered = render_frame(image, *viewport, square=False)
                self.assertEqual(rendered.plain.splitlines(), expected)
        with Image.new("RGBA", (120, 40), "green") as image:
            image.paste("red", (0, 0, 20, 40))
            image.paste("blue", (100, 0, 120, 40))
            rendered = render_frame(image, 120, 20, square=False)
            self.assertEqual(rendered.spans[0].style.color.triplet.hex, "#ff0000")
            self.assertEqual(rendered.spans[-1].style.color.triplet.hex, "#0000ff")
            self.assertGreater(
                len(rendered.plain), len(render_frame(image, 120, 20).plain)
            )

    def test_render_bounds_square_to_half_block_viewport(self):
        for viewport, expected in (
            ((20, 4), ["▀" * 8] * 4),
            ((4, 20), ["▀" * 4] * 2),
            ((5, 4), ["▀" * 5] * 3),
            ((1, 1), ["▀"]),
        ):
            with self.subTest(viewport=viewport), Image.new(
                "RGB", (8, 8), "red"
            ) as image:
                rendered = render_frame(image, *viewport)
                self.assertEqual(rendered.plain.splitlines(), expected)
                if min(viewport[0], viewport[1] * 2) % 2:
                    self.assertIsNone(rendered.spans[-1].style.bgcolor)
        for size in ((1, 1000), (1000, 1)):
            with self.subTest(size=size), Image.new("RGBA", size, "red") as image:
                self.assertIn(
                    "#ff0000",
                    {
                        span.style.color.triplet.hex
                        for span in render_frame(image, 4, 2).spans
                        if span.style.color is not None
                    },
                )

    def test_render_resizes_original_once_with_lanczos(self):
        resize = Image.Image.resize
        calls = []

        def record_resize(image, size, *args, **kwargs):
            calls.append((image.mode, image.size, size, kwargs.get("resample")))
            return resize(image, size, *args, **kwargs)

        with Image.new("RGB", (30, 10), "red") as image, patch.object(
            Image.Image, "resize", record_resize
        ):
            render_frame(image, 12, 6)
        # Pillow internally resizes premultiplied-alpha pixels as well.
        self.assertEqual(
            calls[0], ("RGBA", (30, 10), (12, 4), Image.Resampling.LANCZOS)
        )
        self.assertTrue(all(call[1:3] == ((30, 10), (12, 4)) for call in calls))

    def test_render_preserves_transparent_padding_and_source_alpha(self):
        with Image.new("RGBA", (4, 2), (255, 0, 0, 0)) as image:
            image.putpixel((0, 0), (0, 0, 255, 128))
            image.putpixel((3, 1), (0, 255, 0, 255))
            rendered = render_frame(image, 4, 2)
            self.assertEqual(rendered.plain.splitlines(), ["▄   ", "   ▀"])
            colored = [span.style for span in rendered.spans if span.style.color]
            self.assertEqual(
                [style.color.triplet.hex for style in colored], ["#0000ff", "#00ff00"]
            )
            self.assertTrue(all(span.style.bgcolor is None for span in rendered.spans))
            self.assertTrue(all(not span.style.meta for span in rendered.spans))

    def test_render_transparency_black_and_empty_viewport(self):
        with Image.new("RGBA", (2, 2)) as image:
            image.putpixel((0, 1), (0, 0, 255, 255))
            self.assertEqual(render_frame(image, 2, 1).plain, "▄ ")
            self.assertEqual(render_frame(image, 0, 1).plain, "")
            self.assertEqual(render_frame(image, 1, 0).plain, "")
            image.paste("black", (0, 0, 1, 2))
            span = render_frame(image, 2, 1).spans[0]
            self.assertEqual(span.style.bgcolor.triplet.hex, "#000000")
            self.assertTrue(span.style.meta["animation_pixel"])

    def test_solid_color_runs_are_combined_without_losing_artwork(self):
        with Image.new("RGBA", (80, 80), "red") as image:
            rendered = render_frame(image, 80, 24)
            self.assertEqual(rendered.plain.splitlines(), ["▀" * 48] * 24)
            self.assertEqual(len(rendered.spans), 24)

    def test_rotation_interval_controls_scheduling_and_replacement(self):
        for interval in (None, 2.5):
            with self.subTest(interval=interval):
                widget = (
                    TerminalAnimation()
                    if interval is None
                    else TerminalAnimation(rotation_interval=interval)
                )
                expected = 60 if interval is None else interval
                self.assertEqual(widget.rotation_interval, expected)
                with patch.object(widget, "_show_frame"), patch.object(
                    widget, "set_timer"
                ) as timer:
                    widget._use_animation((), "first.apng", 0)
                    timer.assert_called_once_with(expected, widget._rotate_animation)
                    previous = widget._rotation_timer
                    timer.reset_mock()
                    widget._use_animation((), "second.apng", 1)
                    previous.stop.assert_called_once_with()
                    timer.assert_called_once_with(expected, widget._rotate_animation)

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
                    [len(line) for line in widget.render().plain.splitlines()], [8] * 4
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
