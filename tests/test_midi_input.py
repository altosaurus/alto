"""MIDI source selection and pitch grading in music exercises."""

import os
import random
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
)

from alto import settings
from alto.application import AppSession
from alto.exercises.library import (
    ChordConstruction,
    IntervalConstruction,
    NoteConstruction,
    NoteNames,
    ScaleConstruction,
)
from alto.midi import MidiInput
from alto.theory.pitch import Note
from alto.ui.main_window import MainWindow
from alto.ui.midi_input import MidiSourcePicker
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.store import store


@pytest.mark.skipif(sys.platform != "linux", reason="ALSA sequencer input")
def test_play_interval(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """
    Deliver ALSA events through the source menu, grade a played note,
    and reuse the selected keyboard across exercises.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Override the device command for this exercise.
    tmp_path : Path
        Directory for the simulated ALSA sequencer.
    """
    program = tmp_path / "aseqdump"
    program.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = '-l' ]; then\n"
        "  echo '  0:0   System     Timer'\n"
        "  echo '128:0   VMPK       Output'\n"
        "else\n"
        "  exec cat\n"
        "fi\n",
    )
    program.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    midi = MidiInput(app)
    window = MainWindow(AppSession(midi_input=midi))
    window.show()
    window.open_exercise(IntervalConstruction)
    view = window.navigation.exercise_page
    assert view is not None
    window.open_settings()
    dialog = window.preferences.dialog
    assert dialog is not None
    (item,) = dialog.categories.findItems(
        "MIDI input",
        Qt.MatchFlag.MatchExactly,
    )
    dialog.categories.setCurrentItem(item)
    picker = dialog.findChild(MidiSourcePicker)
    assert picker is not None
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    app.processEvents()
    q = view.question
    q.construct, q.accept = Note.parse("D4"), ("G♭4",)
    assert picker.midi is midi
    view.hide()
    view._place_midi(66)
    assert view.session.total == 0
    view.show()
    view.controller.question = None
    view._place_midi(66)
    assert view.session.total == 0
    view.controller.question = q
    view._place_midi(54)
    assert view.session.correct == 0 and view.session.total == 1
    app.processEvents()
    view.next_question()
    q = view.question
    q.construct, q.accept = Note.parse("D4"), ("G♭4",)
    picker.showPopup()
    app.processEvents()
    assert not picker.view().window().mask().isEmpty()
    assert picker.currentText() == "Off"
    assert picker.itemText(1) == "VMPK Output (128:0)"
    picker.hidePopup()
    picker.setCurrentIndex(1)
    picker.activated.emit(1)
    assert picker.status.text() == "Listening to MIDI input 128:0."
    dialog.close()
    process = midi._process
    assert process.waitForStarted(1000)
    process.write(
        b"128:0 Note off 1, note 66\n"
        b"128:0 Note on 1, note 66, velocity 0\n"
        b"128:0 Control change 1, controller 2\n",
    )
    process.write(b"128:0 Note on 1, note 66, ")
    assert process.waitForReadyRead(2000)
    assert view.session.total == 1
    process.write(b"velocity 100\n")
    assert process.waitForReadyRead(2000)
    assert view.session.answered and (
        view.session.correct,
        view.session.total,
    ) == (1, 2)
    assert (
        q.placement_columns(Note.parse("Gb4"))
        == view.question_view.note_input.columns
    )
    process.write(b"  0:1 Port unsubscribed     128:0 -> 130:0\n")
    assert process.waitForReadyRead(2000)
    assert "disconnected" in midi.message
    window.open_settings()
    dialog = window.preferences.dialog
    assert dialog is not None
    (item,) = dialog.categories.findItems(
        "MIDI input",
        Qt.MatchFlag.MatchExactly,
    )
    dialog.categories.setCurrentItem(item)
    picker = dialog.findChild(MidiSourcePicker)
    assert picker is not None and picker.currentIndex() == 1
    assert "disconnected" in picker.status.text()
    picker.activated.emit(1)
    assert process.waitForStarted(1000)
    process.closeWriteChannel()
    assert process.waitForFinished(2000)
    assert "unavailable" in picker.status.text()
    picker.activated.emit(1)
    assert process.waitForStarted(1000)
    window.open_exercise(NoteConstruction)
    unsupported = window.navigation.exercise_page
    assert unsupported is not None
    midi.note_pressed.emit(66)
    assert unsupported.session.total == 0
    window.open_exercise(NoteNames)
    notes = window.navigation.exercise_page
    assert notes is not None and notes.question is not None
    midi.note_pressed.emit(notes.question.staff[0][0].midi)
    assert notes.session.correct == 1
    window.close()
    assert process.processId() != 0
    midi.disconnect_port()
    assert process.processId() == 0
    store().setValue("midi/source", "VMPK Output (127:0)")
    restored = MidiInput(app)
    assert restored.source == "VMPK Output (128:0)"
    assert restored._process.waitForStarted(1000)
    restored.disconnect_port()
    restored.restore()
    assert restored._process.waitForStarted(1000)
    restored.select("", port="")
    assert restored._process.processId() == 0
    assert store().value("midi/source") == ""


def test_unavailable_sources(app: QApplication) -> None:
    """
    Explain missing ALSA utilities, unavailable sequencers, and empty
    device lists in the menu.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    midi = MidiInput(app)
    picker = MidiSourcePicker(midi, status=QLabel())
    for failure, label in (
        (FileNotFoundError(), "Install alsa-utils"),
        (subprocess.TimeoutExpired("aseqdump", 1), "Could not list"),
    ):
        with patch("alto.midi.subprocess.run", side_effect=failure):
            picker._refresh()
            assert label in picker.status.text()
    with patch(
        "alto.midi.subprocess.run",
        return_value=subprocess.CompletedProcess(
            [],
            0,
            b" 0:0 System Timer\n",
        ),
    ):
        store().setValue("midi/source", "Missing (128:0)")
        midi.restore()
        picker._refresh()
        assert picker.currentText() == "Missing (128:0)"
        assert picker.status.text() == "No MIDI inputs found."
        picker.activated.emit(picker.currentIndex())
        assert midi._process.processId() == 0
        picker.activated.emit(0)
        assert not midi.source


@pytest.mark.skipif(sys.platform != "linux", reason="ALSA sequencer input")
@pytest.mark.parametrize(
    ("naming", "octave"),
    [("solfege", False), ("degrees", True)],
)
def test_identify_played_note(
    app: QApplication,
    naming: str,
    octave: bool,
) -> None:
    """
    Score a played note in the chosen naming system and respect the
    question's octave requirement.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    naming : str
        Naming system for the answer buttons.
    octave : bool
        Whether the written octave is required.
    """
    cfg = settings.note_names
    cfg.naming, cfg.require_octave = naming, octave
    cfg.key_signatures, cfg.minor_keys = set(), {0}
    midi = MidiInput(app)
    view = ExercisePage(NoteNames(), rng=random.Random(5), midi_input=midi)
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    q = view.question
    assert q is not None
    target = q.staff[0][0]
    if octave:
        view.control_area.answers.buttons[
            -1
        ].click()  # MIDI replaces an unfinished mouse answer.
    midi.note_pressed.emit(target.midi + (12 if octave else 1))
    assert (
        view.session.total == 1
        and view.session.missed
        and "Try again" in view.question_view.prompt.text()
    )
    midi.note_pressed.emit(target.midi + (0 if octave else 12))
    midi.note_pressed.emit(target.midi)
    assert (
        view.session.answered
        and view.session.attempts == 2
        and (view.session.correct, view.session.total) == (0, 1)
    )
    if octave:
        assert view.controller.pending["octave"] == str(target.octave)
    view.close()


@pytest.mark.skipif(sys.platform != "linux", reason="ALSA sequencer input")
def test_play_chord(app: QApplication) -> None:
    """
    Grade a chord played top to bottom on the shared MIDI input.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    midi = MidiInput(app)
    view = ExercisePage(
        ChordConstruction(),
        rng=random.Random(5),
        midi_input=midi,
    )
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    question = view.question
    assert question is not None and question.construct_scale
    for note in reversed(question.construct_scale):
        midi.note_pressed.emit(note.midi)
    assert view.session.correct == view.session.total == 1
    view.close()


@pytest.mark.skipif(sys.platform != "linux", reason="ALSA sequencer input")
@pytest.mark.parametrize("steps", [True, False])
def test_play_scale(app: QApplication, steps: bool) -> None:
    """
    Place and undo played notes, then grade the scale with the
    configured octave and step rules.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    steps : bool
        Ask for manual whole and half steps after the notes.
    """
    cfg = settings.scale_construction
    cfg.motion, cfg.keys, cfg.modes = "descending", {-6}, {"Major (Ionian)"}
    cfg.steps, cfg.octave = steps, steps
    midi = MidiInput(app)
    view = ExercisePage(
        ScaleConstruction(),
        rng=random.Random(5),
        midi_input=midi,
    )
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    q = view.question
    assert q is not None and q.construct_scale
    scale = q.construct_scale
    foreign = next(
        n
        for n in range(60, 72)
        if all(note.pitch_class != n % 12 for note in scale)
    )
    midi.note_pressed.emit(foreign)
    assert view.question_view.scale_input.notes[-1].midi == foreign
    view.control_area.answers.placement.undo_button.click()
    assert not view.question_view.scale_input.notes
    for note in scale:
        midi.note_pressed.emit(note.midi + (0 if steps else 12))
    assert [n.name for n in view.question_view.scale_input.notes] == [
        n.name for n in scale
    ]
    if steps:
        assert not view.session.answered and q.construct_steps
        midi.note_pressed.emit(60)
        assert not view.question_view.scale_input.steps
        for step in q.construct_steps:
            view.question_view.step_buttons[step].click()
            view.control_area.answers.placement.place_button.click()
        view.control_area.answers.placement.answer_button.click()
    assert (
        view.session.answered
        and view.session.total == view.session.correct == 1
    )
    view.close()
