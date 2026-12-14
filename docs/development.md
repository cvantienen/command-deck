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
/Users/bidoof/Documents/Development/HelperScripts/command_deck/.venv/bin/python /Users/bidoof/Documents/Development/HelperScripts/command_deck/command_deck.py
```

Adjust these paths for your checkout. Activation is unnecessary: the launcher uses the existing interpreter. Runtime dependencies are Rich, Textual, tomli-w, MkDocs, and Pillow; pyte and PyInstaller are no longer required. There is no app packaging or installation step.

A TTY launch creates a dedicated, uniquely named tmux session. Separate Textual processes run command browser and combined description/code preview boxes side-by-side in one UI pane. The Animation button opens a full-deck modal; no animation process runs until it is opened. A regular `$SHELL -i` spans the bottom (70% by default), starting in the caller's working directory. There is no fixed 100-column × 30-row launch restriction. Small windows reserve four rows for the UI when possible and at least one for the shell; tmux still requires enough space for two panes and its separator. An existing tmux client switches to the dedicated session; a launch outside tmux attaches. Non-TTY launches retain the printed browsing fallback.

Settings come from source-adjacent `command_lists.toml`, regardless of the caller's directory. Previous installed applications, user configuration, and assets are left untouched. Copy desired settings into the source TOML manually; they are not automatically imported from an old installation.

## Source package layout

Application code lives under the `command_deck/` Python package: `core/` contains core configuration and command logic, `interface/` contains the UI, `shell/` contains tmux and execution integration, and `docs/` contains documentation-serving code. The package's `command_deck/docs/` directory is distinct from the root `docs/` guide sources.

`interface/sections.py` groups the command list, description/code preview, and action bar components. `interface/widgets.py` contains shared dialog helpers and the terminal-background filter. `tui.py` composes the sections; the browser, action, and execution mixins handle their behavior. The animation renderer and responsibility-specific dialog implementations remain separate. The command and preview boxes now share one UI process, allowing the action row to span both boxes. `interface/panes.py` retains the legacy preview implementation but normal startup no longer launches it. The browser publishes selection, theme, and layout through atomic mode-0600 JSON snapshots in a private temporary workspace directory (`shell/workspace.py`); no network or external service is involved. The browser owns docs, execution, settings, and shutdown. Workspace state is removed before tmux terminates the session.

`command_deck/__main__.py` provides the package entry point. From the project root, you can also launch with `.venv/bin/python -m command_deck`. Root `command_deck.py` is the source launcher and supports the absolute-path command above from any directory. The package directory and launcher intentionally share a name; Python resolves the package for imports and module launches. Former top-level implementation modules have moved or been removed; use package paths for development. No macOS app build scripts or packaging files are part of this workflow.

## Development checks

Install the existing development requirements with `.venv/bin/python -m pip install -r requirements-build.txt`. Run the full regression suite with `.venv/bin/python -m unittest discover -s tests`, and check formatting with `.venv/bin/python -m black --check command_deck tests command_deck.py`.

Execution behavior lives in `command_deck/interface/tui_execution.py`; tests that replace command launch or shell paste functions must patch that module's `launch_in_terminal` or `paste_into_shell` imports, not the app module. `command_deck/interface/dialogs.py` is a compatibility export surface for the dialog components; its re-exports are intentional.

The animation viewer uses colored Unicode half-blocks, not terminal-native images. Headless tests exercise the same rendering and playback path as the terminal UI. See [Animation viewer](configuration.md#animation-viewer) for sizing and terminal color requirements.

## Pane controls and shutdown

With tmux's default prefix, press **Ctrl+B**, then **Up** or **Down** to switch panes. Press the prefix, then **:** and enter `resize-pane -U 5` or `resize-pane -D 5` to move the active pane's boundary. Command Deck hides pane borders and titles and enables mouse selection/resizing only in its dedicated session; global tmux configuration is unchanged. The split retains a blank separator row required by tmux. Customized prefixes and bindings may differ. Dialogs automatically zoom the command pane while open and restore the split on close. Ctrl+Q in preview focuses the command pane instead of shutting it down.

**Ctrl+Q in the command browser pane** quits Command Deck and kills only its dedicated owned session, including the bottom shell and its jobs. Other tmux sessions are not killed. **Ctrl+B, then D** detaches and leaves the dedicated session running; reattach using tmux's session selection. Detaching is not shutdown and does not stop the documentation server or background commands.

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

Use the UI's copy controls rather than relying on mouse selection. Expand the terminal or resize the tmux panes if controls are cramped. Settings and editor dialogs automatically zoom the command pane while open. If you manually zoomed it first, Command Deck leaves that zoom unchanged. The two upper panes share about 60% of the initial height; workspace settings control this proportion. Your tmux configuration may override these default bindings. Textual uses the host terminal's character grid and font, so widgets cannot have independent font sizes. Bottom-shell history, completion, input, and interactive programs are handled by the real shell and tmux, not Textual.

## Security and process boundaries

Save only shell code you trust. Starting paths are quoted; command contents are intentionally executable. Variable values are quoted arguments, not shell fragments, and are stored as plain text: do not enter secrets.

The docs server binds only to IPv4 loopback and serves generated documentation. It does not serve your source tree or settings, request elevation, adjust firewall settings, or change other applications' ports. Other local processes can access loopback, so documentation should not contain secrets.

Normal shutdown closes the owned docs server, releases its port, cleans up its generated files, and terminates owned background command processes. Quitting from the top pane also kills the dedicated tmux session, bottom shell, and its jobs; unrelated sessions remain untouched. Detaching leaves these resources running. Notifications belong to the top Textual UI, not the operating system.
