#!/usr/bin/env python3
"""Compatibility entry point for ``python -m command_deck``."""

from command_deck.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
