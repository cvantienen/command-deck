"""Original ASCII banner designs and startup selection."""

from random import choice
from typing import NamedTuple


class BannerArt(NamedTuple):
    name: str
    lines: tuple[str, ...]


BANNER_ART = (
    BannerArt(
        "horizon",
        (
            "       .       *        .",
            "  .       .        .       *",
            " _/\\_/\\______/\\_/\\_____/\\_",
            "~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~",
        ),
    ),
    BannerArt(
        "fireworks",
        (
            "       .  *  .",
            "   *  \\  |  /  *",
            "     --  +  --",
            "       /  |  \\",
        ),
    ),
    BannerArt(
        "fire",
        (
            "      (  )",
            "    ( )  ( )",
            "   /\\/\\/\\/\\",
            "  /  /\\/\\  \\",
        ),
    ),
    BannerArt(
        "bouncing-balls",
        (
            "  o             O",
            "      o    o",
            "   .----. .----.",
            "   |____| |____|",
        ),
    ),
    BannerArt(
        "plasma",
        (
            "  .-~~~~-.  .-~~~~-.",
            " /  .--.  \\/  .--.  \\",
            " \\  '--'  /\\  '--'  /",
            "  '-.__.-'  '-.__.-'",
        ),
    ),
    BannerArt(
        "rain",
        (
            "  .--.       .--.",
            " (____)     (____)",
            "  ' ' ' ' ' ' ' '",
            " / / / / / / / / /",
        ),
    ),
    BannerArt(
        "spinning-donut",
        (
            "      .----.",
            "   .-'  __  '-.",
            "  /  .-'  '-.  \\",
            "  \\  '-.__.-'  /",
        ),
    ),
)


def choose_banner_art() -> BannerArt:
    """Choose one original banner design when the app starts."""
    return choice(BANNER_ART)
