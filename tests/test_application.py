"""
The application session keeps who is practicing and the MIDI keyboard,
and tells the window when they change.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QObject
from PySide6.QtTest import QSignalSpy

from alto import settings
from alto.application import (
    AppSession,
    automatic_startup_profile,
    remember_profile,
    remembered_profile,
)
from alto.audio import sounds
from alto.learning import (
    Database,
    Learner,
    Profile,
)
from alto.midi import MidiInput
from alto.ui.store import store
from alto.ui.tools.anki_exporter import ExporterSession

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


@pytest.mark.parametrize("reuse", [False, True])
def test_window_handlers_receive_session_events_once(
    app: QApplication,
    reuse: bool,
) -> None:
    """
    Bind both handlers and preserve the running session's owner.

    Parameters
    ----------
    app : QApplication
        Owner of the session supplied at startup.
    reuse : bool
        Whether the window was given a running session.
    """
    window = QObject()
    existing = AppSession(parent=app) if reuse else None
    changed, failed = Mock(), Mock()
    session = AppSession.for_window(
        window,
        existing=existing,
        on_profile_changed=changed,
        on_restart_failed=failed,
    )
    if existing is not None:
        assert session is existing
        assert session.parent() is app
    else:
        assert session.parent() is window
    profile = Profile(1, name="Ada")
    session.profile_changed.emit(profile)
    session.restart_failed.emit("Restart failed")
    changed.assert_called_once_with(profile)
    failed.assert_called_once_with("Restart failed")


def test_automatic_startup_profile() -> None:
    """Check when startup can choose a profile automatically."""
    db = Database()
    store().setValue("profile/last", 999)
    assert automatic_startup_profile(db) is None
    ada = db.add_profile("Ada")
    assert automatic_startup_profile(db) == ada
    ben = db.add_profile("Ben")
    assert automatic_startup_profile(db) is None
    remember_profile(ben)
    assert automatic_startup_profile(db) == ben


def test_a_switch_is_remembered_and_announced(app: QApplication) -> None:
    """
    Check that switching profiles changes the learner, remembers the
    profile for the next launch and tells the window.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    db = Database()
    session = AppSession(Learner(db, profile=db.add_profile("Ada")))
    changed = QSignalSpy(session.profile_changed)
    ben = db.add_profile("Ben")
    session.switch_profile(ben)
    assert session.learner is not None and session.learner.profile == ben
    assert remembered_profile(db) == ben and changed.count() == 1


def test_without_a_learner_nothing_changes(app: QApplication) -> None:
    """
    Check that a session with nobody practicing ignores profile
    switches and restored backups.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    session = AppSession()
    changed = QSignalSpy(session.profile_changed)
    restored = QSignalSpy(session.settings_restored)
    session.switch_profile(Database().add_profile("Ada"))
    session.backup_imported()
    assert changed.count() == 0 and restored.count() == 0


def test_the_keyboard_follows_restored_settings_and_quits(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that restored settings make the keyboard reread its saved
    port, and that shutting down releases it.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Replaces the keyboard's methods for the length of the test.
    """
    restore, disconnect = Mock(), Mock()
    midi = MidiInput(app)
    monkeypatch.setattr(midi, "restore", restore)
    monkeypatch.setattr(midi, "disconnect_port", disconnect)
    db = Database()
    session = AppSession(
        Learner(db, profile=db.add_profile("Ada")),
        midi_input=midi,
        parent=app,
    )
    session.backup_imported()
    restore.assert_called_once_with()
    session.shutdown()
    disconnect.assert_called_once_with()
    session.deleteLater()


def test_the_exporter_closes_with_the_profile_and_on_quit(
    app: QApplication,
) -> None:
    """
    Check that the Anki Exporter is closed when another profile starts
    practicing, when a backup replaces the history, and when Alto quits,
    so it never shows reviews that are no longer current.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    db = Database()
    session = AppSession(Learner(db, profile=db.add_profile("Ada")))
    session.exporter = Mock(spec=ExporterSession)
    close = session.exporter.close
    session.switch_profile(db.add_profile("Ben"))
    assert close.call_count == 1
    session.backup_imported()
    assert close.call_count == 2
    session.shutdown()
    assert close.call_count == 3


def test_restoring_defaults_resets_every_exercise(app: QApplication) -> None:
    """
    Check that every exercise's settings object is listed for restoring,
    and that restoring the defaults resets them and the learner, then
    tells the keyboard and the window.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    shared = {
        name
        for name, value in vars(settings).items()
        if dataclasses.is_dataclass(value) and not isinstance(value, type)
    }
    assert shared == set(settings.EXERCISE_SETTINGS)
    db = Database()
    learner = Learner(db, profile=db.add_profile("Ada"))
    learner.set_self_grading(True)
    settings.circle.scheme = "midnight"
    session = AppSession(learner)
    restored = QSignalSpy(session.settings_restored)
    session.restore_defaults()
    assert not learner.self_grading and restored.count() == 1
    assert settings.circle == settings.CircleSettings()


def test_the_session_applies_saved_and_restored_preferences(
    app: QApplication,
) -> None:
    """
    Check that a new session applies the saved preferences, that
    restoring the defaults applies the defaults, and that an imported
    backup's preferences are applied before the window is told.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    store().setValue("audio/instrument", "flute")
    db = Database()
    session = AppSession(Learner(db, profile=db.add_profile("Ada")))
    assert sounds.instrument == "flute"
    session.restore_defaults()
    assert sounds.instrument == "piano"
    store().setValue("audio/instrument", "marimba")  # as a backup would
    heard: list[str] = []
    session.settings_restored.connect(
        lambda: heard.append(sounds.instrument),
    )
    session.backup_imported()
    assert heard == ["marimba"]
