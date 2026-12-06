"""
The application session: who is practicing, the MIDI keyboard, the
Anki Exporter's process, the running process and the saved
preferences, which outlive any window.

`alto.__main__.main` makes one for the profile chosen at startup and
gives it to the main window. The window asks it to switch profiles,
reload after a backup and restart, and redraws itself from its
signals.

Examples
--------
>>> from alto.learning import Database
>>> history = Database()
>>> learner = Learner(history, profile=history.add_profile("Ada"))
>>> AppSession(learner).switch_profile(history.add_profile("Ben"))
>>> learner.profile.name
'Ben'
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QObject,
    QProcess,
    Signal,
)
from PySide6.QtWidgets import QApplication

from alto import (
    settings,
    updates,
)
from alto.audio import sounds
from alto.learning import (
    Database,
    Learner,
    Profile,
)
from alto.learning.calendar import DEFAULT_SCHEDULER
from alto.midi import MidiInput
from alto.ui.diagrams.keyboard_styles import load_style as load_keyboard_style
from alto.ui.notation import load_style as load_notation_style
from alto.ui.practice.settings.exercise_settings import load_exercise_settings
from alto.ui.preferences.app_settings import load_metronome_click
from alto.ui.preferences.instrument_picker import (
    load_instrument,
    load_range_limit,
)
from alto.ui.store import (
    import_settings,
    int_value,
    store,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from PySide6.QtWidgets import QWidget

    from alto.exercises import Exercise
    from alto.ui.main_window import MainWindow
    from alto.ui.tools.anki_exporter import ExporterSession


def load_preferences() -> None:
    """
    Apply the saved preferences: each exercise's options, the
    instrument and whether exercises keep to its range, the metronome
    click, and the notation and keyboard styles.

    Examples
    --------
    >>> store().setValue("audio/instrument", "flute")
    >>> load_preferences()
    >>> sounds.instrument
    'flute'
    >>> store().remove("audio/instrument")
    >>> load_preferences()
    >>> sounds.instrument
    'piano'
    """
    load_exercise_settings()
    load_instrument()
    load_range_limit()
    load_metronome_click()
    load_notation_style()
    load_keyboard_style()


def remember_profile(profile: Profile) -> None:
    """
    Remember which profile was used, so the next launch can open with
    it.

    Parameters
    ----------
    profile : Profile
        The profile in use.

    Examples
    --------
    >>> remember_profile(Profile(7, name="Ada"))
    >>> int_value(
    ...     store(), key="profile/last", default=-1
    ... )
    7
    """
    store().setValue("profile/last", profile.id)


def remembered_profile(db: Database) -> Profile | None:
    """
    Look up the saved profile in the current database.

    Parameters
    ----------
    db : Database
        Database containing the learner profiles.

    Returns
    -------
    Profile or None
        The saved profile when its ID exists in this database.

    Examples
    --------
    >>> remembered_profile(Database()) is None
    True
    """
    return db.profile(int_value(store(), key="profile/last", default=-1))


def automatic_startup_profile(db: Database) -> Profile | None:
    """
    Find the profile Alto can open without prompting.

    Parameters
    ----------
    db : Database
        Practice database used for this launch.

    Returns
    -------
    Profile or None
        The remembered profile, or the sole profile if one exists.
        None means the learner must create or select a profile.

    Examples
    --------
    >>> db = Database()
    >>> automatic_startup_profile(db) is None
    True
    >>> ada = db.add_profile("Ada")
    >>> automatic_startup_profile(db) == ada
    True
    """
    last = remembered_profile(db)
    if last is not None:
        return last
    profiles = db.profiles()
    return profiles[0] if len(profiles) == 1 else None


class AppSession(QObject):
    """
    The state the application keeps while windows come and go.

    Attributes
    ----------
    learner : Learner or None
        Who is practicing, and their history; None practices without
        recording.
    midi_input : MidiInput or None
        The keyboard connection shared by the views, on Linux.
    exporter : ExporterSession or None
        Created the first time the user opens the Anki Exporter.
        Subsequent requests reuse it.
    profile_changed : Signal
        Emitted with the new `Profile` after a switch.
    settings_restored : Signal
        Emitted after the saved settings were replaced, by restoring
        the defaults or importing a backup.
    restart_failed : Signal
        Emitted with a message when a new copy of Alto could not be
        started.

    Examples
    --------
    >>> session = AppSession()
    >>> session.learner is None and session.midi_input is None
    True
    """

    profile_changed = Signal(object)
    settings_restored = Signal()
    restart_failed = Signal(str)

    def __init__(
        self,
        learner: Learner | None = None,
        *,
        midi_input: MidiInput | None = None,
        parent: QObject | None = None,
        on_profile_changed: Callable[[Profile], None] | None = None,
        on_restart_failed: Callable[[str], None] | None = None,
    ) -> None:
        """
        Start a session for a learner, with the saved preferences.

        Parameters
        ----------
        learner : Learner or None, default None
            Who is practicing. Without one, nothing is recorded.
        midi_input : MidiInput or None, default None
            The keyboard connection. It rereads the saved keyboard
            whenever the settings are restored. Keyword-only.
        parent : QObject or None, default None
            The object that owns the session, usually the application.
            Keyword-only.
        on_profile_changed : callable, optional
            Receive the active profile after a switch.
        on_restart_failed : callable, optional
            Receive the error message when restarting fails.

        Examples
        --------
        >>> AppSession(parent=None).parent() is None
        True
        """
        super().__init__(parent)
        self.learner = learner
        self.midi_input = midi_input
        self.exporter: ExporterSession | None = None
        load_preferences()
        if midi_input is not None:
            self.settings_restored.connect(midi_input.restore)
        if on_profile_changed is not None:
            self.profile_changed.connect(on_profile_changed)
        if on_restart_failed is not None:
            self.restart_failed.connect(on_restart_failed)

    def attach_window(
        self,
        window: MainWindow,
    ) -> AppSession:
        """
        Connect a window to this session.

        Parameters
        ----------
        window : MainWindow
            Window that displays profile changes and restart errors.

        Returns
        -------
        AppSession
            This session, ready for the window to store.
        """
        self.profile_changed.connect(window.show_active_profile)
        self.restart_failed.connect(window.show_restart_error)
        return self

    @property
    def profile_name(self) -> str | None:
        """
        The name of the profile practicing, for the application menu.

        Returns
        -------
        str or None
            The profile's name, or None when nothing is recorded.

        Examples
        --------
        >>> named = Database()
        >>> AppSession(
        ...     Learner(named, profile=named.add_profile("Ada"))
        ... ).profile_name
        'Ada'
        >>> AppSession().profile_name is None
        True
        """
        learner = self.learner
        return learner.profile.name if learner is not None else None

    def open_exporter(
        self,
        parent: QWidget,
        *,
        exercise: Exercise | None,
    ) -> None:
        """
        Open the active learner's Anki Exporter or raise its window.

        Parameters
        ----------
        parent : QWidget
            Window that displays any launch error.
        exercise : Exercise or None
            Current exercise to select when the exporter opens.
        """
        if self.exporter is None:
            from alto.ui.tools.anki_exporter import ExporterSession  # noqa: PLC0415

            self.exporter = ExporterSession()
        self.exporter.show(
            parent,
            learner=self.learner,
            exercise=exercise,
        )

    def sync_exporter_theme(
        self,
        key: str,
    ) -> None:
        """
        Forward a theme change to an open exporter.

        Parameters
        ----------
        key : str
            Selected theme key.
        """
        if self.exporter is not None:
            self.exporter.sync_theme(key)

    def _close_exporter(self) -> None:
        """Close the exporter if it has been used in this session."""
        if self.exporter is not None:
            self.exporter.close()

    def shutdown(self) -> None:
        """
        Release what the session holds outside Alto when the
        application quits: the MIDI keyboard's listener and the Anki
        Exporter.

        Examples
        --------
        >>> AppSession().shutdown()
        """
        self._close_exporter()
        if self.midi_input is not None:
            self.midi_input.disconnect_port()

    def switch_profile(self, profile: Profile) -> None:
        """
        Practice as another profile from now on, and open with it next
        time.

        Parameters
        ----------
        profile : Profile
            The profile to switch to.

        Examples
        --------
        >>> profiles = Database()
        >>> session = AppSession(
        ...     Learner(profiles, profile=profiles.add_profile("Ada"))
        ... )
        >>> ben = profiles.add_profile("Ben")
        >>> session.switch_profile(ben)
        >>> remembered_profile(profiles) == ben
        True
        """
        if self.learner is None:
            return
        self._close_exporter()  # it shows the previous profile's reviews
        self.learner.set_profile(profile)
        remember_profile(profile)
        self.profile_changed.emit(profile)

    def backup_imported(self) -> None:
        """
        Reopen the remembered profile from the restored history, apply
        the restored preferences, and announce them.

        Examples
        --------
        >>> restored = Database()
        >>> learner = Learner(
        ...     restored, profile=restored.add_profile("Ada")
        ... )
        >>> AppSession(learner).backup_imported()
        >>> learner.profile.name
        'Ada'
        """
        if self.learner is None:
            return
        self._close_exporter()  # it shows the replaced history
        db = self.learner.db
        self.learner.set_profile(remembered_profile(db) or db.profiles()[0])
        load_preferences()  # the backup's
        self.settings_restored.emit()

    def restore_defaults(self) -> None:
        """
        Put every preference back to its default and keep the practice
        history: the learner's scheduler and limits, the saved settings
        but for the profile and lessons, every exercise's options, and
        the sound and styles they set.

        Examples
        --------
        >>> from alto.learning import Database
        >>> reset = Database()
        >>> ada = Learner(reset, profile=reset.add_profile("Ada"))
        >>> ada.set_self_grading(True)
        >>> AppSession(ada).restore_defaults()
        >>> ada.self_grading
        False
        """
        learner = self.learner
        if learner is not None:
            learner.set_mode(DEFAULT_SCHEDULER)
            learner.set_self_grading(False)
            learner.set_speed_thresholds(easy=15, hard=15)
            learner.calendar.reset_limits(learner.profile.id)
        saved = store()
        import_settings(
            {
                key: saved.value(key)
                for key in saved.allKeys()
                if key.startswith(("profile/", "lessons/"))
            },
        )
        settings.reset_exercise_settings()
        load_preferences()  # what is left saved: the defaults
        sounds.stop_all()
        sounds.enabled = True
        self.settings_restored.emit()

    def restart(self, *, quit_on_failure: bool = False) -> bool:
        """
        Launch a fresh copy of Alto, then quit this one.

        Parameters
        ----------
        quit_on_failure : bool, default False
            Quit even if the new copy could not start, as when an
            uninstalled pack's files are already gone. Keyword-only.

        Returns
        -------
        bool
            Whether the new copy started.

        Examples
        --------
        >>> AppSession().restart()  # doctest: +SKIP
        True
        """
        arguments = (
            [] if updates.is_frozen() else ["-m", "alto"]
        )  # a packaged build is Alto itself, not Python
        started, _ = QProcess.startDetached(sys.executable, arguments)
        if not started:
            self.restart_failed.emit(
                "Open Alto again to finish uninstalling the plugin."
                if quit_on_failure
                else "Please restart Alto manually.",
            )
        if started or quit_on_failure:
            QApplication.quit()
        return started
