# Source setup and troubleshooting

## Run from source

Command Deck requires tmux and a Python project environment. On macOS, install tmux with:

```sh
brew install tmux
```

From the Command Deck directory, set up the environment:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then launch from any working directory using absolute paths:

```sh
/Users/bidoof/Documents/Development/HelperScripts/command_deck/.venv/bin/python /Users/bidoof/Documents/Development/HelperScripts/command_deck/command_hub.py
```

Adjust these paths for your checkout. Activation is unnecessary: the launcher uses the existing interpreter. Runtime dependencies are Rich, Textual, tomli-w, MkDocs, and Pillow; pyte and PyInstaller are no longer required. There is no app packaging or installation step.

A TTY launch creates a dedicated, uniquely named tmux session. Its top pane runs Textual (40% of the initial height); its bottom pane runs a regular `$SHELL -i` (60%), starting in the caller's working directory. An existing tmux client switches to the dedicated session; a launch outside tmux attaches. Non-TTY launches retain the printed browsing fallback.

Settings come from source-adjacent `command_lists.toml`, regardless of the caller's directory. Previous installed applications, user configuration, and assets are left untouched. Copy desired settings into the source TOML manually; they are not automatically imported from an old installation.

## Source package layout

Application code lives under the `command_deck/` Python package: `core/` contains core configuration and command logic, `interface/` contains the UI, `shell/` contains tmux and execution integration, and `docs/` contains documentation-serving code. The package's `command_deck/docs/` directory is distinct from the root `docs/` guide sources.

`interface/sections.py` groups the banner, command list, description/code preview, and action bar components. `interface/widgets.py` contains shared dialog helpers and the terminal-background filter. `tui.py` composes the sections; the browser, action, and execution mixins handle their behavior. The animation renderer and responsibility-specific dialog implementations remain separate. These sections are widgets in one Textual process, not separate tmux panes.

`command_deck/__main__.py` provides the package entry point. From the project root, you can also launch with `.venv/bin/python -m command_deck`. Root `command_hub.py` remains the compatibility launcher and supports the absolute-path command above from any directory. Former top-level implementation modules have moved or been removed; use package paths for development. No macOS app build scripts or packaging files are part of this workflow.

## Development checks

Install the existing development requirements with `.venv/bin/python -m pip install -r requirements-build.txt`. Run the full regression suite with `.venv/bin/python -m unittest discover -s tests`, and check formatting with `.venv/bin/python -m black --check command_deck tests command_hub.py`.

Execution behavior lives in `command_deck/interface/tui_execution.py`; tests that replace command launch or shell paste functions must patch that module's `launch_in_terminal` or `paste_into_shell` imports, not the app module. `command_deck/interface/dialogs.py` is a compatibility export surface for the dialog components; its re-exports are intentional.

The banner uses colored Unicode half-blocks, not terminal-native images. Headless tests exercise the same rendering and playback path as the terminal UI. See [Animated banner](configuration.md#animated-banner) for sizing and terminal color requirements.

## Separate animation window

Open two actual iTerm2 windows with different profiles/font sizes. From the project directory, run the command workspace in the first:

```sh
.venv/bin/python -m command_deck --no-banner
```

Run animation-only playback in the second:

```sh
.venv/bin/python -m command_deck --banner-only
```

The banner-only mode uses the terminal grid up to 160 columns × 60 rows, centered in larger windows, without the main banner's 8–20-row limit, and does not create, attach to, or shut down a tmux workspace. A smaller terminal font and more rows/columns give the Unicode renderer more detail. Original animation assets are unchanged; proportional cover sizing may crop edges. Press **Q** or **Ctrl+Q** to close only the animation app. The two apps rotate assets and shut down independently; no synchronization or automatic window creation is involved. Default launches still display the banner in the command UI.

If AeroSpace is installed, move each focused window to the same workspace with `aerospace move-node-to-workspace 5`, switch with `aerospace workspace 5`, then use `aerospace layout tiles horizontal` and `aerospace balance-sizes`. These commands affect the focused windows/workspace; choose the intended windows before running them. AeroSpace controls placement, iTerm2 profiles control font sizes, and tmux remains responsible for the command workspace's execution shell.

## Pane controls and shutdown

With tmux's default prefix, press **Ctrl+B**, then **Up** or **Down** to switch panes. Press the prefix, then **:** and enter `resize-pane -U 5` or `resize-pane -D 5` to move the active pane's boundary. Command Deck does not overwrite your tmux configuration, so customized prefixes and bindings may differ.

**Ctrl+Q in the top pane** quits Command Deck and kills only its dedicated owned session, including the bottom shell and its jobs. Other tmux sessions are not killed. **Ctrl+B, then D** detaches and leaves the dedicated session running; reattach using tmux's session selection. Detaching is not shutdown and does not stop the documentation server or background commands.

## Troubleshooting

### tmux or Python dependencies are missing

Install tmux as above and install `requirements.txt` using the same `.venv/bin/python` used to launch. Run from an interactive terminal to obtain the two-pane workspace. Use absolute interpreter and script paths when launching outside the project directory.

### A saved command cannot be sent

Single-line foreground commands are pasted literally through a tmux buffer into the bottom pane, followed by Enter, and run in the persistent interactive shell. Literal multiline saved scripts are written to a private mode-0600 `NamedTemporaryFile` with a `.sh` suffix, then executed using `$SHELL` and the quoted script path in the bottom pane. They run in a subprocess, so `cd` and `export` inside them do not persist in the interactive shell. Script files are cleaned up when the UI/session ends.

The guard rejects a dead pane, copy mode, or a non-shell foreground process. Foreground-shell validation is a heuristic, not reliable prompt detection. Return to a clean shell prompt before delivery: do not leave partially typed text there. Delivery is not completion tracking; inspect the shell output yourself.

A selection allows multiple background commands but at most one foreground command (`status_popup = false`), and that command must be last. Background work completes before foreground delivery. If a selection is rejected, remove extra foreground commands or move the sole foreground command to the end.

Recent → Paste only inserts text and selects the shell pane; it does not send Enter. It still rejects control characters and newlines; multiline saved-script support does not apply to Recent Paste. Keep the prompt clean and review input before executing it. Use `status_popup = true` only for noninteractive work that implements the success-marker protocol described in [Configuration](configuration.md#command-format).

### Documentation address changes

The OS assigns an available port when the app binds to `127.0.0.1`; there is no fixed documentation port. Each app instance reserves its own listener before building and generates canonical page URLs using that bound address. Use Launch Docs instead of bookmarking an old local URL. An occupied port does not require stopping another process or changing configuration. If startup fails for another reason, click Launch Docs to retry. Command Deck never stops an unrelated listener.

### Docs are unavailable or stale

Install the declared requirements in the project environment. Documentation is rebuilt when its server starts, not continuously watched; restart Command Deck to reflect source documentation edits. The running app uses MkDocs' build API and a managed local HTTP server, rather than an unmanaged `mkdocs serve` subprocess.

### Clipboard or layout problems

Use the UI's copy controls rather than relying on mouse selection. Expand the terminal or resize the tmux panes if controls are cramped. For Appearance and editor dialogs, select the top pane and use tmux's default **Ctrl+B, then Z** to zoom it; repeat to unzoom. The top pane starts at about 40% of the window height, so short windows leave little dialog space. The top UI compacts its banner below 20 rows, but dialogs still need more room. Your tmux configuration may override these default bindings. Textual uses the host terminal's character grid and font, so widgets cannot have independent font sizes. Bottom-shell history, completion, input, and interactive programs are handled by the real shell and tmux, not Textual.

## Security and process boundaries

Save only shell code you trust. Starting paths are quoted; command contents are intentionally executable. Variable values are quoted arguments, not shell fragments, and are stored as plain text: do not enter secrets.

The docs server binds only to IPv4 loopback and serves generated documentation. It does not serve your source tree or settings, request elevation, adjust firewall settings, or change other applications' ports. Other local processes can access loopback, so documentation should not contain secrets.

Normal shutdown closes the owned docs server, releases its port, cleans up its generated files, and terminates owned background command processes. Quitting from the top pane also kills the dedicated tmux session, bottom shell, and its jobs; unrelated sessions remain untouched. Detaching leaves these resources running. Notifications belong to the top Textual UI, not the operating system.
