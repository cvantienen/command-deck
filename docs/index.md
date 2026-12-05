# Command Deck user guide

Command Deck organizes trusted shell commands in a source-only tmux workspace. Run `command_deck.py` in a TTY to create a dedicated, uniquely named session with a full-width animation pane above side-by-side commands and description/code preview panes and a regular interactive `$SHELL -i` across the bottom (40% by default). Use a terminal at least 100 columns × 30 rows. All panes start in the caller's working directory. When already inside tmux, the client switches to the dedicated session; otherwise Command Deck attaches to it. Non-TTY launches retain the printed fallback for browsing.

Application code lives in the `command_deck/` package, with `core/`, `interface/`, `shell/`, and `docs/` subpackages and `command_deck/__main__.py` as its package entry point. Root `command_deck.py` is the source launcher. Use the absolute paths to the project's `.venv/bin/python` and `command_deck.py` to launch from any directory without activating the environment. From the project root, `.venv/bin/python -m command_deck` is also available. See [Source setup and troubleshooting](development.md). tmux is required.

## Find and run commands

1. Browse command names grouped beneath unnumbered category headings. Categories start expanded; **-** indicates expanded and **+** indicates collapsed. Click a heading or focus it with arrow keys and press Enter to toggle it. Collapsed state is retained across refreshes during the current app session.
2. Select a command row to see its description, starting directory, and commands. Category headings show a toggle hint and cannot launch commands.
3. Double-click the selected command row or press Enter. A single click only selects and previews; there is no Run button.

Saved command entries are joined with `&&`; a later entry runs only if the previous one succeeds. A configured starting directory is shell-quoted and applied before the commands. Blank starting paths preserve the bottom shell's current directory.

Single-line foreground commands are pasted literally via a tmux buffer into the bottom shell, followed by Enter. Their `cd` and `export` changes persist in the interactive shell. Literal multiline saved scripts instead run through `$SHELL` using a quoted path to a private mode-0600 `.sh` file created with `NamedTemporaryFile`. They run in a subprocess: `cd` and `export` inside them do **not** change the interactive shell. Script files are cleaned up when the UI/session ends.

Keep the bottom shell at a clean prompt with no partially typed text before delivery. The guard rejects dead panes, copy mode, and non-shell foreground processes, but foreground-shell validation is only a heuristic, not reliable prompt detection. Delivery does not verify completion: read the bottom pane's output and errors.

Run commands individually from their selected rows. Numeric command codes and code-based multi-launch are not available.

Commands with `status_popup = true` instead use the noninteractive background runner. Notifications appear in the top UI's bottom-right corner. Success requires an exact standalone `COMMAND_DECK_SUCCESS` line and exit status 0; `COMMAND_DECK_FAIL` takes precedence, and a nonzero exit or missing success marker reports failure. See [Command format](configuration.md#command-format).

## Buttons

The selected command's title heads the description panel. Starting path and enabled run options share a compact metadata line, for example `Path: ~/projects/api · Confirm · Popup`; **Confirm** means confirmation before running, and **Popup** means the background status runner. Long metadata wraps when needed. Click the starting path to copy its full value, or the highlighted command to copy the saved commands joined with `&&` without the directory change. **Manage**, **Docs**, **Recent**, **Theme**, **Refresh**, **Top**, **History**, **Category**, **TOML**, and **Quit** form a four-column grid beside the snake. Buttons share an eight-column, one-row size; tooltips explain shortened labels. Narrow headers scroll horizontally without squeezing the artwork or changing panel spacing. The command table has no header or visible scrollbars and uses regular-weight text; arrow keys and mouse scrolling still navigate it. **Launch Docs** opens this documentation in your default browser. Configuration results, editing warnings, launch-submission messages, and errors appear as temporary in-app toast notifications in the bottom-right; there is no status row below the snake. Toasts use a compact overlay: showing or expiring notifications does not reserve pane space or resize the command list and open menus. They may briefly cover content; click a toast to dismiss it. The snake keeps all four artwork rows even in short panes; narrow widths use a shorter four-row snake. The bottom footer is removed. **Ctrl+A** opens Appearance and **Ctrl+S** opens History; all other keyboard controls remain available.

- **Recent** shows the last 10 commands saved in your shell history, newest first. Each has **Copy** and **Paste** buttons. Paste inserts into the bottom shell pane and selects it without pressing Enter; keep the prompt clean and review the command before executing it. Control characters and newlines are rejected for Recent Paste, even though saved scripts support multiple lines; copy and review those entries instead. The popup cannot show commands that your shell has not yet written to its history file.
- Clipboard success and failure are shown as notifications. On macOS, copies use the local `pbcopy` utility.
- **Manage** contains New Command, Edit Command, Delete Command, New Category, and Delete Category. Select a command in the category you want to delete; Delete Category targets that row's category and requires confirmation. Empty categories can be removed through Edit TOML Settings.
- Cancel or Escape closes the Manage menu without changes.

## Keyboard controls

| Shortcut | Action |
| --- | --- |
| Ctrl+N | New command |
| Ctrl+R | Refresh commands and theme |
| Ctrl+T | View top commands from shell history |
| Ctrl+S | Export and open shell history |
| Ctrl+A | Open Appearance |
| Ctrl+Q (top pane) | Quit and kill only the dedicated owned tmux session, bottom shell, and its jobs |
| Ctrl+C (top pane) | Copy selected UI text |
| Ctrl+B, then Up/Down | Switch tmux panes |
| Ctrl+B, then Z (top pane selected) | Zoom/unzoom the top pane for Appearance and editor dialogs |
| Ctrl+B, then D | Detach, leaving the dedicated session running |

The printed fallback uses **Run** or **Preview**, followed by exact category and command names. Numeric codes and saved-code recall are removed; old saved-code history files are no longer read or written. Recent shell commands and shell-history keyboard actions remain available.

## tmux shell pane

The bottom pane is a regular interactive shell, not a Textual widget. Directory changes, environment variables, history, completion, Ctrl+C, and interactive programs behave as they normally do in that shell. Textual shortcuts apply in the top pane; shell input belongs to the bottom pane.

The shortcuts above assume tmux's default Ctrl+B prefix. Existing user tmux configuration is not overwritten, so your prefix or bindings may differ. To resize, press the prefix, then **:** and enter `resize-pane -U 5` or `resize-pane -D 5` to move the active pane's boundary. The initial split is 40% top UI and 60% bottom shell. The snake remains four rows tall; Appearance and editor dialogs may need the top pane zoomed. In short terminal windows, select the top pane and press **Ctrl+B, then Z** to zoom it before opening a dialog; repeat to unzoom. These are default bindings and may be overridden by your tmux configuration.

Detach to leave work running. Quit with Ctrl+Q in the top pane only when you intend to stop the owned session and its bottom shell jobs; unrelated tmux sessions remain untouched. Textual's boxed command, preview, editor, and dialog sections retain focus-border highlighting. Panels, status text, and buttons normally use the terminal's default background. Popup menus retain full text opacity and transparent terminal-background surfaces, without a blue tint or dimming; graphical blur is not supported in the terminal UI; shell previews retain syntax colors without a separate background. Selection/hover highlights and Appearance color swatches remain colored.

## Documentation lifecycle

On startup, Command Deck builds this MkDocs site and serves it on an OS-assigned available IPv4 loopback port. Launch Docs opens the actual bound URL only after the server is ready. It can retry startup if the first attempt failed. The server shuts down and releases its port when Command Deck quits. Detaching from tmux leaves it running. Other commands continue working if documentation is unavailable.

Only generated documentation is served, not your command configuration, history, or repository. The server listens on IPv4 loopback only; it is not exposed to other machines. This is a local documentation server, not a production web service.

See [Configuration and themes](configuration.md) and [Source setup and troubleshooting](development.md) for setup details.
