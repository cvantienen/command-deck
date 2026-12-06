# Configuration and themes

## Where settings live

Settings live in root `command_lists.toml`, beside the source launcher `command_deck.py`, regardless of the caller's working directory. Application code now lives under `command_deck/{core,interface,shell,docs}`, with `command_deck/__main__.py` providing the package entry point; the package move does not relocate the configuration into a subpackage. Command Deck is source-only. Previous installed applications, user configuration, and assets are left untouched; manually copy desired settings into the source TOML if migrating. Choose **Config → Open Config File** to open the active configuration in your default text editor; it contains command definitions and `[__theme__]` and `[__layout__]` settings. Save your edits, then choose **Config → Reload Config** or press Ctrl+R. Invalid settings retain the last valid UI and show an error. Saving from Manage preserves theme overrides and refuses to overwrite a configuration that changed while its editor was open.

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

Settings and command editors temporarily zoom the browser pane automatically, restoring the split view when closed. An existing manual zoom is preserved. The top panes receive about 60% of the initial height, adjustable under Settings → Workspace. Compact controls are used in smaller windows so color swatches and actions remain reachable.

Open **Appearance** with **Ctrl+A**. Choose a **Theme preset** or a **Customize section**; section guidance explains which controls those colors affect. Wide windows place the scrollable color list beside the palette picker and preview. Below 100 terminal columns, the editor stacks beneath the list, keeping Save and Cancel visible at standard 70×24 and 80×24 sizes. A visible scrollbar indicates additional colors.

Click a color name or its swatch, then choose a color tile from the **Pastel**, **Vivid**, or **Neutral** palette. Changing this palette only changes the available tiles, not your theme; choosing a tile updates only the selected color. The matching tile shows a checkmark. Tiles support keyboard focus with Tab and activation with Enter. For a custom color, enter a six-digit `#RRGGBB` value beside the list swatch or in the picker’s hex field. Tooltips show each tile’s exact color. Theme presets replace the entire draft theme; **Reset color** restores only the selected color, and **Reset defaults** restores all colors.

Valid changes preview immediately. The unsaved-change indicator distinguishes a preview from saved configuration. Invalid hex values show an inline error and disable Save until corrected; the last valid preview stays active. **Save** persists only non-default overrides in `[__theme__]`. A save failure keeps the draft open for retry. **Cancel** or **Escape** restores the palette from when the editor opened. Commands are not changed; command editing remains under Manage.

Description and help text use terminal character cells, not browser fonts. Their font cannot be reduced independently. Appearance help is kept compact with short, muted instructions; to reduce all text, change the host terminal profile's font size.

All app notifications appear in the bottom-right of the animation viewport, not as operating-system desktop notifications or over the command list. In the tmux workspace, browser and preview notifications are forwarded to the animation pane. Dismissal returns to the originating browser state; **View output** focuses the browser and opens the command output dialog. Notifications do not resize the animation or command panels.

Copy and Launch Docs use `primary`; Manage/Edit uses `edit_button`; Recent uses `history_button`. Copy, main actions, and recent-command buttons use `button_focus_background` and `selection_text` on hover/focus. New/category/destructive menu choices use their existing new/category/error colors. Focused buttons retain their focus palette, but popup surfaces are transparent: modal panels (`#dialog`, `#small-dialog`, `#settings-dialog`, `#recent-dialog`, `#status-dialog`, and `#variables-dialog`), Screen/ModalScreen dimmers, the toast rack, toast holders and toasts, and select popups do not use configurable background fills. Command-preview colors remain configurable; dialog color fields remain accepted for compatibility/default palettes but do not recolor these transparent surfaces. Theme definitions and the full key list live in the source package's `command_deck/interface/` directory.

The banner, main action row, its idle buttons, Copy row, and config-status line use transparent backgrounds. Legacy `banner_background`, `main_actions_background`, `utility_actions_background`, `actions_background`, `shortcut_background`, `shortcut_focus_background`, and `status_background` keys remain accepted for configuration compatibility but no longer shade these controls. `toolbar_background` remains the Textual theme's panel color, not a removed filter toolbar. `status_text` remains accepted for compatibility; the removed status line no longer uses it. The legacy shortcut color keys are accepted only for TOML compatibility and do not restore the removed command-code input.

Legacy terminal color keys remain accepted for compatibility but no longer affect the removed embedded shell or the regular tmux shell pane. The Appearance editor has no Mini-terminal section; legacy keys are compatibility settings. `terminal_focus_border` still controls focused Textual UI borders.

Theme colors affect the Textual UI, not the browser documentation, printed fallback, bottom shell's ANSI output, or animated banner artwork. Configure fonts in the host terminal and pane controls in tmux; existing tmux configuration is not overwritten.

Popup menus retain full text opacity and transparent terminal-background surfaces. The blue overlay and base-screen dimming are removed so menu text stays readable, including nested dialogs. Terminal character cells do not support true graphical blur.

### Animated banner

Place GIF files (or APNG files with `.apng` or `.png` extensions) in `assets/animations/` beside the source launcher. Use artwork you own or have permission to reuse. Restart Command Deck after adding assets: it randomly selects a valid local file and loops it continuously in the animation pane. No downloads or external services are used. The banner stays blank while assets load or when the folder is missing, empty, or has no valid supported files. Only local GIF/APNG artwork is displayed; ASCII/text banners and the generated rainbow color wave have been removed. The printed fallback has no decorative banner.

The animation renders GIF/APNG frames as true-color Unicode half-block characters (`▀` and `▄`). It works in Apple Terminal, iTerm2, and Unicode Linux terminals through tmux without native image protocols or passthrough settings. The animation occupies a full-width tmux pane above the command and preview boxes. Its widget uses the entire available pane area rather than a fixed 32-column square. Both the animation pane and embedded banner prepare artwork at a fixed width of 160 terminal columns using high-quality Lanczos downsampling, preserving the source aspect ratio. Smaller sources are never enlarged. This shows a recognizable scene instead of a magnified crop of individual source pixels. Window size never changes the prepared image scale: the box acts as a viewport, so enlarging it reveals more artwork on all sides, while shrinking it crops around the center. Each terminal column shows one prepared horizontal sample and each row shows two prepared vertical samples. Artwork stays centered, with at most one prepared pixel of rounding asymmetry. Space outside smaller images uses the terminal background, not an added black surface. The description pane also uses the terminal background. The Animation title is hidden while other pane titles remain visible. Each cell supplies two vertical color samples, so image proportions assume terminal cells approximately twice as tall as they are wide; the host font can affect perceived proportions. A 120-column × 20-row pane shows the central 120 × 40 sample region of the prepared artwork. The prepared scene remains cropped until enough columns and rows are available; windows larger than that scene add transparent space around it. Increase preferred animation rows, reduce shell height, or use a smaller terminal font to reveal more detail. This is filtered character-cell artwork, not native screen-pixel video output: terminal font/cell dimensions still determine the physical display size, and transparency still uses the threshold described below. Matching terminal font size and cell proportions across displays keeps the apparent scale consistent; resizing a window alone does not change it.

Animation playback is an owned pane in the command workspace; there is no independent animation-only launch mode. Identical horizontal colors are batched, and playback slows when frame preparation is expensive rather than flooding the UI. Terminal drawing can still limit speed; increase font size if needed.

Choose **Settings → Panel padding → Animation pane · preferred rows** to adjust top-pane height (8–20 rows, default 16). Settings → Workspace adjusts asset rotation (5–600 seconds), shell height (20–70%), and browser share of the command/preview row (20–70%). Values preview live across panes; Save persists them and Cancel/Escape restores the previous settings. Pane dimensions are constrained to preserve usable browser/preview space; enlarge the terminal if a requested size cannot fit. `banner_height` now controls preferred animation-pane rows; short workspaces reduce it to leave room for commands. Legacy `animation_columns` values remain accepted in TOML for compatibility but no longer constrain the full-width animation.

Original files and decoded frames remain unchanged. No GIF conversion, native image transfer, or terminal-side animation is used. Frames retain their source durations with a 50 ms minimum and loop regardless of the file's loop setting. Separate APNG default still previews are excluded from playback. A different valid asset is selected at the configured rotation interval (60 seconds by default). Resizing rebuilds the terminal-sized render cache but reuses fixed-scale prepared images without resampling. At most four rendered frames and four prepared images are cached; prepared images are released on eviction, asset replacement, and shutdown. Files are limited to 240 frames, 24 million source pixels per frame, and 192 MiB estimated decoded image data. Invalid or oversized files are skipped. These are animated images, not MP4/WebM video. Fully transparent pixels show the terminal background; partially transparent pixels use a half-opacity threshold. Truecolor availability depends on the terminal/tmux configuration.

Restart Command Deck after changing the renderer. Old native image placements can remain in an already-running terminal until that session is closed; start a fresh terminal tab if needed. The reusable loader and Textual widget live in `command_deck/interface/animation_widget.py`.

All existing actions remain below the main boxes. At narrow widths, the buttons wrap into additional rows instead of disappearing into horizontal scrolling; enlarging the window restores a single row. Tab/Shift+Tab and mouse activation continue to work. Category headings have no leading marker; command entries beneath them use a leading dash. Click a category heading or press Enter to expand or collapse it.

### Panel padding

Open Appearance with **Ctrl+A**, then choose **Panel padding** under **Customize section**. Adjust horizontal (0–3 terminal columns) and vertical (0–1 terminal rows) padding independently for the command list and description panel. Changes preview immediately on the main UI. **Save** persists spacing with the theme; **Cancel** or **Escape** restores the spacing from when Appearance opened. **Reset padding** restores the original padding defaults without changing colors. Theme presets and Reset defaults affect colors, not padding.

Padding is stored in a reserved `[__layout__]` table beside `[__theme__]`:

```toml
[__layout__]
animation_columns = 32
animation_rotation_seconds = 60
workspace_shell_percent = 40
workspace_browser_percent = 50
banner_height = 16
browser_padding_x = 2
browser_padding_y = 0
preview_padding_x = 1
preview_padding_y = 1
preview_widgets = ["command", "description"]
```

Use **Manage → Terminal Widgets** to add, remove, or reorder the Description and Command cards inside the preview area. The area keeps its size as the cards compact and wrap to fit the terminal. Command and Description sections retain their labels but have no inner outlines; the command list and preview containers also remain borderless when focused, leaving tmux to draw pane separators. Editor dialogs retain their own borders. The `preview_widgets` list stores enabled widget IDs in display order; the default is `["description", "command"]`, and an empty list hides both cards. Omitted padding keys use defaults. Invalid widget IDs, duplicates, unknown padding keys, and noninteger or out-of-range padding are rejected. Command and theme saves preserve widget order and spacing. Padding uses character cells, not pixels, and does not change the tmux pane split; use smaller padding or zoom the top pane in short windows.

