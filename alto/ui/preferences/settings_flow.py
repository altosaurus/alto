"""Modeless application settings and their window-wide effects."""

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QWidget

from alto import settings
from alto.audio import sounds
from alto.learning import Learner
from alto.learning.calendar import DEFAULT_SCHEDULER
from alto.ui.appearance.theme import apply_theme
from alto.ui.diagrams.keyboard_styles import load_style as load_keyboard_style
from alto.ui.midi_input import MidiInput
from alto.ui.notation import load_style as load_notation_style
from alto.ui.practice.settings.exercise_settings import load_exercise_settings
from alto.ui.preferences.app_settings import (
    AppSettingsDialog,
    load_metronome_click,
)
from alto.ui.preferences.instrument_picker import load_instrument
from alto.ui.store import import_settings, store


def load_preferences() -> None:
    """Apply saved exercise, playback, and notation choices."""
    load_exercise_settings()
    load_instrument()
    load_metronome_click()
    load_notation_style()
    load_keyboard_style()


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
        learner: Learner | None,
        midi_input: MidiInput | None,
    ) -> None:
        """Keep the window, learner, and MIDI input for this session."""
        super().__init__(window)
        self.window = window
        self.learner = learner
        self.midi_input = midi_input
        self.dialog: AppSettingsDialog | None = None

    def open(self) -> None:
        """Show settings or raise the existing dialog."""
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        dialog = AppSettingsDialog(
            self.window,
            learner=self.learner,
            midi_input=self.midi_input,
        )
        dialog.theme_selected.connect(self.theme_selected.emit)
        dialog.scheduler_changed.connect(self.scheduler_changed.emit)
        dialog.defaults_requested.connect(self.restore_defaults)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._closed)
        self.dialog = dialog
        dialog.show()

    def _closed(self) -> None:
        """Release the dialog before requesting a workspace rebuild."""
        dialog, self.dialog = self.dialog, None
        if dialog is not None and dialog.theme_changed:
            self.rebuild_requested.emit()

    def restore_defaults(self) -> None:
        """Restore preferences and preserve practice history."""
        if self.learner:
            self.learner.set_mode(DEFAULT_SCHEDULER)
            self.learner.set_self_grading(False)
            self.learner.set_speed_thresholds(easy=15, hard=15)
            self.learner.calendar.reset_limits(self.learner.profile.id)
        saved = store()
        retained = {
            key: saved.value(key)
            for key in saved.allKeys()
            if key.startswith(("profile/", "lessons/"))
        }
        import_settings(retained)
        if self.midi_input is not None:
            self.midi_input.restore()
        for cfg in (
            settings.note_names,
            settings.intervals,
            settings.interval_construction,
            settings.keyboard,
            settings.keyboard_intervals,
            settings.construction,
            settings.arpeggio,
            settings.chord_construction,
            settings.chord_identification,
            settings.keyboard_chords,
            settings.keyboard_chord_construction,
            settings.key_signatures,
            settings.key_construction,
            settings.order_of_keys,
            settings.scale_identification,
            settings.scale_construction,
            settings.clef_basics,
            settings.notation,
            settings.circle,
        ):
            cfg.__dict__.clear()
            cfg.__dict__.update(type(cfg)().__dict__)
        sounds.stop_all()
        sounds.enabled = True
        apply_theme("system")
        self.theme_selected.emit("system")
        self.defaults_restored.emit()
