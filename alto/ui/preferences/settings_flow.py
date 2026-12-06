"""Modeless application settings and their window-wide effects."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QWidget

from alto.application import AppSession
from alto.ui.appearance.theme import apply_theme
from alto.ui.preferences.app_settings import AppSettingsDialog

if TYPE_CHECKING:
    from collections.abc import Callable


class SettingsSession(QObject):
    """
    Manage the settings dialog for one main window.

    Attributes
    ----------
    window : QWidget
        Main window that owns the controller and its settings dialog.
    session : AppSession
        Supplies the learner and MIDI input and restores defaults.
    dialog : AppSettingsDialog or None
        The open dialog. Closing it clears this reference so the next
        call to `open()` creates a new dialog.
    theme_selected : Signal
        Carries the selected theme key to an open exporter, including
        `"system"` when defaults are restored.
    scheduler_changed : Signal
        Tells the window to refresh practice data when scheduling
        preferences change.
    defaults_restored : Signal
        Tells the window to reset its layout after the session restores
        defaults and the controller applies the system theme.
    rebuild_requested : Signal
        Requests a workspace rebuild when the dialog closes after a
        theme or exercise range change.
    """

    theme_selected = Signal(str)
    scheduler_changed = Signal()
    defaults_restored = Signal()
    rebuild_requested = Signal()

    def __init__(
        self,
        window: QWidget,
        *,
        session: AppSession,
        on_scheduler_changed: Callable[[], None] | None = None,
        on_defaults_restored: Callable[[], None] | None = None,
        on_rebuild_requested: Callable[[], None] | None = None,
    ) -> None:
        """
        Keep the window and the application session the settings edit.

        Parameters
        ----------
        window : QWidget
            The window that owns the dialog.
        session : AppSession
            The learner and MIDI keyboard the settings change, and what
            restores their defaults. Keyword-only.
        on_scheduler_changed : callable, optional
            Refresh the window's practice data after a scheduler change.
        on_defaults_restored : callable, optional
            Reset the window layout after restoring defaults.
        on_rebuild_requested : callable, optional
            Rebuild the workspace after closing settings.

        Examples
        --------
        >>> from PySide6.QtWidgets import QWidget
        >>> flow = SettingsSession(QWidget(), session=AppSession())
        >>> flow.dialog is None
        True
        """
        super().__init__(window)
        self.window = window
        self.session = session
        self.dialog: AppSettingsDialog | None = None
        self.theme_selected.connect(session.sync_exporter_theme)
        if on_scheduler_changed is not None:
            self.scheduler_changed.connect(on_scheduler_changed)
        if on_defaults_restored is not None:
            self.defaults_restored.connect(on_defaults_restored)
        if on_rebuild_requested is not None:
            self.rebuild_requested.connect(on_rebuild_requested)

    def open(self) -> None:
        """Show settings or raise the existing dialog."""
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        dialog = AppSettingsDialog(
            self.window,
            learner=self.session.learner,
            midi_input=self.session.midi_input,
        )
        dialog.theme_selected.connect(self.theme_selected.emit)
        dialog.scheduler_changed.connect(self.scheduler_changed.emit)
        dialog.defaults_requested.connect(self.restore_defaults)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._closed)
        self.dialog = dialog
        dialog.show()

    def _closed(self) -> None:
        """
        Release the dialog, then rebuild the workspace if it now looks
        different or its exercises have new limits.
        """
        dialog, self.dialog = self.dialog, None
        if dialog is not None and (
            dialog.theme_changed or dialog.range_changed
        ):
            self.rebuild_requested.emit()

    def restore_defaults(self) -> None:
        """
        Restore the defaults through the application session, then show
        them: the system theme, and a fresh layout.

        Examples
        --------
        >>> from PySide6.QtWidgets import QWidget
        >>> SettingsSession(
        ...     QWidget(), session=AppSession()
        ... ).restore_defaults()  # doctest: +SKIP
        """
        self.session.restore_defaults()
        apply_theme("system")
        self.theme_selected.emit("system")
        self.defaults_restored.emit()
