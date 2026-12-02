"""Modeless application settings and their window-wide effects."""

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QWidget

from alto.application import AppSession
from alto.ui.appearance.theme import apply_theme
from alto.ui.preferences.app_settings import AppSettingsDialog


class SettingsSession(QObject):
    """Keep one settings dialog for the lifetime of the main window."""

    theme_selected = Signal(str)
    scheduler_changed = Signal()
    defaults_restored = Signal()
    rebuild_requested = Signal()

    def __init__(
        self,
        window: QWidget,
        *,
        session: AppSession,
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
