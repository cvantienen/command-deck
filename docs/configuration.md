# Configuration and themes

## Where settings live

Settings live in root `command_lists.toml`, beside the source launcher `command_deck.py`, regardless of the caller's working directory. Application code now lives under `command_deck/{core,interface,shell,docs}`, with `command_deck/__main__.py` providing the package entry point; the package move does not relocate the configuration into a subpackage. Command Deck is source-only. Previous installed applications, user configuration, and assets are left untouched; manually copy desired settings into the source TOML if migrating. Choose **Settings → Tools → Config → Open Config File** to open the active configuration in your default text editor; it contains command definitions and `[__theme__]` and `[__layout__]` settings. Save your edits, then choose **Settings → Tools → Config → Reload Config** or press Ctrl+R. Invalid settings retain the last valid UI and show an error. Saving from Manage preserves theme overrides and refuses to overwrite a configuration that changed while its editor was open.

## Command format

```toml
[Development."My command"]
description = "Start a local development task."
starting_path = "/path/to/project"
commands = ["python3 app.py", "echo finished"]
confirm_before_run = true
```

Descriptions and starting paths are text. Paths must be a single line. Commands are shell code: save and run only commands you trust. Paths are quoted, but command contents are intentionally executable. Saved command entries are joined with `&&`; a configured starting path is prepended as a shell-quoted `cd -- '<path>' &&`. A blank path preserves the bottom shell's current directory for normal commands. Relative paths resolve from that shell's current directory.

Foreground commands (`status_popup = false`, the default) use the bottom shell pane. Single-line commands are pasted literally via a tmux buffer, then Enter is sent; `cd` and `export` changes persist in the interactive shell. Literal multiline saved scripts are also supported. They are written to a private mode-0600 `NamedTemporaryFile` with a `.sh` suffix and executed in the bottom pane using `$SHELL` and the quoted script path. Because this runs a subprocess, `cd` and `export` inside a multiline script do **not** persist in the interactive shell. Script files are cleaned up when the UI/session ends.

Delivery is rejected when the pane is dead, in copy mode, or has a non-shell foreground process. Foreground-shell validation is a heuristic, not reliable prompt detection. You must keep the shell at a clean prompt without partially typed input before delivery. Command Deck does not track foreground command completion; read the bottom pane's output and errors.

A selection may contain multiple background commands (`status_popup = true`), but at most **one foreground command**, which must be **last**. Preceding background work completes before that command is delivered. Multiple foreground commands or a foreground command followed by another selected command are rejected. This restriction applies to selected saved commands, not the entries within one command's `commands` array.

Recent → Paste remains insertion-only: it selects the bottom pane without sending Enter and rejects control characters and newlines. Keep the prompt clean and review before executing; multiline saved-script support does not apply to Recent Paste.

Set `confirm_before_run = true` on an individual command to show a confirmation dialog with the rendered command and Run/Cancel options. It defaults to false. Each enabled command in a multi-selection is confirmed separately; cancelling aborts the entire selection before any of its commands launch.

Set `status_popup = true` for the noninteractive background runner, with progress and result notifications in the animation pane's bottom-right corner. It does not paste into the shell pane. Its configured starting path is applied once through a shell `cd`; relative paths resolve from the app's working directory. Success requires an exact standalone `COMMAND_DECK_SUCCESS` output line **and** exit status 0. An exact standalone `COMMAND_DECK_FAIL` line, a nonzero exit, or a missing success marker reports failure; the failure marker takes precedence if both appear. Custom success phrases and automatic success dismissal are not part of this protocol.

```sh
if perform_work; then
    printf '\nCOMMAND_DECK_SUCCESS\n'
else
    printf '\nCOMMAND_DECK_FAIL\n' >&2
    exit 1
fi
```

Running notifications show the latest three output lines. Command-run notifications remain until dismissed; click the body to dismiss or **View output** to inspect the larger live-output window. Closing that window does not stop execution; an opened window remains available after completion until closed. Output is rendered literally, not as markup, and retains the latest 1 MiB. Markers are checked even when earlier output is discarded. Flush script output for live updates (for example, `python -u`). Commands needing input belong in the regular bottom shell, not the background runner. Quitting terminates owned background processes and the dedicated tmux session, including the bottom shell and its jobs; detaching leaves them running.

The non-TTY printed fallback remains available for browsing. Obsolete launch settings are removed when older configurations load.

A legacy adjacent JSON file can be migrated when no TOML file exists. TOML becomes authoritative after migration.

## Reusable command variables

Use standalone, **unquoted** `{{name}}` placeholders for changing arguments and define their fields under the command's `variables` table:

```toml
[Development."Deploy"]
commands = ["./deploy.sh {{host}}"]

[Development."Deploy".variables.host]
label = "Target host"
default = "localhost"
```

Names start with a letter or underscore and contain only letters, digits, or underscores. Values are shell-quoted as individual arguments: do not place placeholders inside quotes, `sh -c` strings, or concatenated arguments. Variables are inputs, not executable shell fragments; scripts must not evaluate them as code.

After any launch confirmation, the input popup preloads the remembered `value`, or the `default` on first use. Continue saves values before launching; Cancel/Escape neither saves nor runs. Empty or multiline values are rejected, and save failures prevent launch. Submitted values remain available even after a command fails. They are plain text in the TOML file: **never use variables for passwords or secrets**. The printed fallback also prompts for variables; Enter reuses the displayed value.

Manage → New/Edit includes a Variables TOML editor. Enter field tables such as `[host]`, with `label` and `default`, and add matching placeholders to the command. Existing remembered values survive command edits.

## Theme overrides

Put a reserved `[__theme__]` table in the same TOML file:

```toml
[__theme__]
background = "#000000"
text = "#e4e4e4"
primary = "#96cbd6"
browser_border = "#96cbd6"
preview_border = "#c6a0d8"
status_text = "#b59a48"
edit_button = "#acb7df"
new_button = "#9acfc6"
category_button = "#9cc2df"
button_focus_background = "#26313a"
small_dialog_background = "#16130e"
```

Use six-digit `#RRGGBB` colors. Unknown keys and invalid values are rejected. Omitted keys use defaults; removing the theme table restores defaults. Theme changes live-reload within about one second and are preserved by command editing.

### Appearance editor

The app background, browser, preview, text fields, select controls, modal panel surfaces, select popups, and the toast rack/holder/toast surfaces are transparent so the host terminal background can show through. Toast text and borders use configured accents; dialogs have borders and remain legible through your foreground colors. Terminal opacity/transparency is configured separately in the host terminal profile and is not managed by Textual. Appearance settings provide a sample and contrast warning for popup foreground/surface color combinations; chosen color values are preserved exactly and never auto-corrected.

Settings and command editors temporarily zoom the browser pane automatically, restoring the split view when closed. An existing manual zoom is preserved. The top panes receive about 30% of the initial height, adjustable under Settings → Workspace. Compact controls are used in smaller windows so color swatches and actions remain reachable.

Open **Settings** with **Ctrl+A** or Options → Settings. Choose a **Theme preset** or a **Settings section** (Appearance, Workspace, Panel padding, Preview Sections, Tools, or advanced color groups); section guidance explains which controls those colors affect. Wide windows place the scrollable color list beside the palette picker and preview. Below 100 terminal columns, the editor stacks beneath the list, keeping Save and Cancel visible at standard 70×24 and 80×24 sizes. A visible scrollbar indicates additional colors.

Click a color name or its swatch, then choose a color tile from the **Pastel**, **Vivid**, or **Neutral** palette. Changing this palette only changes the available tiles, not your theme; choosing a tile updates only the selected color. The matching tile shows a checkmark. Tiles support keyboard focus with Tab and activation with Enter. For a custom color, enter a six-digit `#RRGGBB` value beside the list swatch or in the picker’s hex field. Tooltips show each tile’s exact color. Theme presets replace the entire draft theme; **Reset color** restores only the selected color, and **Reset defaults** restores all colors.

Valid changes preview immediately. The unsaved-change indicator distinguishes a preview from saved configuration. Invalid hex values show an inline error and disable Save until corrected; the last valid preview stays active. **Save** persists only non-default overrides in `[__theme__]`. A save failure keeps the draft open for retry. **Cancel** or **Escape** restores the palette from when the editor opened. Commands are not changed; command editing remains under Manage.

Description and help text use terminal character cells, not browser fonts. Their font cannot be reduced independently. Appearance help is kept compact with short, muted instructions; to reduce all text, change the host terminal profile's font size.

App notifications appear in the browser's bottom-right corner, above the action buttons. Preview errors are forwarded to the browser. **View output** opens the command output dialog. Notifications never reserve layout space and are not operating-system desktop notifications.

Copy and Launch Docs use `primary`; Manage/Edit uses `edit_button`; Recent uses `history_button`. Copy, main actions, and recent-command buttons use `button_focus_background` and `selection_text` on hover/focus. New/category/destructive menu choices use their existing new/category/error colors. Focused buttons retain their focus palette, but popup surfaces are transparent: modal panels (`#dialog`, `#small-dialog`, `#settings-dialog`, `#recent-dialog`, `#status-dialog`, and `#variables-dialog`), Screen/ModalScreen dimmers, the toast rack, toast holders and toasts, and select popups do not use configurable background fills. Command-preview colors remain configurable; dialog color fields remain accepted for compatibility/default palettes but do not recolor these transparent surfaces. Theme definitions and the full key list live in the source package's `command_deck/interface/` directory.

The main action row, its idle buttons, Copy row, and config-status line use transparent backgrounds. Legacy `banner_background`, `main_actions_background`, `utility_actions_background`, `actions_background`, `shortcut_background`, `shortcut_focus_background`, and `status_background` keys remain accepted for configuration compatibility but no longer shade these controls. `toolbar_background` remains the Textual theme's panel color, not a removed filter toolbar. `status_text` remains accepted for compatibility; the removed status line no longer uses it. The legacy shortcut color keys are accepted only for TOML compatibility and do not restore the removed command-code input.

Legacy terminal color keys remain accepted for compatibility but no longer affect the removed embedded shell or the regular tmux shell pane. The Appearance editor has no Mini-terminal section; legacy keys are compatibility settings. `terminal_focus_border` still controls focused Textual UI borders.

Theme colors affect the Textual UI, not the browser documentation, printed fallback, bottom shell's ANSI output, or animation artwork. Configure fonts in the host terminal and pane controls in tmux; existing tmux configuration is not overwritten.

Popup menus retain full text opacity and transparent terminal-background surfaces. The blue overlay and base-screen dimming are removed so menu text stays readable, including nested dialogs. Terminal character cells do not support true graphical blur.

### Animation viewer

Click **Animation** to open local GIF/APNG playback in a modal covering Command Deck. **Close · Escape** or Escape returns to the command list and stops playback, releases frame caches, and restores the tmux split if the browser was automatically zoomed. There is no embedded banner or dedicated animation pane. The modal uses the theme's `background` color to hide the underlying deck; other dialogs remain transparent.

Place GIF files (or APNG files with `.apng` or `.png` extensions) in `assets/animations/` beside the source launcher. Use artwork you own or have permission to reuse. The library is discovered each time the modal opens; reopen it after adding assets. No downloads or external services are used. The viewer stays blank while assets load or when no supported valid file is available.

The renderer uses true-color Unicode half-blocks (`▀` and `▄`), not native image protocols. Artwork is prepared at a fixed width of at most 160 terminal columns with Lanczos downsampling, preserving aspect ratio and never enlarging smaller sources. Resizing changes the centered viewport, not prepared image scale; smaller viewports crop the scene and larger ones add background space. Each cell displays two vertical samples, assuming terminal cells approximately twice as tall as they are wide. Host font size and truecolor support determine perceived size and color quality.

**Settings → Workspace** controls rotation (5–600 seconds), shell height (20–70%), ; the upper panels always have equal width. Rotation applies when the viewer opens. `banner_height` and `animation_columns` remain accepted in TOML for compatibility but no longer affect layout. Frame playback slows when preparation is expensive to avoid flooding the UI.

Original files and decoded frames remain unchanged. No GIF conversion, native image transfer, or terminal-side animation is used. Frames retain their source durations with a 50 ms minimum and loop regardless of the file's loop setting. Separate APNG default still previews are excluded from playback. A different valid asset is selected at the configured rotation interval (60 seconds by default). Resizing rebuilds the terminal-sized render cache but reuses fixed-scale prepared images without resampling. At most four rendered frames and four prepared images are cached; prepared images are released on eviction, asset replacement, and shutdown. Files are limited to 240 frames, 24 million source pixels per frame, and 192 MiB estimated decoded image data. Invalid or oversized files are skipped. These are animated images, not MP4/WebM video. Fully transparent pixels show the terminal background; partially transparent pixels use a half-opacity threshold. Truecolor availability depends on the terminal/tmux configuration.

Restart Command Deck after changing the renderer. Old native image placements can remain in an already-running terminal until that session is closed; start a fresh terminal tab if needed. The reusable loader and Textual widget live in `command_deck/interface/animation_widget.py`.

Options contains command and history actions. Docs and Config are available only in Settings → Tools; Preview Sections is also in Settings. New Category remains under Manage. The toolbar inside the bottom of the Commands box stays one row tall; the command input shrinks at narrow widths. Tab/Shift+Tab and mouse activation continue to work. Category headings have no leading marker; command entries beneath them use a leading dash. Click a category heading or press Enter to expand or collapse it.

### Panel padding

Open Settings with **Ctrl+A**, then choose **Panel padding** under **Settings section**. Adjust horizontal (0–3 terminal columns) and vertical (0–1 terminal rows) padding independently for the command list and description panel. Changes preview immediately on the main UI. **Save** persists spacing with the theme; **Cancel** or **Escape** restores the spacing from when Appearance opened. **Reset padding** restores the original padding defaults without changing colors. Theme presets and Reset defaults affect colors, not padding.

Padding is stored in a reserved `[__layout__]` table beside `[__theme__]`:

```toml
[__layout__]
animation_columns = 32
animation_rotation_seconds = 60
workspace_shell_percent = 70
workspace_browser_percent = 50
banner_height = 16
browser_padding_x = 2
browser_padding_y = 0
preview_padding_x = 1
preview_padding_y = 1
preview_widgets = ["command", "description"]
```

Use **Settings → Preview Sections** to add, remove, or reorder Description and Command. Disabled buttons indicate unavailable moves or already-enabled sections. Changes preview immediately without writing the file; Save persists them, Cancel/Escape restores the opening order, and Reset sections restores the default. Removing both sections hides their content without resizing the preview area. The area keeps its size as the cards compact and wrap to fit the terminal. Command and Description sections retain their labels but have no inner outlines; the command list remains borderless and the preview has a rounded box using `preview_border`; tmux pane borders and titles remain hidden. Editor dialogs retain their own borders. The `preview_widgets` list stores enabled widget IDs in display order; the default is `["description", "command"]`, and an empty list hides both cards. Omitted padding keys use defaults. Invalid widget IDs, duplicates, unknown padding keys, and noninteger or out-of-range padding are rejected. Command and theme saves preserve widget order and spacing. Padding uses character cells, not pixels, and does not change the tmux pane split; use smaller padding or zoom the top pane in short windows.


The preview shows Description above Command by default; saved `preview_widgets` order can still be customized. The starting path appears once: a separate clickable Path line is omitted when the same full path already occurs in the visible description or saved command. Saved shell command text is never changed.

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
