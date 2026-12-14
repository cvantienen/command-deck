# Command Deck — Source & Developer Overview

Command Deck is a source-only command launcher with a Textual UI and a regular interactive shell in a dedicated tmux session. Commands and theme settings are stored in source-adjacent TOML. Normal commands are pasted into the bottom shell pane; noninteractive background commands use bottom-right Textual notifications, live output, and a fixed script success/failure protocol. Non-TTY launches retain a printed browsing fallback. Use Settings → Tools → Config → Open Config File to open the active settings file, then Reload Config or Ctrl+R to load saved changes.

## Quick start

tmux is required. On macOS:

```sh
brew install tmux
```

Set up the source environment:

From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Launch from any directory using absolute interpreter and script paths (adjust for your checkout):

```sh
/Users/bidoof/Documents/Development/HelperScripts/command_deck/.venv/bin/python /Users/bidoof/Documents/Development/HelperScripts/command_deck/command_deck.py
```

No environment activation is needed; the source launcher uses the existing interpreter. Application code is in the `command_deck/` package, with `command_deck/__main__.py` as its package entry point. From the project root, `.venv/bin/python -m command_deck` is also supported; use the absolute-path root `command_deck.py` launcher when starting from another directory. In a TTY, `command_deck.py` creates a dedicated, uniquely named tmux session with side-by-side command browser and description/code preview boxes in one full-width UI pane, plus a regular `$SHELL -i` across the bottom (70% by default). Smaller terminal windows are supported; the UI retains at least four rows when space permits, reducing the shell share as needed. All processes start in the caller's working directory. If already inside tmux, the client switches to the dedicated session; otherwise it attaches. There is no app packaging or installation step. Previous installed applications, user configuration, and assets are left untouched; migration into source-adjacent `command_lists.toml` is manual if desired.

With default tmux bindings, press **Ctrl+B**, then **Up/Down** to switch panes, or the prefix then **:** and enter `resize-pane -U 5` / `resize-pane -D 5` to move the active pane's boundary. Pane borders and titles are hidden in the dedicated session; mouse selection/resizing remains enabled and global tmux configuration is unchanged. Prefixes and shortcuts may differ. Settings dialogs temporarily zoom the command pane and restore the split view on close. **Ctrl+Q in the command pane** quits and kills only the dedicated owned session, including the bottom shell and its jobs. **Ctrl+B, then D** detaches and leaves it running; other tmux sessions remain untouched.

## Local documentation

Command Deck builds its MkDocs documentation automatically when its Textual interface starts and serves it on an OS-assigned available IPv4 loopback port. **Launch Docs** opens the actual bound URL once ready, or retries a failed start. The server shuts down and releases its port when Command Deck quits; detaching from tmux leaves it running.

The operating system selects an available port when Command Deck binds, avoiding a fixed-port collision or stale port check. The server binds only to IPv4 loopback, not the network. Only generated documentation is served, not your settings, history, or source tree. Other commands continue working if docs are unavailable.

Read the [user guide](docs/index.md), [configuration/theme guide](docs/configuration.md), and [source setup/troubleshooting guide](docs/development.md). Changes to source docs appear after restarting Command Deck.

## Code map

Application code lives in the [`command_deck/`](command_deck/) Python package rather than the former top-level modules:

- [`command_deck/__main__.py`](command_deck/__main__.py) — package entry point for `python -m command_deck` from the project root.
- [`command_deck.py`](command_deck.py) — source launcher at the project root; supports launching from any working directory.
- [`command_deck/core/`](command_deck/core/) — core configuration, command selection, and history logic.
- [`command_deck/interface/`](command_deck/interface/) — Textual app composition/lifecycle (`tui.py`), browser and preview behavior (`tui_browser.py`), command execution/editing (`tui_execution.py`), action dispatch/configuration (`tui_actions.py`), dialogs, widgets, styling, and printed fallback interface.
- [`command_deck/shell/`](command_deck/shell/) — tmux session startup, shell-pane command delivery, background execution, and owned-process cleanup.
- [`command_deck/docs/`](command_deck/docs/) — managed documentation build and loopback serving code. This is distinct from the root [`docs/`](docs/) guide sources and [`mkdocs.yml`](mkdocs.yml).
- [`command_lists.toml`](command_lists.toml) — source-adjacent command list and optional `[__theme__]` overrides; settings are not taken from a previous installation's user configuration.
- An optional adjacent legacy `command_lists.json` is migrated when no TOML exists and retained afterward; TOML is authoritative after migration.
- [`requirements.txt`](requirements.txt) — runtime dependencies: Rich, Textual, tomli-w, MkDocs, and Pillow. tmux supplies the shell pane; no macOS app build or packaging files are required.

Former top-level implementation-module paths are no longer the source layout. Use the package directories above when extending the application.

### Tests

Tests live in [`tests/`](tests/), grouped by area:

- [`tests/test_interface.py`](tests/test_interface.py) — printed menu and preview rendering, selection handling, and help behavior.
- [`tests/test_history.py`](tests/test_history.py) — shell-history parsing, recent selection persistence, and arrow-key input.
- [`tests/test_config.py`](tests/test_config.py) — TOML validation, theme preservation, and JSON/schema migration.
- [`tests/test_terminal.py`](tests/test_terminal.py) — session startup, shell payloads, starting directories, and command delivery.
- [`tests/test_docs.py`](tests/test_docs.py) — documentation serving, canonical URLs, failure recovery, port release, and cleanup.
- [`tests/test_deck_tui.py`](tests/test_deck_tui.py) — Textual application behavior, layout, editing/live reload, and preview copy.
- [`tests/test_dialogs.py`](tests/test_dialogs.py) — extracted modal dialogs, confirmation, and status-popup behavior.
- [`tests/deck_test_case.py`](tests/deck_test_case.py) — shared isolated fixture for Textual tests, including mocked history access.

Run the suite from the repository root with `command_deck/.venv/bin/python -m unittest discover -s command_deck/tests -p 'test_*.py'`.

## Command configuration

```toml
[Development."My command"]
description = "A short explanation shown in the preview."
starting_path = "/path/to/project"
commands = ["python3 app.py", "echo finished"]
confirm_before_run = false
status_popup = false
```

The optional starting path is shell-quoted and prepended as `cd -- '<path>' &&`; a blank path preserves the bottom shell's current directory. Command entries run in order, joined with `&&`. Single-line foreground commands are pasted literally through a tmux buffer into the bottom shell pane, then Enter is sent; changes such as `cd` and `export` persist in that interactive shell. Literal multiline saved scripts are supported: Command Deck writes a private mode-0600 `NamedTemporaryFile` with a `.sh` suffix and sends `$SHELL` with the quoted script path to the bottom pane. The script runs in a subprocess, so its `cd` and `export` changes do not persist in the interactive shell. Script files are cleaned up when the UI/session ends. Delivery is rejected for dead panes, copy mode, or non-shell foreground processes. Foreground-shell validation is a heuristic, not reliable prompt detection: you must provide a clean prompt without partially typed input. Delivery is not completion tracking; read the bottom pane's output.

A selection may contain multiple background commands, but at most **one foreground command** (`status_popup = false`), which must be **last**. Preceding background work completes before that foreground command is delivered; multiple foreground commands or a foreground command followed by another selected command are rejected.

`status_popup = true` instead selects the noninteractive background runner; its starting path resolves from the app's working directory. The editor's background-run checkbox enables bottom-right notifications inside the top Textual UI. Running toasts show the latest three output lines and update to success or failure on completion. Command-run notifications, including successful builds, remain until you dismiss them; click the notification body to dismiss or **View output** to inspect output. **View output** opens a larger live-output window that follows incoming text after each layout update. Closing that window does not stop execution or delay the next selected command; quitting the app stops running background processes. Scripts must emit an exact standalone `COMMAND_DECK_SUCCESS` line and exit with status 0 to succeed; `COMMAND_DECK_FAIL`, a nonzero exit, or a missing success marker reports failure. Failure takes precedence if both markers appear. Output retains the latest 1 MiB and renders literally, not as markup. The compact toast and larger output window use the host terminal font; Textual cannot assign them a separately smaller font. An opened output window stays available after completion until Close. Markers are checked even when earlier output has been discarded. Flush script output for live updates (for example, use `python -u` for Python scripts). These commands are non-interactive; commands needing terminal input should leave the checkbox off. Obsolete launch settings are automatically removed when loading older configurations.

For example, a script can report completion with:

```sh
if perform_work; then
    printf '\nCOMMAND_DECK_SUCCESS\n'
else
    printf '\nCOMMAND_DECK_FAIL\n' >&2
    exit 1
fi
```

Set `confirm_before_run = true` on an individual command to show a Run/Cancel confirmation before executing it. The setting defaults to false, so existing commands and newly created commands do not prompt unless opted in. Invalid TOML or non-boolean launch settings are reported while the Textual UI retains the last valid menu.

Use **Manage** below the preview to open **New Command**, **Edit Command**, **Delete Command**, **New Category**, or **Delete Category**, or edit the source TOML directly. Changes are detected and reloaded automatically. Settings always use source-adjacent `command_lists.toml`; manually migrate desired settings from any previous user configuration.

## Reusable command variables

Use standalone, **unquoted** `{{name}}` placeholders for arguments that change between runs. Define any number of fields in that command's `variables` table. Names start with a letter or underscore and contain letters, digits, or underscores. Values are safely shell-quoted as individual arguments; do not put placeholders inside quotes, `sh -c` strings, or concatenate them into other arguments.

```toml
[UltimateKirby."Build & Upload Diagnostic"]
description = "Build diagnostic variants and upload to the Switch; Smash must be closed."
starting_path = "/Users/bidoof/Documents/Development/AutoSmashMod/kirby_assist_v2"
commands = ["export PATH=\"/Users/bidoof/.cargo/bin:$PATH\" && .venv/bin/python -u tools/release/build_variants.py --variant diagnostic && .venv/bin/python -u tools/release/upload_switch.py {{ip_address}} -v {{version}} -d --port 5000 --replace-sequences --allow-diagnostic-on-silent-ip --smash-closed && printf '\\nCOMMAND_DECK_SUCCESS\\n'"]
confirm_before_run = true
status_popup = true

[UltimateKirby."Build & Upload Diagnostic".variables.ip_address]
label = "Switch IP address"
default = "192.168.1.105"

[UltimateKirby."Build & Upload Diagnostic".variables.version]
label = "Release version"
default = "3.3.9"
```

Running opens a scrollable input popup after any launch confirmation. Fields preload `value` from the last submission, or `default` on the first run. Continue saves the entered values under each field's `value` key before launching; Cancel/Escape does not save or run anything. A failed command still retains its submitted values for retry. Empty or multiline values are rejected. Save failures prevent launch. Values are plain text in the active TOML file: **do not use this feature for passwords or secrets**. The printed fallback also prompts for variables; press Enter to reuse the displayed value.

Manage → New/Edit includes an optional Variables TOML editor. Enter `[ip_address]` followed by `label = "Switch IP address"` and `default = "192.168.1.105"`, then add `[version]` and further fields as needed. Existing remembered values survive command edits. Add corresponding `{{ip_address}}` and `{{version}}` arguments to the shell command. Variables are argument inputs, not executable shell fragments; scripts must not evaluate them as code.

## Runtime colors and reusable UI

Command Deck's root, layout, modal panels/dimmer, select popups, toast rack and toast surfaces are transparent so the terminal background shows through. Toast text and borders use configured accents. Appearance settings preview and warn about low popup contrast without changing chosen colors. Terminal profile opacity/transparency is a separate host-terminal setting, and visible transparency depends on terminal-emulator support.

**Styling stack:** Textual provides widgets, keyboard/mouse events, and CSS-like terminal layout (spacing, borders, alignment, colors, focus/hover states). Rich renders styled text, syntax highlighting, and grouped content. This is not browser CSS: there are no SVG icons, per-widget font sizes, or pixel-based layouts. Customize colors through the theme table below; layout rules, widgets, and UI actions live in [`command_deck/interface/`](command_deck/interface/).

Add a reserved `[__theme__]` table to the **same TOML file as the commands**:

```toml
[__theme__]
background = "#000000"
text = "#e4e4e4"
primary = "#96cbd6"
browser_border = "#96cbd6"
preview_border = "#c6a0d8"
terminal_border = "#9acfc6"
terminal_focus_border = "#ddbc98"
new_button = "#9acfc6"
edit_button = "#acb7df"
button_focus_background = "#26313a"
selection_background = "#17313a"
dialog_background = "#131016"
```

Use six-digit `#RRGGBB` colors. Omitted keys use defaults; unknown keys and invalid colors retain the last valid theme. Command saves preserve theme overrides, and changes live-reload within about one second; **Ctrl+R** also applies them. Open **Settings** with **Ctrl+A** or Options → Settings. Choose a theme preset or section, then click a color name or swatch and pick a Pastel, Vivid, or Neutral tile, or enter an exact hex value. Valid changes preview immediately; Save persists only non-default overrides, Reset color restores the selected color, Reset defaults restores all colors, and Cancel or Escape discards the draft. Invalid values disable Save, and save failures leave the draft open.

The one-row toolbar inside the bottom of the Commands box has an Options icon, compact command input, and submit arrow. Options opens Manage, Animation, Recent, Settings, Top, and History. There is no Run button: single-click selects; double-click or Enter launches. Ctrl+A opens Settings and Ctrl+S opens History. Command and preview panels remain borderless and transparent. Regular dialogs use transparent surfaces without dimming; the Animation modal alone uses the theme background to completely cover the deck. Theme colors do not alter shell output or animation artwork.


Theme definitions and reusable UI building blocks live under [`command_deck/interface/`](command_deck/interface/), including supported color keys, defaults, action rows, form controls, styles, and Textual composition. The palette covers command-preview colors, UI borders, buttons, and selection/focus colors, with legacy dialog color fields retained for compatibility/default palettes. It does not control background fills for the transparent modal, dimmer, toast, or select-popup surfaces. UI sizes and spacing remain code-controlled rather than configurable through the color table. tmux session and pane behavior belongs under [`command_deck/shell/`](command_deck/shell/), not Textual layout.

## Appearance and runtime stack

The Settings page provides theme presets, color editing, live previews, workspace proportions, animation rotation, and panel padding. Invalid colors disable Save; Cancel restores the previous settings. Dialogs automatically zoom the command pane in the owned tmux workspace, restoring the split on close. See the [Appearance editor guide](docs/configuration.md#appearance-editor).

- **Textual** owns the top pane's widgets, layout, focus, keyboard/mouse events, and modal settings. **Rich** renders descriptions, styled text, and shell syntax highlighting.
- **tmux** owns the dedicated session and two panes. The bottom pane is a regular `$SHELL -i`; shell history, completion, input, and interactive programs do not pass through Textual.
- Python's **tomllib** reads configuration; **tomli-w** writes TOML. Commands and theme settings live beside the source code.
- **MkDocs** builds the managed loopback help site, separate from the terminal UI.
- Appearance settings customize Textual colors, not shell behavior, pane geometry, or terminal font sizes. Use tmux to switch and resize panes, and the host terminal's settings to change fonts.

## Runtime behavior and controls

- Browse command names grouped beneath unnumbered category headings; long names truncate to the available width. Focus a category and press Enter to expand/collapse it, or select a command and double-click or press Enter to launch it. Configuration messages appear as temporary in-app toasts rather than a status row; Delete Category uses the selected command's category (remove empty categories through TOML settings).
- Selecting a command shows its title, a muted description, an optional abbreviated starting path, enabled confirmation/status-popup options, and a syntax-highlighted shell-command preview. Hover over the title or preview for the full title or starting path. Long descriptions and scripts scroll within the details box; selecting another command resets the details to the top.
- Double-click a row or press Enter to deliver a foreground command at a clean bottom-shell prompt. Single-line commands run directly; multiline scripts run through `$SHELL` using a private script file. Inspect that pane for completion and errors; no launcher status-check wrapper is added. Background commands instead use the fixed success/failure notification protocol.
- Numeric command codes, code-based multi-launch/preview, and saved-code recall are removed. In the printed fallback, choose **Run** or **Preview**, then enter the exact category and command names. Existing saved-code history files are no longer read or written.
- `Ctrl+R`: refresh; `Ctrl+T`: top commands; `Ctrl+S`: save/open history; `Ctrl+A`: Appearance; `Ctrl+Q`: quit. Create commands through **Manage**; the existing `Ctrl+N` binding remains available. The bottom footer is removed without disabling keyboard shortcuts. Config provides reload; Top and History also have buttons.
- **Launch Docs** opens local documentation; it uses the existing primary/button/focus theme colors.
- **Recent** opens the last 10 saved shell-history commands, newest first, with **Copy** and **Paste** beside each entry. Copy uses the clipboard; Paste closes the popup, inserts into the bottom shell pane, and selects it without Enter. Keep the prompt clean and review before executing. Control characters and newlines are refused for Recent Paste; multiline saved-script support does not apply here. Use Copy to inspect them. Shells may not write current-session history until exit, so the popup only shows entries already saved to the history file.
- Click the starting path in the description card to copy its full, unabbreviated value. Click the highlighted command to copy the saved commands joined with `&&`, without the starting-path `cd`. The clickable text keeps its original appearance, including on hover. Copy confirmations disappear automatically, unlike persistent command-run notifications. Clipboard failures show an error; dragging to select text and `Ctrl+C` still work.
- Drag across visible text and press `Ctrl+C` to copy; on macOS the app uses local `pbcopy`.
- The generated popular-command category comes from local shell history and is read-only.
- New/Edit uses compact one-line controls and gives remaining dialog height to the shell-command editor.
- **Animation** opens local GIF/APNG playback in a full-deck modal. Close it with **Close · Escape** or Escape to return to commands. No animation runs in the main layout or a separate tmux pane. Assets load on opening, so reopen the modal after adding artwork. See [Animation viewer](docs/configuration.md#animation-viewer).

- Switch to the bottom pane using tmux's prefix then Down; return with the prefix then Up. Shell input, history, Tab completion, and Ctrl+C remain normal shell behavior. Textual's refresh/history/quit shortcuts apply in the top pane, not the bottom shell.
- Textual uses the host terminal's character grid; widgets cannot use independent font sizes. Change the host terminal font size to scale text.

Only save shell commands you trust. Starting paths and commands are evaluated by the user’s shell; paths are quoted, while command contents are intentionally executable shell code.
# command-deck

Panel spacing is configurable in **Ctrl+A → Settings section → Panel padding**. Horizontal and vertical padding can be adjusted independently for the command list and description panel with live preview, Save/Cancel, and Reset padding. Saved values live in `[__layout__]` and are preserved when commands or colors are edited. The tmux split is unchanged.

### Compact options and command import

The one-row toolbar inside the bottom of the Commands box contains a left-aligned **☰ Options** button, a compact single-line command input, and a **→** submit button. Options opens the former toolbar actions (Manage, Animation, Recent, Settings, Top, and History). Paste a shell command and click the arrow or press Enter to open New Command with the shell text prefilled and normal option defaults. Finish the title, category, description, starting path, and run options, then Save. Import never executes the pasted command. Cancel leaves the input available to retry. Blank input is rejected; use the editor for multiline scripts.

### System stats and panel layout

The upper workspace has two sections (40% Commands, 60% Description): **Commands** and **Description**. Basic computer stats appear in Description only on startup, until the first command preview replaces them. Category navigation and Refresh do not restore stats after that. Startup computer stats run local Fastfetch once in a background worker with a 10-second timeout, showing OS, host, kernel, uptime, CPU usage, memory, and disks without a logo or user configuration. Missing Fastfetch or collection failures appear inside Description; on macOS install it with `brew install fastfetch`. Nothing is installed automatically.

The one-row command-import toolbar sits flush at the bottom with transparent input and zero input/toolbar padding or margin. The legacy `workspace_browser_percent` setting remains accepted but is retained for compatibility with the default 40/60 split. Panel-content padding settings remain available.

### Settings navigation and dark themes

Open **Options → Settings** or **Ctrl+A**. The Settings section selector groups **Appearance**, **Workspace**, **Panel padding**, **Preview Sections**, and **Tools**, followed by advanced color groups. **Docs** and **Config** are only in **Settings → Tools**, not Options or Manage. Docs opens the local guide without discarding the draft. Config closes Settings and discards unsaved previews before opening Open Config File / Reload Config; save first to keep your changes. **New Category** remains in **Manage**, with no separate Category shortcut in Options.

**Midnight**, **Ocean**, **Slate**, and **High contrast** replace the complete draft palette with cohesive cool dark backgrounds, readable text, selection/hover highlights, borders, and action accents. Transparent deck, dialog, and popup surfaces remain transparent; theme backgrounds still apply where intended, such as the Animation viewer. Save commits the draft colors, workspace spacing, and preview-section order together; Cancel/Escape restores them. Reset defaults affects colors only.

The command-import row has no added margin or padding and sits at the UI pane’s bottom edge. tmux retains one mandatory blank separator row above the execution shell.

The command paste input and its Options/submit buttons sit inside the bottom of the Commands box. Description extends to the bottom of the UI beside it, without a separate full-width toolbar row.
