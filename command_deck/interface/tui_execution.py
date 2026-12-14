"""TuiExecutionMixin organizes command-deck execution behavior."""

import copy

from rich.markup import escape
from textual.notifications import Notification, Notify

from command_deck.core import config
from command_deck.core.variables import resolve_variables
from command_deck.interface.dialogs import (
    CommandEditor,
    CommandVariables,
    CommandStatus,
    ConfirmRun,
)
from command_deck.shell import history
from command_deck.shell.terminal import (
    command_for_details,
    launch_in_terminal,
    paste_into_shell,
)


class TuiExecutionMixin:

    def launch_details(self, selections, index, details):
        category, title = selections[index]
        if details.get("status_popup", False):
            status = CommandStatus(
                title,
                command_for_details(details),
            )
            run_id = len(self.command_runs) + 1
            self.command_runs[run_id] = status
            status.background = True
            status.on_update = lambda run: self.update_command_notification(run_id, run)
            self.update_command_notification(run_id, status)
            status.worker = self.run_worker(
                self.run_background_command(status, selections, index),
                exit_on_error=False,
            )
            return
        try:
            launch_in_terminal({category: {title: details}}, category, title)
        except (RuntimeError, ValueError) as error:
            self.set_status(f"Launch failed: {error}")
            return
        self._launch_next(selections, index + 1)

    def update_command_notification(self, run_id, status):
        previous = self.command_notifications.pop(run_id, None)
        if previous is not None:
            self._unnotify(previous)
        lines = status.output_text.splitlines()[-2:]
        message = escape("\n".join(lines))
        message += f"\n[@click=app.view_command_output({run_id})][u]View output[/u][/]"
        notification = Notification(
            message,
            title=status.status_text,
            severity=(
                "information"
                if status.successful
                else "error" if status.finished else "warning"
            ),
            timeout=float("inf"),
            markup=True,
        )
        self.command_notifications[run_id] = notification
        self._on_notify(Notify(notification))

    def persist(self, snapshot, changed):
        snapshot = copy.deepcopy(snapshot)
        changed = copy.deepcopy(changed)
        snapshot.pop(history.POPULAR_CATEGORY, None)
        changed.pop(history.POPULAR_CATEGORY, None)
        try:
            current = config.load_lists()
            if current != snapshot:
                self.action_refresh()
                self.set_status(
                    "Config changed while the dialog was open. Reopen it to avoid overwriting edits."
                )
                return
            config.save_lists(changed)
        except (RuntimeError, OSError, ValueError) as error:
            self.set_status(f"Could not save: {error}")
            return
        self.action_refresh()

    def _launch_next(self, selections, index):
        if index >= len(selections):
            self.set_status(
                "Selection submitted · check the bottom shell or background output for results."
            )
            return
        category, title = selections[index]
        details = self.categories[category][title]
        if details.get("variables"):
            self.push_screen(
                CommandVariables(title, details),
                lambda values: self.launch_with_variables(
                    selections, index, details, values
                ),
            )
            return
        self.launch_details(selections, index, details)

    def edit_command(self, selected=None, *, initial_command=""):
        if selected and selected[0] == history.POPULAR_CATEGORY:
            self.set_status(
                "Popular terminal commands are generated from shell history."
            )
            return
        if not any(name != history.POPULAR_CATEGORY for name in self.categories):
            self.set_status(
                "Create a category with Manage → New Category before adding commands."
            )
            return
        snapshot = copy.deepcopy(self.categories)

        def saved(result):
            if result is None:
                return
            category, title, details = result
            if category == history.POPULAR_CATEGORY:
                self.set_status(
                    "The generated popular-commands category cannot be edited."
                )
                return
            changed = copy.deepcopy(snapshot)
            if selected:
                del changed[selected[0]][selected[1]]
            changed.setdefault(category, {})[title] = details
            self.persist(snapshot, changed)

        self.push_screen(
            CommandEditor(
                snapshot, *(selected or ("", "")), initial_command=initial_command
            ),
            saved,
        )

    def paste_recent_command(self, command):
        if command is None:
            return
        try:
            paste_into_shell(command)
        except (RuntimeError, ValueError) as error:
            self.notify(str(error), severity="warning")
            return
        self.notify("Pasted into the bottom shell; review it before pressing Enter.")

    def action_new_command(self):
        self.edit_command()

    def run_selected(self):
        selected = self.selected()
        if selected:
            self.launch([selected])

    def action_copy_preview(self, choice):
        selected = getattr(self, "preview_selection", None)
        if selected is None:
            return
        details = self.categories.get(selected[0], {}).get(selected[1])
        if details is not None:
            self.copy_selected(details, choice)

    def launch_confirmed(self, selections):
        foreground = [
            (category, title)
            for category, title in selections
            if not self.categories[category][title].get("status_popup", False)
        ]
        if len(foreground) > 1:
            self.set_status(
                "Run one foreground command at a time; background multi-selections are supported."
            )
            return
        if foreground and selections[-1] != foreground[0]:
            self.set_status(
                "Put the foreground command last so background work finishes before shell delivery."
            )
            return
        self._launch_next(selections, 0)

    def copy_selected(self, details, choice):
        if choice is None:
            return
        text = (
            str(details.get("starting_path", "")).strip()
            if choice == "copy-path"
            else " && ".join(details["commands"])
        )
        if not text:
            self.notify(
                "This command has no starting path configured.", severity="warning"
            )
            return
        self.copy_to_clipboard(text)
        if self._clipboard_copy_succeeded:
            label = "Path" if choice == "copy-path" else "Command"
            self.notify(f"{label} copied to clipboard.")

    async def run_background_command(self, status, selections, index):
        try:
            await status.run_command()
            self._launch_next(selections, index + 1)
        finally:
            await status.stop_process()

    def action_view_command_output(self, run_id):
        status = self.command_runs.get(run_id)
        if status is None:
            return
        if status in self.screen_stack:
            return
        self.push_screen(status)

    def launch_with_variables(self, selections, index, details, values):
        if values is None:
            return
        category, title = selections[index]
        try:
            resolved = resolve_variables(details, values)
            config.save_variable_values(category, title, values)
        except (OSError, RuntimeError, ValueError, KeyError) as error:
            self.notify(f"Could not save command variables: {error}", severity="error")
            return
        for name, value in values.items():
            details["variables"][name]["value"] = value
        self.launch_details(selections, index, resolved)

    def launch(self, selections):
        confirmed = [
            (category, title)
            for category, title in selections
            if self.categories[category][title].get("confirm_before_run", False)
        ]
        if not confirmed:
            self.launch_confirmed(selections)
            return
        command = "\n\n".join(
            f"{category} / {title}:\n{command_for_details(self.categories[category][title])}"
            for category, title in selections
        )
        title = (
            confirmed[0][1]
            if len(selections) == 1
            else f"{len(selections)} selected commands"
        )
        self.push_screen(
            ConfirmRun(title, command),
            lambda approved: (self.launch_confirmed(selections) if approved else None),
        )
