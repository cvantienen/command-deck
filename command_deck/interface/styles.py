"""Compact terminal-menu layout using reusable deck theme variables."""

LAYOUT_CSS = """
    Screen { background: transparent; color: $deck-text; overflow: hidden; }
    CommandDeck { background: transparent; color: $deck-text; }
    #root { margin: 0; padding: 0; width: 1fr; height: 1fr; layout: vertical; overflow: hidden; }
    Select { height: 1; border: none; background: transparent; color: $deck-text; }
    Select > SelectCurrent { height: 1; border: none; padding: 0 1; background: transparent; }
    Label, Static, Checkbox { background: transparent; }
    Button { background: transparent; }
    Select:focus > SelectCurrent { border: none; background: $deck-selection-background; }
    #workspace { height: 1fr; min-height: 1; margin-bottom: 0; }
    #browser { width: 40%; min-width: 0; border: none; background: transparent; }
    #preview-panel { width: 60%; min-width: 0; background: transparent; }
    #workspace.narrow #browser { width: 40%; }
    #workspace.narrow #preview-panel { width: 60%; }
    #workspace.narrow #preview-card { padding: 0; }
    #preview-card { width: 1fr; height: 1fr; border: round $deck-preview-border; background: transparent; padding: 0 1; }
    #preview-heading { height: 1; margin: 0; }
    #preview-title { width: 1fr; height: 1; color: $deck-text; text-style: bold; text-wrap: nowrap; text-overflow: ellipsis; }
    #preview-scroll { width: 1fr; height: 1fr; background: transparent; scrollbar-size: 0 0; }
    #preview { width: 1fr; height: auto; border: none; background: transparent; color: $deck-preview-text; padding: 0; pointer: text; link-color: initial; link-background: initial; link-style: none; link-color-hover: initial; link-background-hover: initial; link-style-hover: none; }
    #preview > .scrollbar, #preview > .scrollbar--vertical,
    #preview > .scrollbar--horizontal { display: none; }
    DataTable { height: 1fr; background: transparent; text-style: none; scrollbar-size: 0 0; }
    DataTable > .scrollbar, DataTable > .scrollbar--vertical,
    DataTable > .scrollbar--horizontal { display: none; }
    DataTable > .datatable--cursor { background: $deck-selection-background; color: $deck-selection-text; }
    DataTable > .datatable--header { background: transparent; color: $deck-secondary; }
    DataTable > .datatable > .datatable--header { background: transparent; }
    DataTable > .datatable--hover { background: $deck-hover-background; }
    .buttons { height: 1; margin-bottom: 1; }
    #main-actions { width: 1fr; height: 1; layout: horizontal; overflow: hidden; scrollbar-size: 0 0; margin: 0; padding: 0; background: transparent; }
    #main-actions Button { padding: 0; width: 3; min-width: 0; height: 1; margin: 0; content-align: center middle; background: transparent; text-style: none; }
    #main-actions #import-command { width: 1fr; max-width: 36; min-width: 0; height: 1; padding: 0; margin: 0; border: none; background: transparent; }
    #main-actions Button:hover, #main-actions Button:focus,
    .recent-row Button:hover, .recent-row Button:focus { background: $deck-button-focus-background; color: $deck-selection-text; text-style: bold; }
    #menu-options { height: auto; }
    #menu-options Button { width: auto; min-width: 0; margin: 0 0 1 0; padding: 0 1; background: transparent; }
    #menu-options Button:last-child { margin-bottom: 0; }
    #menu-options Button:hover, #menu-options Button:focus { background: $deck-button-focus-background; color: $deck-selection-text; }
    #small-dialog > Label { height: auto; margin-bottom: 1; color: $deck-secondary; text-style: bold; }
    Button { width: auto; min-width: 5; height: 1; margin-right: 1; padding: 0; color: $deck-primary; background: transparent; border: none; }
    #new { color: $deck-new-button; }
    #edit, #manage { color: $deck-edit-button; }
    #copy, #copy-command, #copy-path { color: $deck-primary; }
    Button.-success { color: $deck-success; }
    Button.-error, #delete, #delete-category { color: $deck-error; }
    #new-category { color: $deck-category-button; }
    #save-history { color: $deck-warning; }
    #recent-history, #recent-commands { color: $deck-history-button; }
    Button:hover, Button:focus { border: none; background: $deck-button-focus-background; color: $deck-selection-text; text-style: bold; }
    Input { height: 1; border: none; padding: 0 1; background: transparent; color: $deck-text; }
    Input:focus { border: none; background: transparent; }
    OptionList > .option-list--option-highlighted { background: $deck-selection-background; color: $deck-selection-text; }
    #copy { padding: 0 1; text-style: none; }
    ToastRack { position: absolute; dock: none; width: 100%; height: 100%; align: right bottom; margin: 0; padding: 0; overflow-y: auto; background: transparent; }
    ToastHolder { background: transparent; }
    ToastRack Toast { width: 60; max-width: 90%; height: auto; padding: 0 1; margin-top: 0; max-height: 6; overflow-y: hidden; color: $deck-text; background: transparent; border: round $deck-small-dialog-border; }
    ToastRack Toast .toast--title { color: $deck-primary; text-style: bold; }
    ModalScreen { align: center middle; background: transparent; opacity: 1; }
    AnimationViewer { background: $deck-background; }
    AnimationViewer #animation-dialog { background: $deck-background; }
    SelectOverlay { background: transparent; }
    SelectOverlay > Vertical { background: transparent; border: round $deck-accent; }
    SelectOverlay > Vertical > SelectCurrent { background: transparent; }
    SelectOverlay > Vertical > OptionList { background: transparent; }
    OptionList { background: transparent; color: $deck-text; }
    OptionList > .option-list--option { background: transparent; }
    OptionList > .option-list--option-highlighted { background: $deck-selection-background; color: $deck-selection-text; }
    #settings-pickers OptionList > .option-list--option-highlighted { background: $deck-selection-background; color: $deck-selection-text; }
    ToastRack { background: transparent; }
    ToastRack ToastHolder { width: 1fr; height: auto; align-horizontal: right; background: transparent; }
    #dialog {
        width: 76;
        height: 90%;
        max-height: 95%;
        border: round $deck-accent;
        background: transparent;
        padding: 1 2;
        overflow-y: auto;
    }
    #dialog > Label:first-child { height: 2; color: $deck-primary; text-style: bold; }
    .editor-field { height: 2; align: left middle; }
    .editor-field > Label { width: 20; height: 1; margin: 0; color: $deck-secondary; text-style: bold; }
    .editor-field > Input, .editor-field > Select { width: 1fr; }
    #small-dialog {
        width: 60;
        height: auto;
        max-height: 90%;
        border: round $deck-small-dialog-border;
        background: transparent;
        padding: 1 2;
        overflow-y: auto;
    }
    #settings-tools Static, #settings-sections > Static { height: auto; margin-bottom: 1; color: $deck-muted; }
    #settings-tools Button { margin-bottom: 1; }
    .settings-preview-section { height: auto; margin-bottom: 1; }
    .settings-preview-section Static { height: 1; color: $deck-secondary; }
    .settings-section-buttons { height: 1; }
    .settings-section-buttons Button { min-width: 0; margin-right: 1; }
    #settings-buttons { height: 1; }
    #settings-dialog { width: 94%; max-width: 112; height: 94%; border: round $deck-accent; background: transparent; padding: 0 1; }
    #settings-heading { height: 1; margin: 0; color: $deck-primary; text-style: bold; }
    #settings-pickers { height: 2; margin: 0; }
    .settings-picker { width: 1fr; height: 2; }
    .settings-picker:first-child { margin-right: 1; }
    .settings-field-label { height: 1; margin: 0; color: $deck-secondary; text-style: bold; }
    #settings-pickers Select { width: 1fr; }
    SelectCurrent:focus { color: $deck-selection-text; background: $deck-selection-background; }
    #settings-section-help { height: auto; max-height: 2; color: $deck-muted; }
    #settings-body { height: 1fr; min-height: 2; }
    #settings-editor { width: 38; height: 1fr; margin-left: 2; }
    #settings-body.compact { layout: vertical; }
    #settings-body.compact #settings-editor { width: 1fr; height: 8; margin-left: 0; }
    #settings-body.compact #settings-editor > Label { display: none; }
    #settings-color-picker { height: 5; }
    #settings-selected { height: 1; color: $deck-secondary; text-style: bold; }
    #settings-palette { width: 1fr; height: 1; }
    #settings-swatches { height: 2; grid-size: 6 2; grid-gutter: 0 1; }
    .settings-palette-swatch { width: 1fr; min-width: 0; height: 1; margin: 0; content-align: center middle; }
    .settings-palette-swatch:hover, .settings-palette-swatch:focus { text-style: bold reverse; }
    #settings-color-tools { height: 1; }
    #settings-selected-hex { width: 12; margin-left: 1; }
    .settings-swatch { width: 4; min-width: 4; height: 1; margin: 0; }
    .settings-color-name { text-align: left; }
    .settings-color-name.selected-color { color: $deck-primary; text-style: bold; }
    #settings-color-tools Button { min-width: 0; }
    #settings-instructions { height: 1; color: $deck-muted; text-wrap: nowrap; text-overflow: ellipsis; }
    #settings-state, #settings-contrast { height: 1; color: $deck-muted; }
    #settings-contrast { text-wrap: nowrap; text-overflow: ellipsis; }
    #settings-content { width: 1fr; height: 1fr; overflow-y: auto; scrollbar-size: 1 0; }
    .settings-group { height: auto; margin-top: 0; }
    .settings-padding-row { height: 2; }
    .settings-padding-row Label { width: 1fr; margin: 0; }
    .settings-padding-row Select { width: 10; }
    #layout-reset { margin-top: 1; }
    .settings-group-title { height: 1; margin: 0 0 1 0; color: $deck-secondary; text-style: bold; }
    .settings-color-row { height: 1; }
    .settings-color-name { width: 1fr; height: 1; color: $deck-text; }
    .settings-color-value { width: 12; height: 1; border: none; padding: 0 1; }
    .settings-color-value:focus { background: $deck-button-focus-background; }
    #settings-content:focus-within { border-right: round $deck-accent; }
    #settings-picker Select:focus { border-bottom: solid $deck-primary; }
    #settings-preview { height: 3; margin: 0; padding: 0 1; border: round $deck-preview-border; color: $deck-preview-text; }
    #settings-error { height: 1; color: $deck-error; text-wrap: nowrap; text-overflow: ellipsis; }
    #recent-dialog { width: 90%; max-width: 100; height: 90%; border: round $deck-accent; background: transparent; padding: 1 2; }
    #recent-title { height: 1; margin: 0 0 1 0; color: $deck-primary; text-style: bold; }
    #recent-list { height: 1fr; min-height: 1; overflow-y: auto; }
    .recent-row { height: auto; min-height: 2; margin-bottom: 1; }
    .recent-command { width: 1fr; height: auto; padding-right: 1; color: $deck-text; }
    .recent-row Button { min-width: 7; background: transparent; }
    #recent-close { margin-top: 1; }
    CommandStatus { align: center middle; }
    #status-dialog { width: 90%; max-width: 110; height: 80%; border: round $deck-small-dialog-border; background: transparent; padding: 1 2; }
    #status-dialog > Label { height: auto; margin-bottom: 1; color: $deck-secondary; text-style: bold; }
    #command-output-scroll { height: 1fr; margin-bottom: 1; }
    #command-result { height: auto; color: $deck-muted; }
    TextArea { height: 4; border: none; padding: 0 1; background: transparent; color: $deck-text; }
    TextArea:focus { border: none; background: transparent; }
    Checkbox { height: 1; border: none; padding: 0; }
    #small-dialog Input { margin-bottom: 1; }
    Label { margin-bottom: 1; }
    #dialog Input, #dialog Select { margin: 0; padding: 0 1; }
    #dialog > Label { height: 1; margin: 0; color: $deck-secondary; text-style: bold; }
    #dialog #commands { height: 1fr; min-height: 4; margin: 1 0; border: round $deck-editor-border; padding: 0 1; }
    #dialog #command-variables { margin-bottom: 1; }
    #form-error { height: auto; color: $deck-error; }
    #command-variables { height: 4; }
    #variables-dialog { width: 70; max-width: 94%; height: 80%; padding: 1 2; border: round $deck-accent; background: transparent; }
    #variables-fields { height: 1fr; }
    #variables-fields Input { margin-bottom: 1; }
    #variables-error { height: auto; color: $deck-error; }
    #settings-dialog { padding: 1 2; }
    #settings-dialog #settings-pickers { height: 4; margin-bottom: 1; }
    #settings-dialog .settings-picker { height: 4; }
    #settings-dialog Select { height: 3; }
    #settings-dialog Select > SelectCurrent { height: 3; border: round $deck-muted; padding: 0 1; }
    #settings-dialog Select:focus > SelectCurrent { border: round $deck-primary; background: $deck-button-focus-background; }
    #settings-dialog .settings-padding-row { height: 4; align: left middle; }
    #settings-dialog #settings-palette { height: 3; }
    #settings-dialog #settings-color-picker { height: 7; }
    #settings-dialog #settings-body.compact #settings-palette { height: 1; }
    #settings-dialog #settings-body.compact #settings-palette > SelectCurrent { height: 1; border: none; }
    #settings-dialog #settings-body.compact #settings-color-picker { height: 5; }
    #settings-dialog #settings-body.compact #settings-editor { height: 8; }
    #settings-dialog.compact-settings { padding: 0 1; }
    #settings-dialog.compact-settings #settings-pickers { height: 2; margin-bottom: 0; }
    #settings-dialog.compact-settings .settings-picker { height: 2; }
    #settings-dialog.compact-settings Select { height: 1; }
    #settings-dialog.compact-settings Select > SelectCurrent { height: 1; border: none; }
    #settings-dialog.compact-settings .settings-padding-row { height: 2; }
    #settings-dialog .settings-color-value:focus { background: $deck-selection-background; }
    #dialog, #small-dialog, #variables-dialog { max-width: 94%; }
    #dialog Input:focus, #small-dialog Input:focus,
    #variables-dialog Input:focus { background: $deck-button-focus-background; }
    #dialog:focus-within, #small-dialog:focus-within,
    #settings-dialog:focus-within, #recent-dialog:focus-within,
    #dialog #commands:focus { border: round $deck-terminal-focus-border; }
    """
