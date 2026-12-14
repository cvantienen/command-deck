"""TuiBrowserMixin organizes command-deck browser behavior."""

from pathlib import Path

from rich.console import Group
from rich.style import Style
from rich.syntax import Syntax
from rich.text import Span, Text
from textual.widgets import DataTable, Static

from command_deck.shell import history


class TuiBrowserMixin:

    def selected(self):
        row = self.query_one(DataTable).cursor_row
        entry = self.table_rows[row] if 0 <= row < len(self.table_rows) else None
        return entry[:2] if entry is not None else None

    def row_selected(self, event):
        if not self.toggle_category(event.cursor_row):
            self.run_selected()

    def preview_category(self, category):
        self.preview_selection = None
        if getattr(self, "showing_boot_stats", False):
            return
        heading = self.query_one("#preview-title", Static)
        heading.update(
            Text(category or "No commands", no_wrap=True, overflow="ellipsis")
        )
        heading.tooltip = category
        preview = self.query_one("#preview", Static)
        preview.tooltip = None
        preview.update(
            "Click a category heading or press Enter to expand/collapse it."
            if category
            else "No matching commands. Use New to create one."
        )
        self.query_one("#preview-scroll").scroll_home(animate=False)
        if hasattr(self, "sync_workspace"):
            self.sync_workspace()

    def highlighted(self, event):
        if not event.data_table.is_mounted or not self.query("#preview"):
            return
        row = event.cursor_row
        if row != event.data_table.cursor_row:
            return
        if 0 <= row < len(self.table_rows):
            entry = self.table_rows[row]
            if entry is None:
                self.preview_category(self.category_rows.get(row))
                return
            self.preview(*entry[:2])

    def populate(self, category=None):
        table = self.query_one(DataTable)
        selected = self.selected()
        focused_category = self.category_rows.get(table.cursor_row)
        table.clear()
        self.table_rows = []
        self.category_rows = {}
        self.collapsed_categories.intersection_update(self.categories)
        for name, entries in self.categories.items():
            if name == history.POPULAR_CATEGORY or not entries:
                continue
            self.category_rows[len(self.table_rows)] = name
            self.table_rows.append(None)
            collapsed = name in self.collapsed_categories
            table.add_row(
                Text(
                    name.upper(),
                    style=self.theme_colors["primary"],
                    no_wrap=True,
                    overflow="ellipsis",
                )
            )
            for title in entries:
                entry = (name, title)
                if collapsed:
                    continue
                self.table_rows.append(entry)
                table.add_row(
                    Text(
                        "- " + title.replace("\n", " "),
                        style=self.theme_colors["text"],
                        no_wrap=True,
                        overflow="ellipsis",
                    )
                )
        target = next(
            (row for row, name in self.category_rows.items() if name == category),
            None,
        )
        if target is None:
            target = next(
                (
                    row
                    for row, entry in enumerate(self.table_rows)
                    if entry is not None and entry[:2] == selected
                ),
                None,
            )
        if target is None and focused_category is not None:
            target = next(
                (
                    row
                    for row, name in self.category_rows.items()
                    if name == focused_category
                ),
                None,
            )
        if target is None:
            target = next(
                (row for row, entry in enumerate(self.table_rows) if entry is not None),
                0,
            )
        table.move_cursor(row=target)
        entry = self.table_rows[target] if self.table_rows else None
        if entry is not None:
            self.preview(*entry[:2])
        else:
            self.preview_category(self.category_rows.get(target))

    def toggle_category(self, row):
        category = self.category_rows.get(row)
        if category is not None:
            if category in self.collapsed_categories:
                self.collapsed_categories.remove(category)
            else:
                self.collapsed_categories.add(category)
            self.populate(category=category)
            return True
        return False

    def preview(self, category, title, *, scroll_to_top=True):
        self.showing_boot_stats = False
        details = self.categories[category][title]
        command = " && ".join(details["commands"])
        base_screen = self.screen_stack[0]
        heading = base_screen.query_one("#preview-title", Static)
        heading.update(Text(title, no_wrap=True, overflow="ellipsis"))
        heading.tooltip = title
        description = Text(
            details["description"] or "No description provided.",
            style=self.theme_colors["preview_text"],
        )
        starting_path = str(details.get("starting_path", "")).strip()
        visible_command = (
            command if "command" in self.layout_settings["preview_widgets"] else ""
        )
        show_path = bool(starting_path) and starting_path not in (
            str(details["description"]) + "\n" + visible_command
        )
        if show_path:
            home = str(Path.home())
            display_path = starting_path
            if starting_path == home or starting_path.startswith(home + "/"):
                display_path = "~" + starting_path[len(home) :]
            if len(display_path) > 48:
                display_path = "…/" + display_path[-46:]
            description.append("\n")
            description.append(
                f"Path: {display_path}",
                style=Style(
                    color=self.theme_colors["primary"],
                    meta={"@click": "app.copy_preview('copy-path')"},
                ),
            )
        options = []
        if details.get("confirm_before_run", False):
            options.append("Confirm")
        if details.get("status_popup", False):
            options.append("Popup")
        if options:
            description.append(
                (" · " if show_path else "\n") + " · ".join(options),
                style=self.theme_colors["secondary"],
            )
        highlighted = Syntax(
            command,
            "bash",
            theme="monokai",
            background_color="default",
        ).highlight(command)
        highlighted.style = Style()
        highlighted.rstrip()
        highlighted.spans = [
            Span(
                span.start,
                span.end,
                self.console.get_style(span.style).without_color
                + Style(color=self.console.get_style(span.style).color),
            )
            for span in highlighted.spans
        ]
        highlighted.stylize(Style(meta={"@click": "app.copy_preview('copy-command')"}))
        self.preview_selection = (category, title)
        content = base_screen.query_one("#preview", Static)
        content.tooltip = starting_path or None
        widget_renderers = {
            "description": lambda: Group(
                Text("Description", style=self.theme_colors["secondary"]),
                description,
                Text(),
            ),
            "command": lambda: Group(
                Text("Command", style=self.theme_colors["primary"]),
                highlighted,
                Text(),
            ),
        }
        rendered_widgets = [
            widget_renderers[widget_id]()
            for widget_id in self.layout_settings["preview_widgets"]
        ]
        if rendered_widgets:
            layout = Group(*rendered_widgets)
            options = self.console.options.update(width=max(1, content.region.width))
            rendered = Text()
            for segment in self.console.render(layout, options):
                if segment.text:
                    rendered.append(segment.text, segment.style)
            content.update(rendered)
        else:
            content.update(
                Text(
                    "No terminal widgets enabled. Use Manage → Terminal Widgets to add one.",
                    style=self.theme_colors["secondary"],
                )
            )
        if scroll_to_top:
            base_screen.query_one("#preview-scroll").scroll_home(animate=False)
        if hasattr(self, "sync_workspace"):
            self.sync_workspace()
