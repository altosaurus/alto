"""Tests for playing the on-screen keyboard, in lessons and alone."""

from __future__ import annotations

import random
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alto.audio import sounds
from alto.lessons.pitches_and_notes import (
    PITCHES_AND_NOTES,
    find_white_key,
)
from alto.ui.diagrams.keyboard import (
    KeyboardWidget,
    key_name,
)
from alto.ui.lessons.lesson import StepView


@pytest.fixture
def played(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """
    Catch the notes the keyboard plays instead of sounding them.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Replaces the audio output.

    Returns
    -------
    Mock
        Called with each MIDI number played.
    """
    play = Mock()
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(sounds, "play_midi", play)
    return play


def keyboard_at_size() -> KeyboardWidget:
    """
    Build a playable keyboard from C4 to C5 at a fixed size.

    Returns
    -------
    KeyboardWidget
        The keyboard, shown.
    """
    keyboard = KeyboardWidget()
    keyboard.show_key(None, span=(60, 72))
    keyboard.set_playable(True)
    keyboard.resize(400, 300)
    keyboard.show()
    return keyboard


def point_on(keyboard: KeyboardWidget, midi: int) -> QPoint:
    """
    Find a point on a key, searching from the bottom of the keyboard
    up, so a white key is found low down.

    Parameters
    ----------
    keyboard : KeyboardWidget
        The keyboard.
    midi : int
        The key.

    Returns
    -------
    QPoint
        A point on that key, in the keyboard's coordinates.

    Raises
    ------
    AssertionError
        If the key is not on the keyboard.
    """
    for y in range(keyboard.height() - 1, 0, -2):
        for x in range(0, keyboard.width(), 2):
            if keyboard.key_at(QPointF(x, y)) == midi:
                return QPoint(x + 1, y - 4)
    raise AssertionError(midi)


def test_a_playable_keyboard_sounds_and_announces_each_clicked_key(
    app: QApplication,
    played: Mock,
) -> None:
    """
    Check that a click plays the key under it and lights it while held,
    that a drag plays each new key, and that a click off the keys or on
    a keyboard that is not playable does nothing.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    played : Mock
        The notes played.
    """
    keyboard = keyboard_at_size()
    # only Tab reaches it, so a click leaves focus where it was
    assert keyboard.focusPolicy() == Qt.FocusPolicy.TabFocus
    heard: list[int] = []
    keyboard.key_pressed.connect(heard.append)
    QTest.mousePress(
        keyboard,
        Qt.MouseButton.LeftButton,
        pos=point_on(keyboard, 61),
    )
    assert heard == [61] and keyboard._lit() == {61}
    QTest.mouseMove(keyboard, point_on(keyboard, 64))
    QTest.mouseRelease(
        keyboard,
        Qt.MouseButton.LeftButton,
        pos=point_on(keyboard, 64),
    )
    assert [c.args[0] for c in played.call_args_list] == [61, 64]
    assert heard == [61]  # a drag plays, but only a press answers
    assert keyboard._lit() == set()
    QTest.mousePress(keyboard, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))
    QTest.mousePress(
        keyboard,
        Qt.MouseButton.RightButton,
        pos=point_on(keyboard, 60),
    )
    QTest.mouseMove(keyboard, point_on(keyboard, 62))  # nothing held
    keyboard.set_playable(False)
    QTest.mousePress(
        keyboard,
        Qt.MouseButton.LeftButton,
        pos=point_on(keyboard, 60),
    )
    assert heard == [61] and played.call_count == 2
    assert keyboard.focusPolicy() == Qt.FocusPolicy.NoFocus
    keyboard.close()


@pytest.mark.usefixtures("played")
def test_the_arrows_choose_a_key_and_space_plays_it(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that a focused keyboard moves between keys with the arrows,
    stays within its range, plays the chosen key with Space or Return,
    and names it for a screen reader.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Gives the keyboard focus, which an offscreen window never gets.
    """
    keyboard = keyboard_at_size()
    heard: list[int] = []
    keyboard.key_pressed.connect(heard.append)
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(keyboard, "hasFocus", lambda: True)
    QApplication.sendEvent(
        keyboard,
        QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason),
    )
    assert keyboard.accessibleDescription().startswith("C4 chosen")
    assert keyboard._keys_in_use  # the outline shows
    keyboard.grab()  # draws the outline on middle C
    QTest.keyClick(keyboard, Qt.Key.Key_Right)
    assert keyboard.focus_key == 61
    assert keyboard.accessibleDescription().startswith("C♯4 or D♭4")
    keyboard.grab()  # the outline on a black key
    QTest.mouseClick(
        keyboard,
        Qt.MouseButton.LeftButton,
        pos=point_on(keyboard, 64),
    )
    assert not keyboard._keys_in_use  # a click leaves no outline behind
    assert heard == [64]
    heard.clear()
    QTest.keyClick(keyboard, Qt.Key.Key_Left)
    QTest.keyClick(keyboard, Qt.Key.Key_Right)
    assert keyboard._keys_in_use and keyboard.focus_key == 64
    keyboard.focus_key = 61
    QTest.keyClick(keyboard, Qt.Key.Key_Space)
    assert heard == [61] and keyboard._lit() == {61}
    keyboard._tap.timeout.emit()  # the moment passes
    assert keyboard._lit() == set()
    for _ in range(20):
        QTest.keyClick(keyboard, Qt.Key.Key_Left)
    assert keyboard.focus_key == 60  # no lower than the lowest key
    QTest.keyClick(keyboard, Qt.Key.Key_Return)
    QTest.keyClick(keyboard, Qt.Key.Key_A)  # not a key the keyboard uses
    assert heard == [61, 60]
    QApplication.sendEvent(keyboard, QFocusEvent(QEvent.Type.FocusOut))
    keyboard.set_playable(False)
    QApplication.sendEvent(
        keyboard,
        QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason),
    )
    assert not keyboard._keys_in_use
    QTest.keyClick(keyboard, Qt.Key.Key_Space)
    assert heard == [61, 60]
    keyboard.close()


def test_key_at_finds_white_and_black_keys_and_nothing_beside_them(
    app: QApplication,
) -> None:
    """
    Check where the keys are found, including under the bracket that
    labels middle C.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    keyboard = KeyboardWidget(label_middle_c=True)
    keyboard.show_key(None, span=(60, 72))
    keyboard.resize(400, 300)
    above = keyboard.key_at(QPointF(keyboard.width() / 2, 2))
    below = keyboard.key_at(QPointF(keyboard.width() / 2, keyboard.height()))
    assert above is None and below is None  # the bracket and the frame
    for midi in (60, 61, 66, 72):
        assert keyboard.key_at(QPointF(point_on(keyboard, midi))) == midi
    assert key_name(70) == "A♯4 or B♭4"


@pytest.mark.usefixtures("played")
def test_a_lesson_question_is_answered_by_playing_a_key(
    app: QApplication,
) -> None:
    """
    Check that the new Pitches and Notes step asks for a key, praises
    the right one and lights it, gives the answer away after two wrong
    keys, and lets the keyboard keep sounding afterwards.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    step = PITCHES_AND_NOTES.steps[2]
    assert step.playable_keyboard and step.make_task is find_white_key
    view = StepView(step, rng=random.Random(1))
    keyboard = view.keyboard
    task = view.task
    assert keyboard is not None and task is not None and keyboard.playable
    right = min(task.keys)
    keyboard.key_pressed.emit(right)
    assert "Right." in view.feedback.text()
    assert keyboard.highlight == right
    keyboard.key_pressed.emit(right + 2)  # over: only sounds now
    assert "Right." in view.feedback.text()
    view.again.click()
    assert keyboard.highlight is None  # the last answer is taken away
    task = view.task
    assert task is not None
    wrong = 61 if 61 not in task.keys else 63
    keyboard.key_pressed.emit(wrong)
    assert "Not quite." in view.feedback.text()
    keyboard.key_pressed.emit(wrong)
    assert "Here it is." in view.feedback.text()
    assert keyboard.highlight == min(task.keys)


@pytest.mark.usefixtures("played")
def test_the_octave_step_can_be_played_without_a_question(
    app: QApplication,
) -> None:
    """
    Check that the octave step's keyboard can be played, and that
    playing it asks nothing.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    step = PITCHES_AND_NOTES.steps[3]
    assert step.title == "Octaves and note names" and step.playable_keyboard
    view = StepView(step)
    assert view.keyboard is not None and view.task is None
    view.keyboard.key_pressed.emit(72)
    assert not view.feedback.text()


def test_every_white_key_question_names_a_key_in_the_lesson_range() -> None:
    """Check each letter's key, and its explanation's grammar."""
    seen = {}
    for seed in range(60):
        task = find_white_key(random.Random(seed))
        seen[task.prompt] = task
    assert len(seen) == 6
    for task in seen.values():
        (midi,) = task.keys
        assert 62 <= midi <= 71
    d = next(task for prompt, task in seen.items() if "<b>D</b>" in prompt)
    assert d.explanation == "D is 1 white key to the right of C."
