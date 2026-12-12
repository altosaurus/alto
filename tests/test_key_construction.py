"""
The key signature construction exercise.

Building the key signature of a named key with buttons: the question,
the button picker, the exercise screen and the settings.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    Qt,
)
from PySide6.QtGui import (
    QKeyEvent,
    QWheelEvent,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QLabel

from alto import settings
from alto.exercises import REGISTRY
from alto.exercises.base import Question
from alto.exercises.library import (
    IntervalNames,
    KeySignatureConstruction,
    KeySignatures,
)
from alto.learning import (
    Database,
    Learner,
)
from alto.theory.scales import format_key_signature
from alto.ui import motion
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.key_signature_buttons import KeySignatureButtons
from alto.ui.practice.settings import exercise_settings as es
from alto.ui.practice.settings.key_signatures import KeySignatureSettingsPanel
from alto.ui.records.question_preview import QuestionPreview
from alto.ui.shell.home import (
    EXERCISE_ICONS,
    ExerciseCard,
)
from alto.ui.store import store

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


def questions(
    n: int = 200,
    *,
    seed: int = 1,
    **choose: object,
) -> list[Question]:
    """
    `n` questions made with these settings (clefs, modes, keys).

    Parameters
    ----------
    n : int
        How many questions.
    seed : int
        The random seed.
    choose : object
        Key construction settings to change before asking.

    Returns
    -------
    list of Question
        The questions.
    """
    for name, value in choose.items():
        setattr(settings.key_construction, name, value)
    rng = random.Random(seed)
    return [KeySignatureConstruction().generate(rng) for _ in range(n)]


def roll(
    picker: KeySignatureButtons,
    *,
    delta: int,
) -> None:
    """
    Turn the mouse wheel over the picker.

    Parameters
    ----------
    picker : KeySignatureButtons
        The picker.
    delta : int
        The wheel's angle delta: 120 is one notch up.
    """
    here = QPointF(100, 50)
    picker.wheelEvent(
        QWheelEvent(
            here,
            here,
            QPoint(0, 0),
            QPoint(0, delta),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        ),
    )


# -- the question
# ----------------------------------------------------------------------


def test_the_exercise_is_registered_in_scales_and_keys_and_is_silent() -> None:
    """
    Check that the exercise is registered under Scales & keys with its
    name, and makes no sound.
    """
    assert KeySignatureConstruction in REGISTRY
    assert KeySignatureConstruction.name == "Key Signature Construction"
    assert KeySignatureConstruction.category == KeySignatures.category
    assert KeySignatureConstruction.has_sound is False
    assert (
        "Key Signature Construction"
        in KeySignatureConstruction().instructions()
    )


def test_question_names_key_under_blank_staff_and_answer() -> None:
    """
    Check that a question names the key under a blank staff and that the
    answer is its signature.
    """
    for q in questions(
        100,
        modes={"Dorian"},
        clefs={"alto"},
        keys={2},
    ):
        assert (
            q.build_key and q.show_staff and q.staff == [] and q.choices == []
        )
        assert q.clef == "alto" and q.key == 2 and q.answer == "2 sharps"
        assert (
            q.caption == "E Dorian"
            and q.prompt == "Build the key signature of E Dorian."
        )
        assert q.explanation.endswith("E F♯ G A B C♯ D E")
        assert (
            q.check_built(2) and not q.check_built(-2) and not q.check_built(0)
        )


def test_by_default_major_and_minor_keys_come_in_treble_and_bass() -> None:
    """
    Check that by default major and minor keys come in the treble and
    bass clefs, across all fifteen signatures.
    """
    asked = questions(600)
    assert {q.clef for q in asked} == {"treble", "bass"}
    assert {q.key for q in asked} == set(range(-7, 8))
    assert {q.caption.split()[-1] for q in asked} == {"Major", "minor"}
    assert all(q.answer == format_key_signature(q.key) for q in asked)


def test_a_question_comes_back_as_a_question_to_build() -> None:
    """
    Check that a stored question is still one to build, and that an old
    stored question defaults to not building.
    """
    for q in questions(30):
        again = Question.from_dict(q.to_dict())
        assert (
            again == q and again.build_key and again.item_key() == q.item_key()
        )
    old = {
        k: v for k, v in questions(1)[0].to_dict().items() if k != "build_key"
    }
    assert not Question.from_dict(old).build_key


def test_the_two_key_exercises_keep_their_own_settings() -> None:
    """
    Check that key signature construction and identification keep
    separate settings.
    """
    before = KeySignatureConstruction().settings_signature()
    settings.key_signatures.modes = {"Dorian"}
    assert KeySignatureConstruction().settings_signature() == before
    settings.key_construction.modes = {"Dorian"}
    assert KeySignatureConstruction().settings_signature() != before


def test_the_preview_shows_the_signature_to_build(app: QApplication) -> None:
    """
    Check that the popup for a stored question shows the staff with its
    answer and the key's name.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    q = questions(1, keys={-3})[0]
    dialog = QuestionPreview("Key Signature Construction", question=q)
    text = " ".join(label.text() for label in dialog.findChildren(QLabel))
    assert dialog.grab().width() > 0 and "3 flats" in text
    assert (
        q.caption and q.prompt not in text
    )  # the key's name is on the staff, not above it


# -- the picker
# ----------------------------------------------------------------------


def test_picker_starts_at_natural_sign_and_keeps_to_seven_sharps(
    app: QApplication,
) -> None:
    """
    Check that the picker starts at no sharps or flats and cannot go
    beyond seven of either.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    picker = KeySignatureButtons()
    assert picker.value == 0
    picker.set_value(12)
    assert picker.value == 7
    picker.set_value(-12)
    assert picker.value == -7


def test_signature_button_layout_and_accessible_names(
    app: QApplication,
) -> None:
    """
    Check the symbol alignment and all fifteen accessible buttons.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    picker = KeySignatureButtons()
    picker.resize(picker.sizeHint())
    picker.show()
    buttons = picker.buttons
    labels = {label.text(): label for label in picker.findChildren(QLabel)}
    natural = buttons[0].geometry()
    sharp = buttons[1].geometry()
    flat = buttons[-1].geometry()
    assert buttons[0].text() == "♮" and natural.right() < sharp.left()
    assert (
        abs(natural.center().y() * 2 - sharp.center().y() - flat.center().y())
        <= 1
    )
    for sign, symbol in [(1, "♯"), (-1, "♭")]:
        row = [buttons[sign * n] for n in range(1, 8)]
        assert [b.text() for b in row] == list("1234567")
        assert all(
            a.geometry().right() < b.x()
            for a, b in zip(row, row[1:], strict=False)
        )
        assert row[-1].geometry().right() < labels[symbol].x()
        assert (
            row[-1].geometry().center().y()
            == labels[symbol].geometry().center().y()
        )
    for count, button in buttons.items():
        assert button.accessibleName() == format_key_signature(count)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        assert picker.value == count and button.isChecked()
        assert sum(b.isChecked() for b in buttons.values()) == 1


def test_the_mouse_wheel_moves_along_the_picker_through_the_natural_sign(
    app: QApplication,
) -> None:
    """
    Check that the wheel steps one number a notch, up for sharps and
    down for flats, passing through the natural sign.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    picker = KeySignatureButtons()
    seen: list[int] = []
    picker.changed.connect(seen.append)
    for _ in range(2):
        roll(picker, delta=120)
    for _ in range(4):
        roll(picker, delta=-120)
    assert seen == [1, 2, 1, 0, -1, -2]
    roll(picker, delta=60)  # half a notch is saved up, not lost
    assert picker.value == -2
    roll(picker, delta=60)
    assert picker.value == -1
    roll(picker, delta=120 * 30)
    assert picker.value == 7  # and it stops at seven sharps


def test_the_wheel_over_the_music_changes_the_count(
    app: QApplication,
) -> None:
    """
    Check that scrolling the staff adjusts its active picker.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(1))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    view.show()
    here = QPointF(5, 5)
    turn = QWheelEvent(
        here,
        here,
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    assert view.question_view.staff is not None
    assert (
        view.eventFilter(view.question_view.staff, turn) and picker.value == 1
    )
    picker.hide()
    assert (
        not view.eventFilter(view.question_view.staff, turn)
        and picker.value == 1
    )
    view.close()


def test_the_arrow_keys_change_the_count_too(app: QApplication) -> None:
    """
    Check that up and right add a sharp, and down and left a flat.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    picker = KeySignatureButtons()
    for key in (
        Qt.Key.Key_Up,
        Qt.Key.Key_Right,
        Qt.Key.Key_Down,
        Qt.Key.Key_Left,
        Qt.Key.Key_Left,
    ):
        picker.keyPressEvent(
            QKeyEvent(
                QEvent.Type.KeyPress,
                key,
                Qt.KeyboardModifier.NoModifier,
            ),
        )
    assert picker.value == -1
    assert not picker.move_selection("pageup")
    assert picker.value == -1


def test_a_locked_picker_ignores_the_mouse_the_wheel_and_the_keys(
    app: QApplication,
) -> None:
    """
    Check that a locked picker does not change.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    picker = KeySignatureButtons()
    picker.locked = True
    QTest.mouseClick(picker.buttons[4], Qt.MouseButton.LeftButton)
    roll(picker, delta=120)
    picker.keyPressEvent(
        QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_Up,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    assert picker.value == 0


def test_the_screen_shows_a_blank_staff_with_the_key_name_and_the_picker(
    app: QApplication,
) -> None:
    """
    Check that the screen shows a staff with no signature, the key's
    name on it, and the picker for submitting a signature.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    view.resize(900, 700)
    view.show()
    q = view.question
    assert q is not None
    assert (
        view.question_view.staff.isVisibleTo(view)
        and view.question_view.staff.key == 0
        and view.question_view.staff.columns == []
    )
    assert (
        view.question_view.staff.caption == q.caption
        and view.question_view.prompt.isHidden()
    )  # the name is in the music, not above it
    assert (
        picker.isVisibleTo(view)
        and picker.value == 0
        and not view.control_area.answers.placement.isVisibleTo(view)
    )
    staff = view.question_view.staff
    # the picker is centered under the staff, not at its left edge
    assert (
        abs(picker.geometry().center().x() - staff.geometry().center().x())
        <= 1
    )
    assert picker.x() > staff.x()
    assert (
        view.control_area.answers.buttons == []
        and view.question_view.editor is not None
    )


def test_other_exercises_do_not_show_the_picker(app: QApplication) -> None:
    """
    Check that an exercise that is not about building a key signature
    has no picker or answer button.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatures(), rng=random.Random(4))
    view.show()
    assert view.findChild(KeySignatureButtons) is None
    assert not view.control_area.answers.placement.answer_button.isVisibleTo(
        view,
    )


def test_picker_follows_the_question_type(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Add and retire the picker when one view switches question types.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Supply alternating construction and identification questions.
    """
    view = ExercisePage(KeySignatures(), rng=random.Random(4))
    choice = view.question
    assert choice is not None and view.findChild(KeySignatureButtons) is None
    build = KeySignatureConstruction().generate(random.Random(1))
    questions = iter((build, choice, build))
    monkeypatch.setattr(view.controller, "_pick_question", questions.__next__)
    view.next_question()
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    view.next_question()
    assert view.question_view.editor is None and picker.isHidden()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert view.findChild(KeySignatureButtons) is None
    view.next_question()
    assert isinstance(view.question_view.editor, KeySignatureButtons)
    assert view.question_view.editor.value == 0


def test_the_staff_follows_the_picker(app: QApplication) -> None:
    """
    Check that the staff shows the selected signature.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    q = view.question
    assert q is not None
    for value in (3, -5, 0, 7):
        picker.set_value(value)
        assert (
            view.question_view.staff.key == value
            and view.question_view.staff.caption == q.caption
            and view.question_view.staff.clef == q.clef
        )


def test_the_staff_keeps_its_width_whatever_signature_is_picked(
    app: QApplication,
) -> None:
    """
    Check that the staff is as wide with seven flats as with none, and
    that other exercises keep their own widths.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    view.resize(1400, 800)
    view.show()
    widths = set()
    for value in (0, 3, -7, 7, 1, -1, 0):
        picker.set_value(value)
        app.processEvents()
        widths.add(
            (
                view.question_view.staff.maximumWidth(),
                view.question_view.staff.sizeHint().width(),
                view.question_view.staff.width(),
            ),
        )
    assert len(widths) == 1
    other = ExercisePage(IntervalNames(), rng=random.Random(4))
    assert other.question_view.staff.key_room == 0


@pytest.mark.usefixtures("app")
@pytest.mark.parametrize("count", [-3, 0, 4])
def test_submit_on_signature_click(
    count: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Grade one click on flats, the natural sign, or sharps.

    Parameters
    ----------
    count : int
        Signed number of accidentals in the question.
    monkeypatch : pytest.MonkeyPatch
        Restrict the exercise to the signature under test.
    """
    monkeypatch.setattr(settings.key_construction, "keys", {count})
    view = ExercisePage(KeySignatureConstruction())
    panel = view.settings_panel
    panel.next_question_mode = "Wait"
    assert all(
        box.text() != "Submit on click"
        for box in panel.findChildren(QCheckBox)
    )
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    left = Qt.MouseButton.LeftButton
    correct = picker.buttons[count]
    q = view.question
    assert q is not None and q.key == count
    picker.reset()
    roll(picker, delta=120)
    picker.move_selection("home")
    QTest.mouseClick(picker, left, pos=QPoint(5, 135))
    QTest.mouseClick(correct, Qt.MouseButton.RightButton)
    assert view.session.total == 0
    QTest.mouseClick(correct, left)
    assert view.session.answered and view.session.correct == 1
    assert view.question is q and picker.locked
    QTest.mouseClick(correct, left)
    assert view.session.total == 1


@pytest.mark.usefixtures("app")
def test_wrong_picker_click_allows_a_retry() -> None:
    """Retry a wrong click with the Immediately pace."""
    view = ExercisePage(KeySignatureConstruction())
    panel = view.settings_panel
    panel.next_question_mode = "Immediately"
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    q = view.question
    assert q is not None
    wrong = -1 if q.key == 1 else 1
    QTest.mouseClick(
        picker.buttons[wrong],
        Qt.MouseButton.LeftButton,
    )
    assert view.session.missed and picker.locked
    motion.settle()
    QTest.mouseClick(
        picker.buttons[q.key],
        Qt.MouseButton.LeftButton,
    )
    motion.settle()
    assert view.question is not q
    assert view.session.total == 1 and view.session.correct == 0


def test_a_right_signature_is_scored_and_moves_on_with_no_sound(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that a right signature scores once, plays no tone and moves on
    to the next question.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Replaces settings, functions or attributes for the length of the
        test.
    """
    played = []
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(
        "alto.ui.practice.exercise_feedback.sounds.play_notes",
        lambda notes: played.append(notes),
    )
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(
        "alto.ui.practice.exercise_feedback.sounds.play_correct",
        lambda streak: played.append(streak),
    )
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    first = view.question
    assert first is not None
    picker.buttons[first.key].click()
    assert (
        view.session.answered
        and (view.session.correct, view.session.total, view.session.streak)
        == (1, 1, 1)
        and picker.locked
    )
    # A second press does not score again.
    picker.buttons[first.key].click()
    assert view.session.total == 1
    view.controller._advance.stop()
    view.next_question()
    assert (
        view.question is not first
        and not picker.locked
        and picker.value == 0
        and view.question_view.staff.key == 0
    )
    assert played == []


def test_wrong_signature_counts_against_first_try_and_picker(
    app: QApplication,
) -> None:
    """
    Check that a wrong signature fails the question, and then the picker
    goes back to the natural sign and can be tried again.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    q = view.question
    assert q is not None
    picker.buttons[q.key + 1 if q.key < 7 else q.key - 1].click()
    assert (
        view.session.missed
        and not view.session.answered
        and view.session.total == 1
        and view.session.correct == 0
        and view.session.streak == 0
    )
    assert picker.locked
    motion.settle()
    assert (
        not picker.locked
        and picker.value == 0
        and view.question_view.staff.key == 0
    )
    picker.buttons[q.key].click()
    assert (
        view.session.answered
        and view.session.total == 1
        and view.session.correct == 0
    )  # only the first try counts toward the score
    view.controller._advance.stop()


def test_every_try_is_recorded_with_the_signature_that_was_built(
    app: QApplication,
) -> None:
    """
    Check that the learner's history gets each attempt, naming the
    signature that was built.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    db = Database()
    learner = Learner(db, profile=db.add_profile("Ada"))
    view = ExercisePage(
        KeySignatureConstruction(),
        rng=random.Random(4),
        learner=learner,
    )
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    q = view.question
    assert q is not None
    wrong = q.key + 1 if q.key < 7 else q.key - 1
    picker.buttons[wrong].click()
    motion.settle()
    picker.buttons[q.key].click()
    view.controller._advance.stop()
    rows = db.conn.execute(
        "SELECT answer, correct FROM attempts ORDER BY id",
    ).fetchall()
    assert [(r[0], r[1]) for r in rows] == [
        (format_key_signature(wrong), 0),
        (format_key_signature(q.key), 1),
    ]


def test_a_changed_setting_gives_a_fresh_blank_question(
    app: QApplication,
) -> None:
    """
    Check that changing a setting replaces the question and puts the
    picker back to the natural sign.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    picker = view.question_view.editor
    assert isinstance(picker, KeySignatureButtons)
    picker.set_value(5)
    view.settings_panel.changed.emit()
    assert picker.value == 0 and view.question_view.staff.key == 0


# -- the home page and the settings
# ----------------------------------------------------------------------


def test_the_home_card_has_its_own_icon_and_its_name_fits(
    app: QApplication,
) -> None:
    """
    Check that the exercise has an icon of its own on the home page.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    assert (
        EXERCISE_ICONS["KeySignatureConstruction"]
        != EXERCISE_ICONS["KeySignatures"]
    )
    card = ExerciseCard(KeySignatureConstruction)
    assert card.toolTip() == KeySignatureConstruction.description


def test_the_settings_pane_saves_under_its_own_name(app: QApplication) -> None:
    """
    Check that the construction settings are edited, saved and loaded
    apart from the identification ones.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(4))
    pane = view.settings_panel
    assert (
        isinstance(pane, KeySignatureSettingsPanel)
        and pane.cfg is settings.key_construction
    )
    pane.modes.boxes["Dorian"].setChecked(True)
    pane.key_list.boxes[-6].setChecked(False)
    assert (
        "Dorian" in settings.key_construction.modes
        and -6 not in settings.key_construction.keys
    )
    assert "Dorian" in str(store().value("keyConstruction/modes")).split("|")
    assert (
        store().value("keySignatures/modes") is None
        and "Dorian" not in settings.key_signatures.modes
    )
    settings.key_construction.modes, settings.key_construction.keys = (
        {"Major (Ionian)"},
        set(range(-7, 8)),
    )
    es.load_key_construction()
    assert (
        "Dorian" in settings.key_construction.modes
        and -6 not in settings.key_construction.keys
    )
    assert settings.key_signatures.keys == set(range(-7, 8))
