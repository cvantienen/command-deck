# Command Deck user guide

Command Deck organizes trusted shell commands in a source-only tmux workspace. Run `command_deck.py` in a TTY to create a dedicated, uniquely named session with side-by-side commands and description/code preview boxes in one full-width UI pane and a regular interactive `$SHELL -i` across the bottom (70% by default). Smaller terminal windows are supported; enlarge or zoom the UI for more room. All panes start in the caller's working directory. When already inside tmux, the client switches to the dedicated session; otherwise Command Deck attaches to it. Non-TTY launches retain the printed fallback for browsing.

Application code lives in the `command_deck/` package, with `core/`, `interface/`, `shell/`, and `docs/` subpackages and `command_deck/__main__.py` as its package entry point. Root `command_deck.py` is the source launcher. Use the absolute paths to the project's `.venv/bin/python` and `command_deck.py` to launch from any directory without activating the environment. From the project root, `.venv/bin/python -m command_deck` is also available. See [Source setup and troubleshooting](development.md). tmux is required.

## Find and run commands

1. Browse command names grouped beneath unnumbered category headings. Categories start folded; headings have no marker and command rows use a leading dash. Click a heading or focus it with arrow keys and press Enter to toggle it. Collapsed state is retained across refreshes during the current app session.
2. Select a command row to see its description, starting directory, and commands. Category headings show a toggle hint and cannot launch commands.
3. Double-click the selected command row or press Enter. A single click only selects and previews; there is no Run button.

Saved command entries are joined with `&&`; a later entry runs only if the previous one succeeds. A configured starting directory is shell-quoted and applied before the commands. Blank starting paths preserve the bottom shell's current directory.

Single-line foreground commands are pasted literally via a tmux buffer into the bottom shell, followed by Enter. Their `cd` and `export` changes persist in the interactive shell. Literal multiline saved scripts instead run through `$SHELL` using a quoted path to a private mode-0600 `.sh` file created with `NamedTemporaryFile`. They run in a subprocess: `cd` and `export` inside them do **not** change the interactive shell. Script files are cleaned up when the UI/session ends.

Keep the bottom shell at a clean prompt with no partially typed text before delivery. The guard rejects dead panes, copy mode, and non-shell foreground processes, but foreground-shell validation is only a heuristic, not reliable prompt detection. Delivery does not verify completion: read the bottom pane's output and errors.

Run commands individually from their selected rows. Numeric command codes and code-based multi-launch are not available.

Commands with `status_popup = true` instead use the noninteractive background runner. Notifications appear in the top UI's bottom-right corner. Success requires an exact standalone `COMMAND_DECK_SUCCESS` line and exit status 0; `COMMAND_DECK_FAIL` takes precedence, and a nonzero exit or missing success marker reports failure. See [Command format](configuration.md#command-format).

## Buttons

The selected command's title heads the description panel. Starting path and enabled run options share a compact metadata line, for example `Path: ~/projects/api · Confirm · Popup`; **Confirm** means confirmation before running, and **Popup** means the background status runner. Long metadata wraps when needed. Click the starting path to copy its full value, or the highlighted command to copy the saved commands joined with `&&` without the directory change. **Manage**, **Animation**, **Recent**, **Settings**, **Top**, and **History** are available through the Options icon in the one-row toolbar below both boxes. **Animation** opens a full-deck modal; use Close or Escape to stop playback and return. Notifications appear above the action row without reserving space. The table has no header or visible scrollbars. Ctrl+A opens Settings and Ctrl+S opens History.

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
| Ctrl+A | Open Settings |
| Ctrl+Q (top pane) | Quit and kill only the dedicated owned tmux session, bottom shell, and its jobs |
| Ctrl+C (top pane) | Copy selected UI text |
| Ctrl+B, then Up/Down | Switch tmux panes |
| Ctrl+B, then Z (top pane selected) | Zoom/unzoom the top pane for Appearance and editor dialogs |
| Ctrl+B, then D | Detach, leaving the dedicated session running |

The printed fallback uses **Run** or **Preview**, followed by exact category and command names. Numeric codes and saved-code recall are removed; old saved-code history files are no longer read or written. Recent shell commands and shell-history keyboard actions remain available.

## tmux shell pane

The bottom pane is a regular interactive shell, not a Textual widget. Directory changes, environment variables, history, completion, Ctrl+C, and interactive programs behave as they normally do in that shell. Textual shortcuts apply in the top pane; shell input belongs to the bottom pane.

The shortcuts above assume tmux's default Ctrl+B prefix. Existing user tmux configuration is not overwritten, so your prefix or bindings may differ. To resize, press the prefix, then **:** and enter `resize-pane -U 5` or `resize-pane -D 5` to move the active pane's boundary. The initial bottom shell height is 70%; the browser and preview share the remaining space. Dialogs automatically zoom the browser and restore the split on closing, unless it was already manually zoomed.

Detach to leave work running. Quit with Ctrl+Q in the top pane only when you intend to stop the owned session and its bottom shell jobs; unrelated tmux sessions remain untouched. Textual's boxed command, preview, editor, and dialog sections retain focus-border highlighting. Panels, status text, and buttons normally use the terminal's default background. Popup menus retain full text opacity and transparent terminal-background surfaces, without a blue tint or dimming; graphical blur is not supported in the terminal UI; shell previews retain syntax colors without a separate background. Selection/hover highlights and Appearance color swatches remain colored.

## Documentation lifecycle

On startup, Command Deck builds this MkDocs site and serves it on an OS-assigned available IPv4 loopback port. Launch Docs opens the actual bound URL only after the server is ready. It can retry startup if the first attempt failed. The server shuts down and releases its port when Command Deck quits. Detaching from tmux leaves it running. Other commands continue working if documentation is unavailable.

Only generated documentation is served, not your command configuration, history, or repository. The server listens on IPv4 loopback only; it is not exposed to other machines. This is a local documentation server, not a production web service.

See [Configuration and themes](configuration.md) and [Source setup and troubleshooting](development.md) for setup details.

### Compact options and command import

The one-row toolbar below both boxes contains a left-aligned **☰ Options** button, a compact single-line command input, and a **→** submit button. Options opens the former toolbar actions (Manage, Animation, Recent, Settings, Top, and History). Paste a shell command and click the arrow or press Enter to open New Command with the shell text prefilled and normal option defaults. Finish the title, category, description, starting path, and run options, then Save. Import never executes the pasted command. Cancel leaves the input available to retry. Blank input is rejected; use the editor for multiline scripts.

### System stats and panel layout

The upper workspace has two sections (40% Commands, 60% Description): **Commands** and **Description**. Basic computer stats appear in Description only on startup, until the first command preview replaces them. Category navigation and Refresh do not restore stats after that. Startup computer stats run local Fastfetch once in a background worker with a 10-second timeout, showing OS, host, kernel, uptime, CPU usage, memory, and disks without a logo or user configuration. Missing Fastfetch or collection failures appear inside Description; on macOS install it with `brew install fastfetch`. Nothing is installed automatically.

The one-row command-import toolbar sits flush at the bottom with transparent input and zero input/toolbar padding or margin. The legacy `workspace_browser_percent` setting remains accepted but is retained for compatibility with the default 40/60 split. Panel-content padding settings remain available.

### Settings navigation and dark themes

Open **Options → Settings** or **Ctrl+A**. The Settings section selector groups **Appearance**, **Workspace**, **Panel padding**, **Preview Sections**, and **Tools**, followed by advanced color groups. **Docs** and **Config** are only in **Settings → Tools**, not Options or Manage. Docs opens the local guide without discarding the draft. Config closes Settings and discards unsaved previews before opening Open Config File / Reload Config; save first to keep your changes. **New Category** remains in **Manage**, with no separate Category shortcut in Options.

**Midnight**, **Ocean**, **Slate**, and **High contrast** replace the complete draft palette with cohesive cool dark backgrounds, readable text, selection/hover highlights, borders, and action accents. Transparent deck, dialog, and popup surfaces remain transparent; theme backgrounds still apply where intended, such as the Animation viewer. Save commits the draft colors, workspace spacing, and preview-section order together; Cancel/Escape restores them. Reset defaults affects colors only.

The command-import row has no added margin or padding and sits at the UI pane’s bottom edge. tmux retains one mandatory blank separator row above the execution shell.
