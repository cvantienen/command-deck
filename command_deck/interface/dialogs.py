"""Public dialog exports for Command Deck.

Implementations live in dialog_components, grouped by responsibility. Existing
imports from this module remain supported.
"""

from command_deck.interface.dialog_components.editing import (
    CommandVariables,
    CommandEditor,
    CategoryEditor,
)
from command_deck.interface.dialog_components.execution import (
    ConfirmRun,
    CommandStatus,
)
from command_deck.interface.dialog_components.appearance import (
    ThemeSettings,
)
from command_deck.interface.dialog_components.simple import (
    HistoryViewer,
    ConfirmDelete,
    ActionMenu,
    RecentCommands,
)

__all__ = [
    "CommandVariables",
    "CommandEditor",
    "HistoryViewer",
    "CategoryEditor",
    "ConfirmRun",
    "CommandStatus",
    "ConfirmDelete",
    "ActionMenu",
    "ThemeSettings",
    "RecentCommands",
]
