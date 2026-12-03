"""Practice writing key signatures on the staff one sign at a time."""

import random
from inspect import signature
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QToolButton

from alto import settings
from alto.exercises.base import Question
from alto.exercises.library import OrderOfKeys
from alto.theory import key_signatures
from alto.theory.pitch import Note
from alto.ui import motion
from alto.ui.main_window import MainWindow
from alto.ui.notation import STYLES, staff_input
from alto.ui.notation import staff as printed_staff
from alto.ui.notation.staff import (
    BOTTOM_LINE,
    KEY_OFFSET,
    KEY_STEP,
    StaffWidget,
)
from alto.ui.notation.staff_input import SignatureInput
from alto.ui.practice.controls_panel import ControlsPanel
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.options_guide import OptionsGuide
from alto.ui.practice.settings.exercise_settings import load_order_of_keys
from alto.ui.practice.settings.key_signatures import KeySignatureSettingsPanel
from alto.ui.practice.settings.settings_menu import MenuRow


def test_help_controls_and_settings(app: QApplication) -> None:
    """
    Check the staff examples and settings in the exercise help.

    Parameters
    ----------
    app : QApplication
        Application displaying the help pane.
    """
    view = ExercisePage(OrderOfKeys())
    help_panel = view.help_panel
    switch = help_panel.switch
    assert switch is not None
    assert [button.text() for button in switch.buttons] == [
        "About",
        "Controls",
        "Options",
    ]
    switch.buttons[1].click()
    controls = help_panel.pages.currentWidget()
    assert isinstance(controls, ControlsPanel)
    preview, selection = controls.pictures
    assert isinstance(preview, SignatureInput)
    assert preview.notes == [
        Note.parse("F#5"),
    ] and preview.preview == Note.parse("C#5")
    assert (
        isinstance(selection, SignatureInput) and selection.selected_slot == 1
    )
    assert selection.remove_rect() is not None
    for picture in controls.pictures:
        assert picture.accessibleName()
        assert picture.testAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
        )
        assert picture.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert not picture.grab().isNull()
    assert {"P", "Return", "Shift+←", "Delete", "Backspace"} <= {
        cap.text() for cap in controls.keycaps
    }
    switch.buttons[2].click()
    guide = help_panel.pages.currentWidget()
    assert isinstance(guide, OptionsGuide)
    menu = view.settings_panel.stack.widget(0)
    assert menu is not None
    assert [name.text() for name in guide.names] == [
        row.title.text().removeprefix("<b>").removesuffix("</b>")
        for row in menu.findChildren(MenuRow)
    ]
    assert all(
        "Submit on click" not in label.text()
        for label in guide.findChildren(QLabel)
    )
    switch.buttons[0].click()
    view.close()


def test_generated_signatures() -> None:
    """
    Check all key names, written signs and octaves in both clefs,
    including after storage.
    """
    sharps = {"treble": "F5 C5 G5 D5 A4 E5 B4", "bass": "F3 C3 G3 D3 A2 E3 B2"}
    flats = {"treble": "B4 E5 A4 D5 G4 C5 F4", "bass": "B2 E3 A2 D3 G2 C3 F2"}
    keys = set()
    rng = random.Random(0)
    for _ in range(700):
        q = OrderOfKeys().generate(rng)
        keys.add((q.clef, q.caption))
        pitches = (sharps if q.key > 0 else flats)[q.clef].split()[
            : abs(q.key)
        ]
        glyph = "♯" if q.key > 0 else "♭"
        expected = (
            " ".join(letter + glyph + octave for letter, octave in pitches)
            or "No accidentals"
        )
        assert q.check(expected)
        assert Question.from_dict(q.to_dict()) == q
    assert len(keys) == 60


def test_impossible_signature_positions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Reject an engraving pattern that would put a sign outside the
    signature.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Supply a pattern that puts the second sharp a twelfth above the
        first.
    """
    monkeypatch.setattr(
        key_signatures,
        "_SHARP_PATTERNS",
        ((11, -3, -3, 4, -3, -3),),
    )
    with pytest.raises(
        ValueError,
        match="no key signature fits the treble clef",
    ):
        key_signatures.key_signature_positions("treble", sign=1)


def test_submit_edit_and_retry(app: QApplication) -> None:
    """
    Write a bass-clef signature by mouse, retry errors, and return to a
    blank question.

    Parameters
    ----------
    app : QApplication
        Application for sending staff clicks.
    """
    view = ExercisePage(OrderOfKeys(), rng=random.Random(7))
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    app.processEvents()
    placement = view.control_area.answers.placement
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput)
    assert (
        staff.key == 0
        and not staff.columns
        and not staff.notes
        and staff.caption == "B♭ major"
    )
    assert (
        view.question_view.staff is None
        and view.question_view.prompt.isHidden()
        and view.question_view.accidental_buttons[0].isHidden()
    )

    def click(pitch: str) -> None:
        """
        Click the line or space for a written pitch.

        Parameters
        ----------
        pitch : str
            The staff position, including its octave.
        """
        y = (
            staff.staff_bottoms()["bass"]
            - (Note.parse(pitch).diatonic - BOTTOM_LINE["bass"])
            * staff.GAP
            / 2
        )
        QTest.mouseClick(
            staff,
            Qt.MouseButton.LeftButton,
            pos=QPoint(90, round(y)),
        )

    view.question_view.accidental_buttons[-1].click()
    view.question_view.accidental_buttons[-1].click()
    assert staff.accidental == -1
    for pitches in (["B2"], ["E3", "B2"], ["B3", "E3"], ["B2", "E3", "A2"]):
        for pitch in pitches:
            click(pitch)
        placement.answer_button.click()
        assert (
            view.session.missed
            and not view.session.answered
            and not placement.answer_button.isEnabled()
        )
        assert "Try again" in view.question_view.place_status.text()
        for _ in pitches:
            placement.undo_button.click()
    view.question_view.key_action("right")
    assert staff.accidental == 1
    click("B2")
    click("E3")
    placement.answer_button.click()
    assert not view.session.answered
    placement.undo_button.click()
    placement.undo_button.click()
    view.question_view.key_action("left")
    click("B2")
    click("E3")
    placement.answer_button.click()
    assert (
        view.session.answered
        and staff.locked
        and view.session.total == 1
        and view.session.correct == 0
    )
    assert not view.control_area.next_button.isHidden()
    view.control_area.next_button.click()
    assert (
        not staff.notes
        and not staff.locked
        and placement.answer_button.isEnabled()
    )
    view.close()


def signature_point(staff: SignatureInput, *, slot: int, note: Note) -> QPoint:
    """
    Locate a written slot and staff pitch.

    Parameters
    ----------
    staff : SignatureInput
        Signature editor receiving input.
    slot : int
        Written column from zero to six.
    note : Note
        Staff line or space.

    Returns
    -------
    QPoint
        Click position at the current music size.
    """
    y = (
        staff.staff_bottoms()[staff.clef]
        - (note.diatonic - BOTTOM_LINE[staff.clef]) * staff.GAP / 2
    )
    x = staff.slot_left(slot) + KEY_STEP * staff.size_scale / 2
    return QPoint(round(x), round(y))


def test_edit_signature_by_slot(app: QApplication) -> None:
    """
    Revise and remove signs without moving their neighbors.

    Parameters
    ----------
    app : QApplication
        Dispatches toolbar and staff events.
    """
    view = ExercisePage(OrderOfKeys(), rng=random.Random(7))
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    app.processEvents()
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput)
    b, e = key_signatures.written_signature("bass", key=-2)
    actions = view.control_area.answers.placement
    left = Qt.MouseButton.LeftButton
    second = signature_point(staff, slot=1, note=e)
    first = signature_point(staff, slot=0, note=b)
    far_right = QPoint(staff.width() - 10, first.y())
    view.question_view.set_accidental(-1)
    QTest.mouseMove(staff, far_right)
    assert staff.preview == b
    view.question_view.key_action("next_slot")
    assert staff.selected_slot is None
    QTest.mouseClick(staff, left, pos=far_right)
    # The same horizontal position works for successive pitches.
    QTest.mouseClick(staff, left, pos=QPoint(far_right.x(), first.y()))
    assert staff.entered_signature()[:3] == [b, b, None]
    actions.answer_button.click()
    assert view.session.missed and not view.session.answered
    QTest.mouseClick(staff, left, pos=signature_point(staff, slot=1, note=b))
    QTest.mouseClick(staff, left, pos=QPoint(far_right.x(), second.y()))
    assert staff.entered_signature()[:3] == [b, e, None]
    staff.leaveEvent(QEvent(QEvent.Type.Leave))
    idle = staff.grab().toImage()
    QTest.mouseMove(staff, first)
    assert staff.preview is None
    assert staff.selected_slot is None
    assert staff.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert staff.grab().toImage() != idle
    staff.leaveEvent(QEvent(QEvent.Type.Leave))
    assert staff.cursor().shape() == Qt.CursorShape.ArrowCursor
    assert staff.grab().toImage() == idle
    QTest.mouseClick(staff, left, pos=first)
    cross = staff.remove_rect()
    assert cross is not None
    QTest.mouseMove(staff, cross.center().toPoint())
    assert staff.over_remove
    QTest.mouseClick(staff, left, pos=cross.center().toPoint())
    assert staff.cursor().shape() == Qt.CursorShape.ArrowCursor
    assert staff.entered_signature()[:3] == [None, e, None]
    actions.undo_button.click()
    assert staff.entered_signature()[:3] == [b, e, None]
    QTest.mouseClick(staff, left, pos=first)
    view.question_view.key_action("delete")
    assert staff.entered_signature()[:3] == [None, e, None]
    QTest.mouseClick(staff, Qt.MouseButton.RightButton, pos=second)
    assert staff.entered_signature()[1] == Note.parse("E#3")
    # Choosing the selected sign again does not create an Undo step.
    view.question_view.accidental_buttons[1].click()
    actions.undo_button.click()
    assert staff.entered_signature()[1] == e
    QTest.mouseClick(staff, Qt.MouseButton.RightButton, pos=second)
    view.question_view.accidental_buttons[-1].click()
    assert staff.entered_signature()[1] == e
    wheel = QWheelEvent(
        second,
        staff.mapToGlobal(second),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    staff.wheelEvent(wheel)
    assert staff.entered_signature()[1] == Note.parse("E#3")
    actions.undo_button.click()
    assert staff.entered_signature()[1] == e
    staff.leaveEvent(QEvent(QEvent.Type.Leave))
    view.question_view.set_accidental(-1)
    QTest.mouseClick(staff, left, pos=signature_point(staff, slot=0, note=b))
    QTest.mouseMove(staff, second)
    assert staff.cursor().shape() == Qt.CursorShape.PointingHandCursor
    actions.answer_button.click()
    assert view.session.answered and staff.locked
    assert staff.cursor().shape() == Qt.CursorShape.ArrowCursor
    staff.wheelEvent(wheel)
    assert not wheel.isAccepted()
    staff.place_next(b)
    staff.undo()
    QTest.mouseClick(staff, left, pos=far_right)
    assert staff.entered_signature()[:3] == [b, e, None]
    view.close()


def test_keyboard_edits_full_signature_and_protects_printed_slots(
    app: QApplication,
) -> None:
    """
    Navigate around fixed signs and revise a full signature.

    Parameters
    ----------
    app : QApplication
        Dispatches keyboard shortcuts.
    """
    view = ExercisePage(OrderOfKeys())
    view.show()
    view.activateWindow()
    assert QTest.qWaitForWindowActive(view)
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput)
    staff.reset_signature(
        "treble",
        key=7,
        caption="C♯ major",
        starting_slots=[1],
    )
    signs = key_signatures.written_signature("treble", key=7)
    view.question_view.set_accidental(1)
    for i, note in enumerate(signs):
        if i != 1:
            staff.place_next(note)
    fixed = signature_point(staff, slot=1, note=signs[1])
    QTest.mouseMove(staff, fixed)
    assert staff.cursor().shape() == Qt.CursorShape.ArrowCursor
    QTest.mouseClick(staff, Qt.MouseButton.RightButton, pos=fixed)
    QTest.keyClick(view, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    assert staff.selected_slot == 0 and staff.focus == signs[0]
    QTest.keyClick(view, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    assert staff.selected_slot == 2
    QTest.keyClick(view, Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
    assert staff.selected_slot == 0
    QTest.keyClick(view, Qt.Key.Key_Up)
    view.control_area.answers.placement.place_button.click()
    assert staff.entered_signature() == [Note.parse("G#5"), *signs[1:]]
    view.control_area.answers.placement.undo_button.click()
    assert staff.entered_signature() == signs
    view.close()


@pytest.mark.parametrize("seed", [20, 9])
def test_keyboard_entry_and_blank_signature(
    app: QApplication,
    seed: int,
) -> None:
    """
    Submit a sharp signature using keyboard controls or submit a
    correctly empty signature.

    Parameters
    ----------
    app : QApplication
        Application for dispatching shortcuts.
    seed : int
        Selects a sharp or empty signature.
    """
    view = ExercisePage(OrderOfKeys(), rng=random.Random(seed))
    view.settings_panel.next_question_mode = "Wait"
    view.show()
    view.activateWindow()
    assert QTest.qWaitForWindowActive(view)
    view.setFocus()
    app.processEvents()
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput) and view.question
    if view.question.key:
        QTest.mouseMove(
            staff,
            QPoint(90, round(staff.staff_bottoms()[staff.clef])),
        )
        for word in view.question.answer.split():
            note = Note.parse(word.replace("♯", "#"))
            here = staff.caret_start() if staff.caret is None else staff.caret
            delta = note.diatonic - here
            for _ in range(abs(delta)):
                QTest.keyClick(
                    view,
                    Qt.Key.Key_Up if delta > 0 else Qt.Key.Key_Down,
                )
            assert staff.preview == note
            assert not staff.grab().isNull()
            QTest.keyClick(view, Qt.Key.Key_P)
            QTest.qWait(
                160,
            )  # Qt animates buttons activated through their shortcut.
        assert len(staff.notes) == abs(view.question.key)
        assert (
            not view.control_area.answers.placement.place_button.isEnabled()
            and "Seven signs placed" in view.question_view.place_status.text()
        )
    QTest.keyClick(view, Qt.Key.Key_Return)
    QTest.qWait(160)
    assert view.session.answered and view.session.correct == 1
    view.close()


@pytest.mark.parametrize("scale", [0.5, 1.0, 1.4, 2.0])
@pytest.mark.parametrize("key", [-2, 2])
@pytest.mark.parametrize("font", ["finalemaestro", "noto", "bravura"])
def test_placed_signs_match_printed_signature(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    font: str,
    key: int,
    scale: float,
) -> None:
    """
    Compare the completed signature with Alto’s printed one at the same
    size.

    Parameters
    ----------
    app : QApplication
        Application for rendering widgets.
    monkeypatch : pytest.MonkeyPatch
        Record the signs each widget sends to the shared renderer.
    font : str
        Notation font to draw.
    key : int
        Two flats or two sharps.
    scale : float
        Music size relative to the default staff.
    """
    editor, printed = SignatureInput(), StaffWidget()
    editor.notation_style = printed.notation_style = next(
        style for style in STYLES if style.key == font
    )
    editor.set_music_scale(scale)
    printed.set_music_scale(scale)
    caption = "D major" if key > 0 else "B♭ major"
    first, second = key_signatures.written_signature("treble", key=key)
    editor.reset_scale("treble", slots=7, caption=caption)
    printed.show_notes([], clef="treble", key=key, caption=caption)
    editor.resize(400, 330)
    printed.resize(editor.size())
    render_sign = printed_staff.draw_signature_sign
    default_size = signature(render_sign).parameters["size"].default
    draw_sign = Mock(wraps=render_sign)
    monkeypatch.setattr(printed_staff, "draw_signature_sign", draw_sign)
    monkeypatch.setattr(staff_input, "draw_signature_sign", draw_sign)
    printed.grab()
    # The printed staff supplies the default glyph size explicitly.
    # Compare the engraving inputs independently of the widget painter.
    expected = [call.kwargs for call in draw_sign.call_args_list]
    assert len(expected) == 2
    draw_sign.reset_mock()
    blank = editor.grab().toImage()
    draw_sign.assert_not_called()
    editor.place_next(first)
    editor.place_next(second)
    complete = editor.grab().toImage()
    placed = [
        {"size": default_size, **call.kwargs}
        for call in draw_sign.call_args_list
    ]
    assert placed == expected

    editor.reset_signature(
        "treble",
        key=key,
        caption=caption,
        starting_slots=[1],
    )
    partial = editor.grab().toImage()
    x = round(editor.side + KEY_OFFSET * editor.size_scale)
    width = round(KEY_STEP * editor.size_scale)
    assert partial.copy(x, 0, width, partial.height()) == blank.copy(
        x,
        0,
        width,
        partial.height(),
    )
    assert complete.copy(x, 0, width, complete.height()) != blank.copy(
        x,
        0,
        width,
        blank.height(),
    )
    second_slot = partial.copy(x + width, 0, width, partial.height())
    assert second_slot != blank.copy(x + width, 0, width, blank.height())
    editor.place_next(first)
    assert editor.grab().toImage() == complete


def test_settings_filter_and_restore_questions(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Edit all three submenus and restore their selections into a fresh
    configuration.

    Parameters
    ----------
    app : QApplication
        Application for the exercise and its settings menu.
    monkeypatch : pytest.MonkeyPatch
        Replace the in-memory settings to simulate restarting Alto.
    """
    exercise = OrderOfKeys()
    view = ExercisePage(exercise, rng=random.Random(4))
    view.show()
    view.toolbar.gear.click()
    pane = view.settings_panel
    assert isinstance(pane, KeySignatureSettingsPanel)
    assert exercise.settings_signature() == ""
    for index, (row, title, boxes, wanted) in enumerate(
        (
            (pane.clefs_row, "Clefs", pane.boxes.values(), pane.boxes["alto"]),
            (
                pane.modes_row,
                "Scales",
                pane.modes.boxes.values(),
                pane.modes.boxes["Dorian"],
            ),
            (
                pane.keys_row,
                "Key Signatures",
                pane.key_list.boxes.values(),
                pane.key_list.boxes[-2],
            ),
        ),
        start=1,
    ):
        assert row.accessibleName() == title
        previous = view.question
        row.click()
        motion.settle()
        assert pane.stack.currentIndex() == index and view.question is previous
        wanted.setChecked(True)
        for box in boxes:
            if box is not wanted:
                box.setChecked(False)
        page = pane.stack.currentWidget()
        assert page is not None
        back = next(
            button
            for button in page.findChildren(QToolButton)
            if button.text() == "‹ Back"
        )
        previous = view.question
        back.click()
        motion.settle()
        assert pane.stack.currentIndex() == 0 and view.question is previous
    assert (
        pane.clef_pictures.clefs == ["alto"]
        and pane.modes_row.value.text() == "1 of 7"
    )
    assert view.question and (
        view.question.clef,
        view.question.caption,
        view.question.answer,
    ) == ("alto", "C Dorian", "B♭3 E♭4")
    assert (
        view.question_view.scale_input.key == 0
        and view.question_view.scale_input.caption == "C Dorian"
    )
    selected = exercise.settings_signature()
    assert (
        selected and settings.key_signatures == settings.KeySignatureSettings()
    )
    assert settings.key_construction == settings.KeyConstructionSettings()
    with monkeypatch.context() as restart:
        restart.setattr(
            settings,
            "order_of_keys",
            settings.OrderOfKeysSettings(),
        )
        window = MainWindow()
        window.open_exercise(OrderOfKeys)
        reopened = window.browser.stack.currentWidget()
        assert (
            isinstance(reopened, ExercisePage)
            and reopened.question == view.question
        )
        assert exercise.settings_signature() == selected
        window.preferences.restore_defaults()
        assert (
            settings.order_of_keys == settings.OrderOfKeysSettings()
            and exercise.settings_signature() == ""
        )


def test_random_starting_slots_match_selected_counts() -> None:
    """
    Sample compatible sharp and flat keys and reproduce each random set
    of givens from its stored question.
    """
    cfg = settings.order_of_keys
    cfg.clefs, cfg.modes, cfg.keys = (
        {"treble"},
        {"Dorian"},
        {-7, -3, -1, 0, 1, 4},
    )
    exercise = OrderOfKeys()
    blank_signature = exercise.settings_signature()
    cfg.starting_accidentals = {-3, 2}
    assert exercise.settings_signature() != blank_signature
    rng = random.Random(17)
    seen = {}
    for _ in range(150):
        q = exercise.generate(rng)
        given = tuple(q.starting_slots)
        assert len(given) == (3 if q.key < 0 else 2)
        assert given == tuple(sorted(set(given))) and all(
            0 <= slot < abs(q.key) for slot in given
        )
        assert Question.from_dict(q.to_dict()) == q
        seen.setdefault(q.key, {})[given] = q.item_key()
    assert seen.keys() == {-7, -3, 4}
    assert len(seen[4]) == len(set(seen[4].values())) == 6
    cfg.starting_accidentals = {0}
    assert exercise.settings_signature() == blank_signature
    data = exercise.generate(rng).to_dict()
    data.pop("starting_slots")
    assert Question.from_dict(data).starting_slots == []


def test_fill_gaps_and_undo(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Draw fixed signs between editable slots, undo an entry, and grade
    the completed signature.

    Parameters
    ----------
    app : QApplication
        Application for rendering the staff.
    monkeypatch : pytest.MonkeyPatch
        Choose the same two given slots each time the question is
        opened.
    """
    cfg = settings.order_of_keys
    cfg.keys, cfg.clefs, cfg.modes, cfg.starting_accidentals = (
        {-4},
        {"treble"},
        {"Major (Ionian)"},
        {-2},
    )
    exercise = OrderOfKeys()
    q = exercise.generate(random.Random(1))
    q.starting_slots = [1, 3]
    monkeypatch.setattr(exercise, "generate", lambda rng: q)
    view = ExercisePage(exercise)
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput)
    view.settings_panel.next_question_mode = "Wait"
    b, e, a, d = [Note.parse(n) for n in ("Bb4", "Eb5", "Ab4", "Db5")]
    assert staff.entered_signature() == [None, e, None, d, None, None, None]
    assert (
        staff.accidental == -1
        and not view.control_area.answers.placement.undo_button.isEnabled()
    )
    staff.place_next(a)
    view.control_area.answers.placement.answer_button.click()
    assert view.session.missed and not view.session.answered
    view.control_area.answers.placement.undo_button.click()
    assert staff.entered_signature() == [None, e, None, d, None, None, None]
    staff.place_next(b)
    staff._redraw(a)
    assert staff.preview == a and not staff.grab().isNull()
    staff.place_next(a)
    assert (
        staff.entered_signature() == [b, e, a, d, None, None, None]
        and not staff.complete
    )
    view.control_area.answers.placement.answer_button.click()
    assert view.session.answered
    view.control_area.next_button.click()
    assert staff.entered_signature() == [None, e, None, d, None, None, None]


@pytest.mark.parametrize("start", [0, 3, 6])
def test_seventh_sharp_in_six_sharp_key(start: int, app: QApplication) -> None:
    """
    Accept a seventh sign as input, grade it on submission, and let Undo
    restore the correct six.

    Parameters
    ----------
    start : int
        Number of sharps supplied on the staff.
    app : QApplication
        Shared Qt application.
    """
    cfg = settings.order_of_keys
    cfg.keys, cfg.starting_accidentals = {6}, {start}
    view = ExercisePage(OrderOfKeys(), rng=random.Random(10))
    staff = view.question_view.scale_input
    assert isinstance(staff, SignatureInput) and view.question
    signs = key_signatures.written_signature(view.question.clef, key=7)
    for i, sign in enumerate(signs):
        if i not in view.question.starting_slots:
            assert view.control_area.answers.placement.place_button.isEnabled()
            staff.place_next(sign)
    assert (
        staff.entered_signature() == signs
        and not view.control_area.answers.placement.place_button.isEnabled()
    )
    assert not view.session.missed
    view.control_area.answers.placement.answer_button.click()
    assert view.session.missed and not view.session.answered
    view.control_area.answers.placement.undo_button.click()
    assert staff.entered_signature() == [*signs[:6], None]
    view.control_area.answers.placement.answer_button.click()
    assert view.session.answered


@pytest.mark.parametrize("count", [-7, 7])
def test_fully_given_signature(count: int, app: QApplication) -> None:
    """
    Submit seven starting signs without entering or undoing any.

    Parameters
    ----------
    count : int
        Seven flats or seven sharps.
    app : QApplication
        Shared Qt application.
    """
    cfg = settings.order_of_keys
    cfg.starting_accidentals = {count}
    view = ExercisePage(OrderOfKeys())
    assert (
        view.question
        and view.question.key == count
        and view.question.starting_slots == list(range(7))
    )
    assert (
        not view.control_area.answers.placement.place_button.isEnabled()
        and not view.control_area.answers.placement.undo_button.isEnabled()
    )
    view.control_area.answers.placement.answer_button.click()
    assert view.session.correct == 1 and view.session.answered


def test_starting_accidentals_menu(app: QApplication) -> None:
    """
    Check submenu geometry, persistence and compatibility when the
    eligible keys change.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    view = ExercisePage(OrderOfKeys())
    view.resize(950, 700)
    view.show()
    view.toolbar.gear.click()
    pane = view.settings_panel
    assert isinstance(pane, KeySignatureSettingsPanel)
    pane.starts_row.click()
    QTest.qWait(350)
    boxes = pane.starts_list.boxes
    assert (
        boxes[0].text() == "0"
        and boxes[0].isChecked()
        and not boxes[0].isEnabled()
    )
    assert (
        boxes[0].mapToGlobal(QPoint()).y()
        < boxes[-1].mapToGlobal(QPoint()).y()
    )
    for n in range(1, 8):
        assert (
            boxes[n].isVisible()
            and boxes[-n].text() == f"{n} ♭"
            and boxes[n].text() == f"{n} ♯"
        )
        flat, sharp = (
            boxes[-n].mapToGlobal(QPoint()),
            boxes[n].mapToGlobal(QPoint()),
        )
        assert flat.y() == sharp.y() and flat.x() < sharp.x()
        if n > 1:
            assert sharp.y() > boxes[n - 1].mapToGlobal(QPoint()).y()
    boxes[3].click()
    boxes[0].click()
    assert (
        pane.starts_row.value.text() == "3 ♯"
        and view.question
        and len(view.question.starting_slots) == 3
    )
    cfg = settings.order_of_keys
    cfg.starting_accidentals = {0}
    load_order_of_keys()
    assert cfg.starting_accidentals == {3}
    for k in range(3, 8):
        pane.key_list.boxes[k].setChecked(False)
    assert cfg.starting_accidentals == {0} and not boxes[3].isEnabled()
    assert view.question and not view.question.starting_slots
