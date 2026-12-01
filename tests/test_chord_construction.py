"""
The chord construction exercise.

Placing the notes of a chord, named by its symbol, on a blank staff:
the question, the stacked staff that takes the notes, the exercise
screen and the settings.
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    Qt,
)
from PySide6.QtGui import (
    QMouseEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QRadioButton,
)

from alto import settings
from alto.exercises import REGISTRY
from alto.exercises.base import Question
from alto.exercises.library import (
    ARPEGGIO_WINDOWS,
    CHORD_SYMBOLS,
    ChordConstruction,
    chord_symbol,
)
from alto.learning import (
    Database,
    Learner,
)
from alto.theory.pitch import Note
from alto.theory.scales import (
    CHORDS,
    build,
)
from alto.ui import motion
from alto.ui.notation.staff_input import (
    BOTTOM_LINE,
    FLASH,
    PREVIEW,
    SELECTED,
    ScaleInput,
)
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.settings import exercise_settings as es
from alto.ui.practice.settings.chord_construction import (
    ChordConstructionSettingsPanel,
)
from alto.ui.records.question_preview import QuestionPreview
from alto.ui.shell.home import (
    EXERCISE_ICONS,
    ExerciseCard,
)
from alto.ui.store import store
from test_scale_construction import click

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


def questions(
    n: int = 200,
    *,
    seed: int = 1,
    **choose: object,
) -> list[Question]:
    """
    `n` questions made with these settings (clefs, types).

    Parameters
    ----------
    n : int
        How many questions.
    seed : int
        The random seed. Keyword-only.
    choose : object
        Chord construction settings to change before asking.

    Returns
    -------
    list of Question
        The questions.
    """
    for name, value in choose.items():
        setattr(settings.chord_construction, name, value)
    rng = random.Random(seed)
    return [ChordConstruction().generate(rng) for _ in range(n)]


def place_chord(view: ExercisePage, *, notes: list[Note]) -> None:
    """
    Place notes on the exercise screen the way a learner does: choose
    the next note's sign with the buttons, then click its line or space.

    Parameters
    ----------
    view : ExercisePage
        The screen.
    notes : list of Note
        The notes to place, in the order given. Keyword-only.
    """
    staff = view.question_view.scale_input
    for note in notes:
        # the pointer leaves the staff for the sign buttons
        staff.leaveEvent(QEvent(QEvent.Type.Leave))
        view.question_view.set_accidental(note.accidental or None)
        click(staff, note)


def chord_page(**kwargs: object) -> tuple[ExercisePage, Question]:
    """
    Open the exercise and return its screen and first question.

    Parameters
    ----------
    **kwargs : object
        Passed on to `ExercisePage`, such as the learner.

    Returns
    -------
    tuple of ExercisePage and Question
        The screen and the chord it asks for.
    """
    view = ExercisePage(
        ChordConstruction(),
        rng=random.Random(4),
        **kwargs,  # type: ignore[arg-type]
    )
    view.resize(1000, 700)
    q = view.question
    assert q is not None and q.construct_scale is not None
    return view, q


def natural(notes: list[Note]) -> list[Note]:
    """
    Take the signs off notes, as given notes are drawn.

    Parameters
    ----------
    notes : list of Note
        The notes.

    Returns
    -------
    list of Note
        The same lines and spaces, without signs.
    """
    return [replace(n, accidental=0) for n in notes]


def replace_octave(note: Note, *, by: int) -> Note:
    """
    Move a note by whole octaves.

    Parameters
    ----------
    note : Note
        The note.
    by : int
        How many octaves up (or down, if negative). Keyword-only.

    Returns
    -------
    Note
        The same note in another octave.
    """
    return replace(note, octave=note.octave + by)


# -- the question
# ----------------------------------------------------------------------


def test_the_exercise_is_registered_with_the_chords() -> None:
    """Find Chord Construction among the chord exercises."""
    assert ChordConstruction in REGISTRY
    assert ChordConstruction.category == "Chords"
    assert ChordConstruction.has_sound is True


@pytest.mark.parametrize("style", settings.CHORD_SYMBOL_STYLES)
def test_every_chord_type_has_a_symbol_in_each_style(style: str) -> None:
    """
    Write every chord type differently, in letters and in symbols.

    Parameters
    ----------
    style : str
        "letters" or "symbols".
    """
    assert set(CHORD_SYMBOLS) == set(settings.CHORD_SYMBOL_STYLES)
    assert set(CHORD_SYMBOLS[style]) == set(CHORDS)
    assert set(CHORDS) == set(settings.ARPEGGIO_TYPES)
    names = {
        chord_symbol(Note.parse("C4"), chord_type=kind, style=style)
        for kind in CHORDS
    }
    assert len(names) == len(CHORDS)


def test_the_symbols_style_writes_lead_sheet_signs() -> None:
    """Caption chords with jazz signs when Symbols is chosen."""
    symbols = questions(
        80,
        types=set(settings.ARPEGGIO_TYPES),
        symbols="symbols",
    )
    letters = questions(80, symbols="letters")
    signs = set(CHORD_SYMBOLS["symbols"].values())
    suffixes = {
        q.caption.removeprefix((q.construct_scale or [])[0].name)
        for q in symbols
    }
    assert suffixes <= signs and len(suffixes) > 4
    assert {q.prompt for q in symbols} == {q.prompt for q in letters}


def test_a_stored_chord_is_shown_in_the_style_chosen_now() -> None:
    """Re-caption a stored chord without making it another card."""
    exercise = ChordConstruction()
    stored = questions(1, types={"half-diminished 7th"}, symbols="letters")[0]
    assert stored.caption.endswith("m7♭5")
    settings.chord_construction.symbols = "symbols"
    shown = exercise.review_question(
        Question.from_dict(stored.to_dict()),
        same_settings=True,
    )
    assert shown is not None
    assert shown.caption.endswith("ø7")
    assert shown.caption in shown.explanation
    assert shown.item_key() == stored.item_key()
    with_symbols = exercise.settings_signature()
    settings.chord_construction.symbols = "letters"
    assert exercise.settings_signature() == with_symbols


def test_the_question_names_the_chord_by_its_symbol() -> None:
    """Caption the staff with the symbol and ask for root position."""
    for q in questions(100, types=set(settings.ARPEGGIO_TYPES)):
        chord = q.construct_scale or []
        assert chord
        assert q.stacked
        root = chord[0]
        kind = next(
            kind
            for kind in CHORDS
            if q.caption == chord_symbol(root, chord_type=kind)
        )
        assert chord == build(root, intervals=CHORDS[kind])
        assert q.caption in q.explanation and q.answer.split() == [
            f"{n.name}{n.octave}" for n in chord
        ]
        assert all(abs(n.accidental) <= 1 for n in chord)


def test_the_chord_fits_the_staff_in_every_clef() -> None:
    """Keep every chord within two ledger lines of its staff."""
    for q in questions(150, clefs=set(settings.CLEFS)):
        low, high = ARPEGGIO_WINDOWS[q.clef]
        chord = q.construct_scale or []
        assert low.diatonic <= chord[0].diatonic
        assert chord[-1].diatonic <= high.diatonic


def test_a_staff_too_small_for_any_chord_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Raise an error when no chord fits the staff, rather than loop.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Narrows the treble staff to two notes.
    """
    monkeypatch.setitem(
        ARPEGGIO_WINDOWS,
        "treble",
        (Note.parse("C4"), Note.parse("D4")),
    )
    settings.chord_construction.clefs = {"treble"}
    with pytest.raises(RuntimeError, match="no chord fits"):
        ChordConstruction().generate(random.Random(1))


def test_only_the_chosen_types_and_clefs_are_asked() -> None:
    """Ask only the chord types and clefs chosen in the settings."""
    asked = questions(60, types={"minor 7th"}, clefs={"alto"})
    assert {q.clef for q in asked} == {"alto"}
    assert all(q.caption.endswith("m7") for q in asked)


def test_the_notes_count_in_any_order_and_any_octave() -> None:
    """Grade a root-position chord whatever order its notes came in."""
    q = Question(
        "Place E.",
        choices=[],
        answer="E4 G♯4 B4",
        construct_scale=[Note.parse(n) for n in ("E4", "G♯4", "B4")],
        stacked=True,
    )
    assert q.check_scale([Note.parse(n) for n in ("B4", "E4", "G♯4")])
    assert q.check_scale([Note.parse(n) for n in ("E3", "G♯3", "B3")])
    assert not q.check_scale([Note.parse(n) for n in ("E4", "A♭4", "B4")])
    assert not q.check_scale([Note.parse(n) for n in ("G♯4", "B4", "E5")])
    assert not q.check_scale([Note.parse(n) for n in ("E4", "B4")])


def test_a_question_comes_back_with_its_chord() -> None:
    """Store a question and read it back as a stacked chord."""
    q = questions(1)[0]
    again = Question.from_dict(q.to_dict())
    assert again == q and again.stacked


# -- the screen
# ----------------------------------------------------------------------


def test_notes_stack_in_one_column_with_the_next_in_the_preview_color(
    app: QApplication,
) -> None:
    """
    Stack each placed note in one column, and preview the next one.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, q = chord_page()
    staff = view.question_view.scale_input
    chord = q.construct_scale or []
    assert staff.stacked and staff.slots == len(chord)
    place_chord(view, notes=chord[:2])
    staff.show_note(chord[2])
    assert [len(column) for column in staff.columns] == [3]
    # nothing is selected; the next note shows without a sign
    assert staff.note_colors == {(0, natural(chord[2:])[0]): PREVIEW}
    while len(staff.notes) == 2:
        staff.undo()
    assert staff.notes == chord[:1]


@pytest.mark.parametrize("has_sound", [True, False])
def test_a_right_chord_placed_in_any_order_is_scored_and_played(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    has_sound: bool,
) -> None:
    """
    Score a right chord placed top first, and play it as one chord.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Records the notes played.
    has_sound : bool
        Whether the exercise plays the placed chord.
    """
    del app
    played: list[object] = []
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(
        "alto.ui.practice.exercise_feedback.sounds.play_notes",
        lambda notes, **_: played.append(notes),
    )
    view, q = chord_page()
    view.controller.exercise.has_sound = has_sound
    chord = q.construct_scale or []
    place_chord(view, notes=chord[::-1])
    view.control_area.answers.placement.answer_button.click()
    assert view.session.answered
    assert (view.session.correct, view.session.total) == (1, 1)
    assert played == ([[chord[::-1]]] if has_sound else [])
    view.controller._advance.stop()


def test_a_wrong_chord_is_cleared_and_recorded_from_the_bottom(
    app: QApplication,
) -> None:
    """
    Clear a wrong chord for another try, and record each try.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    db = Database()
    learner = Learner(db, profile=db.add_profile("Ada"))
    view, q = chord_page(learner=learner)
    chord = q.construct_scale or []
    wrong = [Note.from_diatonic(n.diatonic + 1) for n in chord]
    place_chord(view, notes=wrong[::-1])
    view.control_area.answers.placement.answer_button.click()
    assert view.session.missed and not view.session.answered
    motion.settle()
    staff = view.question_view.scale_input
    assert staff.notes == [] and not staff.locked
    place_chord(view, notes=chord)
    view.control_area.answers.placement.answer_button.click()
    view.controller._advance.stop()
    rows = db.conn.execute(
        "SELECT answer, correct FROM attempts ORDER BY id",
    ).fetchall()
    assert [row[1] for row in rows] == [0, 1]
    assert rows[0][0].split() == [f"{n.name}{n.octave}" for n in wrong]


def test_the_preview_shows_the_chord_and_can_play_it(
    app: QApplication,
) -> None:
    """
    Show a stored question's chord in one column, with a Play button.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    q = questions(1)[0]
    dialog = QuestionPreview("Chord Construction", question=q)
    text = " ".join(label.text() for label in dialog.findChildren(QLabel))
    assert q.answer in text
    assert "Play" in [b.text() for b in dialog.findChildren(QPushButton)]


def test_the_home_card_has_its_own_icon_and_its_name_fits(
    app: QApplication,
) -> None:
    """
    Give the exercise its own icon and a card whose text fits.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    assert EXERCISE_ICONS["ChordConstruction"] not in {
        EXERCISE_ICONS["ChordQualities"],
        EXERCISE_ICONS["ScaleConstruction"],
    }
    card = ExerciseCard(ChordConstruction)
    card.show()
    app.processEvents()
    assert card.toolTip() == ChordConstruction.description
    for label in card.findChildren(QLabel):
        if label.wordWrap():
            assert label.heightForWidth(label.width()) <= label.height()


def test_the_settings_pane_saves_under_its_own_name(
    app: QApplication,
) -> None:
    """
    Edit, save and load the chord types apart from the arpeggio ones.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, _ = chord_page()
    pane = view.settings_panel
    assert isinstance(pane, ChordConstructionSettingsPanel)
    assert pane.cfg is settings.chord_construction
    pane.types.boxes["half-diminished 7th"].setChecked(True)
    pane.boxes["tenor"].setChecked(True)
    saved = str(store().value("chordConstruction/types")).split(",")
    assert "half-diminished 7th" in saved
    assert store().value("arpeggio/types") is None
    settings.chord_construction.types = {"major"}
    settings.chord_construction.clefs = {"treble"}
    es.load_chord_construction()
    assert "half-diminished 7th" in settings.chord_construction.types
    assert "tenor" in settings.chord_construction.clefs
    assert "half-diminished 7th" not in settings.arpeggio.types


def test_choosing_symbols_in_the_pane_redraws_the_chord(
    app: QApplication,
) -> None:
    """
    Pick Symbols in the pane and see the next chord written with signs.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.types = {"major 7th"}
    view, _ = chord_page()
    pane = view.settings_panel
    assert isinstance(pane, ChordConstructionSettingsPanel)
    assert pane.symbols_row.value.text() == "Letters"
    symbols = next(
        radio
        for radio in pane.symbols.findChildren(QRadioButton)
        if radio.text() == "Symbols"
    )
    symbols.setChecked(True)
    assert pane.symbols_row.value.text() == "Symbols"
    assert store().value("chordConstruction/symbols") == "symbols"
    q = view.question
    assert q is not None
    assert q.caption.endswith("Δ7")
    assert view.question_view.scale_input.caption == q.caption


# -- starting notes
# ----------------------------------------------------------------------


def go_to(view: ExercisePage, *, note: Note) -> None:
    """
    Move the keyboard caret to a note's line or space.

    Parameters
    ----------
    view : ExercisePage
        The screen.
    note : Note
        The note whose line or space to go to. Keyword-only.
    """
    staff = view.question_view.scale_input
    here = staff.caret if staff.caret is not None else staff.caret_start()
    view.question_view.move_caret(note.diatonic - here)
    if note.diatonic == here:
        view.question_view.move_caret(0)  # the first move shows the caret


def spell(view: ExercisePage, *, chord: list[Note]) -> None:
    """
    Give each note of a chord on the staff its sign with the keyboard.

    Parameters
    ----------
    view : ExercisePage
        The screen.
    chord : list of Note
        The notes, with the signs to give them. Keyword-only.
    """
    staff = view.question_view.scale_input
    for note in chord:
        go_to(view, note=note)
        assert staff.focus is not None
        while staff.focus.accidental != note.accidental:
            view.question_view.cycle_accidental(1)


@pytest.mark.parametrize(
    ("start", "tone", "word"),
    [
        ("root", 0, "above its root"),
        ("third", 1, "around its third"),
        ("fifth", 2, "around its fifth"),
        ("seventh", 3, "below its seventh"),
    ],
)
def test_a_start_gives_that_one_tone(
    start: str,
    tone: int,
    word: str,
) -> None:
    """
    Give only the chosen tone of a seventh chord, without its sign,
    which fixes the octave.

    Parameters
    ----------
    start : str
        The starting note chosen in the settings.
    tone : int
        Which tone that gives, counting from the root as 0.
    word : str
        Where the prompt says the rest goes.
    """
    asked = questions(
        40,
        starts={start},
        types={"dominant 7th", "minor 7th"},
    )
    for q in asked:
        chord = q.construct_scale or []
        assert q.starting_slots == [tone]
        assert q.given_notes == natural([chord[tone]])
        assert q.exact_octave
        assert word in q.prompt and "sign it needs" in q.prompt
        assert q.check_scale(chord[::-1])
        assert not q.check_scale([replace_octave(n, by=1) for n in chord])


def test_cumulative_gives_every_checked_tone_together() -> None:
    """Give all the checked tones at once, or none when None is too."""
    asked = questions(
        40,
        starts={"none", "root", "fifth"},
        start_mode="cumulative",
        types={"dominant 7th"},
    )
    assert {tuple(q.starting_slots) for q in asked} == {(), (0, 2)}
    given = next(q for q in asked if q.starting_slots)
    assert "around its root and fifth" in given.prompt


def test_mixed_gives_any_combination_and_may_give_the_whole_chord() -> None:
    """
    Give singles, pairs and all three checked tones; on a triad all
    three are the whole chord, which only needs its signs.
    """
    asked = questions(
        200,
        starts={"root", "third", "fifth"},
        start_mode="mixed",
        types={"major"},
    )
    assert {tuple(q.starting_slots) for q in asked} == {
        (0,),
        (1,),
        (2,),
        (0, 1),
        (0, 2),
        (1, 2),
        (0, 1, 2),
    }
    whole = next(q for q in asked if len(q.starting_slots) == 3)
    assert whole.prompt == "Give each note of the chord the sign it needs."


def test_a_chord_given_whole_is_answered_by_giving_each_note_its_sign(
    app: QApplication,
) -> None:
    """
    Show a whole chord without signs, ready to answer once each note
    has its sign.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.starts = {"root", "third", "fifth", "seventh"}
    settings.chord_construction.start_mode = "cumulative"
    settings.chord_construction.types = {"dominant 7th"}
    view, q = chord_page()
    staff = view.question_view.scale_input
    chord = q.construct_scale or []
    assert staff.done and staff.given == natural(chord) and staff.notes == []
    assert staff.subcaption == "Given: Root, 3rd, 5th, 7th"
    assert view.control_area.answers.placement.answer_button.isEnabled()
    spell(view, chord=chord)
    view.control_area.answers.placement.answer_button.click()
    assert view.session.answered and view.session.correct == 1
    view.controller._advance.stop()


def test_a_triad_starts_blank_when_only_the_seventh_is_chosen() -> None:
    """Give a seventh chord its 7th, and leave a triad's staff blank."""
    asked = questions(
        60,
        starts={"seventh"},
        types={"major", "dominant 7th"},
    )
    assert {
        (len(q.construct_scale or []), tuple(q.starting_slots)) for q in asked
    } == {(3, ()), (4, (3,))}


def test_by_default_and_with_none_the_staff_starts_blank() -> None:
    """Ask for every note when no starting note is chosen."""
    assert settings.chord_construction.starts == {"none"}
    mixed = questions(60, starts={"none", "root"})
    assert {tuple(q.starting_slots) for q in mixed} == {(), (0,)}
    empty = questions(5, starts=set())
    assert all(q.starting_slots == [] for q in empty)


def test_a_stored_chord_keeps_its_starting_notes() -> None:
    """Keep a reviewed chord's given notes when it is re-captioned."""
    stored = questions(1, starts={"third"})[0]
    shown = ChordConstruction().refresh(stored)
    assert shown.starting_slots == stored.starting_slots == [1]
    assert shown.item_key() == stored.item_key()
    assert shown.item_key() != questions(1, starts={"none"})[0].item_key()


def test_the_given_note_is_on_the_staff_and_the_rest_complete_it(
    app: QApplication,
) -> None:
    """
    Draw the given note without its sign in the staff's ink, name it
    under the chord, then give it its sign once the rest is placed.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.starts = {"third"}
    settings.chord_construction.types = {"dominant 7th"}
    view, q = chord_page()
    music = view.question_view
    staff = music.scale_input
    chord = q.construct_scale or []
    given = natural(chord[1:2])
    assert staff.given == given == staff.inked_notes
    assert staff.subcaption == "Given: 3rd"
    assert staff.slots == len(chord) - 1
    assert staff.columns == [given]
    assert staff.caret_start() == chord[1].diatonic
    rest = [chord[0], *chord[2:]]
    place_chord(view, notes=rest[::-1])
    assert staff.done and staff.entered == [*given, *rest[::-1]]
    # every note placed and none selected: the signs have nothing to do
    assert not music.accidental_row.isEnabled()
    music.key_action("right")
    assert staff.given == given
    spell(view, chord=chord[1:2])
    assert staff.given == chord[1:2] == staff.inked_notes
    assert music.place_status.text().startswith("Given note")
    view.control_area.answers.placement.answer_button.click()
    assert view.session.answered
    assert view.session.correct == 1
    view.controller._advance.stop()


def test_the_rest_in_another_octave_is_wrong_and_the_notes_stay(
    app: QApplication,
) -> None:
    """
    Mark the rest of the chord wrong an octave away from the given note.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.starts = {"root"}
    view, q = chord_page()
    chord = q.construct_scale or []
    place_chord(view, notes=[replace_octave(n, by=-1) for n in chord[1:]])
    view.control_area.answers.placement.answer_button.click()
    assert view.session.missed and not view.session.answered
    motion.settle()
    staff = view.question_view.scale_input
    assert staff.notes == [] and staff.columns == [natural(chord[:1])]


def major_from_its_root() -> tuple[ExercisePage, Note, Note]:
    """
    Open a major chord whose root is given.

    Returns
    -------
    tuple of ExercisePage, Note and Note
        The screen, the given root, and the chord's third without its
        sign, as a click places it.
    """
    settings.chord_construction.starts = {"root"}
    settings.chord_construction.types = {"major"}
    view, q = chord_page()
    chord = q.construct_scale or []
    root = view.question_view.scale_input.given[0]
    return view, root, replace(chord[1], accidental=0)


def press_at(
    staff: ScaleInput,
    *,
    point: QPointF,
    kind: QEvent.Type = QEvent.Type.MouseButtonPress,
) -> None:
    """
    Press the left button at a point on the staff, or move there.

    Parameters
    ----------
    staff : ScaleInput
        The staff.
    point : QPointF
        Where. Keyword-only.
    kind : QEvent.Type
        A press, or a move with no button held. Keyword-only.
    """
    press = kind == QEvent.Type.MouseButtonPress
    button = Qt.MouseButton.LeftButton if press else Qt.MouseButton.NoButton
    event = QMouseEvent(
        kind,
        point,
        point,
        button,
        button,
        Qt.KeyboardModifier.NoModifier,
    )
    if press:
        staff.mousePressEvent(event)
    else:
        staff.mouseMoveEvent(event)


def turn_at(staff: ScaleInput, *, note: Note, delta: int) -> None:
    """
    Turn the mouse wheel over the staff at the height of a note's line
    or space.

    Parameters
    ----------
    staff : ScaleInput
        The staff.
    note : Note
        The note whose height to turn at. Keyword-only.
    delta : int
        The wheel's angle delta: 120 is one notch up. Keyword-only.
    """
    y = (
        staff.staff_bottoms()[staff.clef]
        - (note.diatonic - BOTTOM_LINE[staff.clef]) * staff.GAP / 2
    )
    here = QPointF(50, y)
    staff.wheelEvent(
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


def cross_center(staff: ScaleInput) -> QPointF:
    """
    Paint the staff and find the middle of the × beside its selected
    note.

    Parameters
    ----------
    staff : ScaleInput
        The staff, with a placed note selected.

    Returns
    -------
    QPointF
        The middle of the ×.
    """
    staff.grab()  # painting finds where the note is
    cross = staff.remove_rect()
    assert cross is not None
    return cross.center()


def test_right_click_and_the_wheel_sign_the_next_note_before_it_is_placed(
    app: QApplication,
) -> None:
    """
    Step the next note's sign with a right click or the wheel on an
    empty line or space, keep a selected note as it is meanwhile, and
    place the note with that sign, unselected.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, root, third = major_from_its_root()
    music = view.question_view
    staff = music.scale_input
    click(staff, root)  # selected
    click(staff, third, button=Qt.MouseButton.RightButton)
    assert staff.focus == root and staff.accidental is None
    staff.show_note(third)
    assert (0, replace(third, accidental=1)) in staff.note_colors
    click(staff, third)  # placed with its sharp; the root stays selected
    assert staff.notes == [replace(third, accidental=1)]
    assert staff.focus == root
    click(staff, root)  # let go
    fifth = Note.from_diatonic(third.diatonic + 2)
    turn_at(staff, note=fifth, delta=-120)  # an empty line: the next sign
    assert music.accidental_buttons[-1].isChecked()
    music.accidental_buttons[-1].click()  # the lit sign again: none
    assert staff.accidental is None and staff.focus is None


def test_a_selected_note_takes_the_signs_and_its_cross_removes_it(
    app: QApplication,
) -> None:
    """
    Place a note unselected, select it with a click and keep it
    selected wherever the pointer goes, let go with a second click,
    step signs with a right click or the wheel on a note, remove a
    placed note with its ×, and undo.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, root, third = major_from_its_root()
    music = view.question_view
    staff = music.scale_input
    click(staff, third)  # placed without a sign, not selected
    assert staff.notes == [third] and staff.focus is None
    staff.grab()
    assert staff.remove_rect() is None  # no × until it is selected
    click(staff, third)  # now selected
    assert staff.focus == third
    assert music.place_status.text().startswith("Placed note selected")
    staff.leaveEvent(QEvent(QEvent.Type.Leave))
    staff.show_note(root)  # the pointer elsewhere: still selected
    music.accidental_buttons[1].click()
    assert staff.notes == [replace(third, accidental=1)]
    assert staff.focus == replace(third, accidental=1)
    click(staff, root)  # another note: selected instead
    assert staff.focus == root
    assert music.place_status.text().startswith("Given note selected")
    staff.grab()
    assert staff.remove_rect() is None  # a given note has no ×
    click(staff, root, button=Qt.MouseButton.RightButton)
    assert staff.given == [replace(root, accidental=1)]
    click(staff, root)  # a second click lets go
    assert staff.focus is None and staff.given == [replace(root, accidental=1)]
    click(staff, third, button=Qt.MouseButton.RightButton)  # selects it
    assert staff.notes == [replace(third, accidental=-1)]
    assert staff.focus == replace(third, accidental=-1)
    assert music.place_status.text().endswith("click it again to let go.")
    cross = cross_center(staff)
    press_at(staff, point=cross, kind=QEvent.Type.MouseMove)
    assert staff.over_remove and staff.columns == [
        [replace(root, accidental=1), replace(third, accidental=-1)],
    ]
    press_at(staff, point=cross)  # the × removes it
    assert staff.notes == [] and staff.focus is None
    staff.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not staff.over_remove
    click(staff, root, button=Qt.MouseButton.MiddleButton)  # ignored
    music.undo_scale_note()  # the third comes back, with its sign
    assert staff.notes == [replace(third, accidental=-1)]
    while staff.can_undo:
        music.undo_scale_note()
    assert staff.given == [root] and staff.notes == []


def test_a_click_on_an_empty_line_lets_go_once_the_chord_is_whole(
    app: QApplication,
) -> None:
    """
    Let go of the selection with a click on an empty line or space once
    every note is placed, where the wheel then does nothing, while the
    wheel on a note selects it and steps its sign.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.types = {"major"}
    view, q = chord_page()
    music = view.question_view
    staff = music.scale_input
    chord = q.construct_scale or []
    place_chord(view, notes=chord)
    assert staff.done and staff.focus is None
    click(staff, chord[0])
    assert staff.focus == chord[0]
    click(staff, replace_octave(chord[0], by=1))
    assert staff.focus is None and staff.entered == chord
    assert music.place_status.text().startswith("Every note is placed.")
    empty = replace_octave(chord[0], by=1)
    turn_at(staff, note=empty, delta=120)  # every note placed: nothing
    assert staff.entered == chord and staff.focus is None
    turn_at(staff, note=chord[0], delta=120)  # selects it, steps its sign
    order = [0, 1, -1]
    turned = order[(order.index(chord[0].accidental) + 1) % len(order)]
    assert (
        staff.focus == staff.notes[0] == replace(chord[0], accidental=turned)
    )


def test_the_keyboard_selects_places_and_removes(
    app: QApplication,
) -> None:
    """
    Select the note the caret moves onto, keep it selected over an
    empty line, place a note with the next note's sign, and remove a
    placed note with Delete.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, root, third = major_from_its_root()
    music = view.question_view
    staff = music.scale_input
    music.key_action("right")  # nothing selected: the next note's sign
    assert music.accidental_buttons[1].isChecked() and staff.focus is None
    go_to(view, note=root)  # the root's sign shows: it has none
    assert staff.focus == root
    assert not music.accidental_buttons[1].isChecked()
    go_to(view, note=third)  # an empty line or space: the root stays
    assert staff.focus == root
    music.key_action("delete")  # a given note stays
    assert staff.given == [root]
    music.place_here()  # with the sharp chosen before
    assert staff.notes == [replace(third, accidental=1)]
    assert staff.focus == root
    music.place_here()  # the line already holds a note
    assert len(staff.notes) == 1
    go_to(view, note=third)
    assert staff.focus == replace(third, accidental=1)
    music.key_action("delete")
    assert staff.notes == [] and staff.focus is None
    music.key_action("delete")  # nothing selected
    assert staff.notes == []


def test_a_sign_change_flashes_and_is_heard(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Flash the note whose sign changed and play it, but not in an
    exercise that makes no sound.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Records the notes played.
    """
    del app
    played: list[object] = []
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(
        "alto.ui.practice.question_view.sounds.play_notes",
        lambda notes, **_: played.append(notes),
    )
    settings.chord_construction.starts = {"root"}
    view, _ = chord_page()
    music = view.question_view
    staff = music.scale_input
    root = staff.given[0]
    click(staff, root)
    music.key_action("right")
    assert staff.focus is not None
    assert staff.note_colors[0, staff.focus] == FLASH
    assert played == [[[staff.focus]]]
    motion.settle()
    assert staff.note_colors[0, staff.focus] == SELECTED
    view.controller.exercise.has_sound = False
    music.key_action("right")
    assert len(played) == 1


def test_a_wrong_sign_on_the_given_note_starts_again_without_it(
    app: QApplication,
) -> None:
    """
    Mark a chord wrong when its given note has the wrong sign, and give
    the note back without its sign.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    settings.chord_construction.starts = {"root"}
    view, q = chord_page()
    staff = view.question_view.scale_input
    chord = q.construct_scale or []
    place_chord(view, notes=chord[1:])
    root = chord[0]
    spell(
        view,
        chord=[replace(root, accidental=-1 if root.accidental == 1 else 1)],
    )
    view.control_area.answers.placement.answer_button.click()
    assert view.session.missed and not view.session.answered
    motion.settle()
    assert staff.given == q.given_notes and not staff.locked


def test_the_starting_notes_page_saves_its_choices(
    app: QApplication,
) -> None:
    """
    Check starting notes in the pane, then load them back.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    del app
    view, _ = chord_page()
    pane = view.settings_panel
    assert isinstance(pane, ChordConstructionSettingsPanel)
    assert [box.text() for box in pane.starts.boxes.values()] == [
        "None",
        "Root",
        "3rd",
        "5th",
        "7th",
    ]
    assert view.question_view.scale_input.subcaption == ""
    pane.starts.boxes["none"].setChecked(False)
    pane.starts.boxes["fifth"].setChecked(True)
    assert pane.starts_row.value.text() == "5th"
    assert store().value("chordConstruction/starts") == "fifth"
    q = view.question
    assert q is not None and q.starting_slots == [2]
    staff = view.question_view.scale_input
    assert staff.subcaption == "Given: 5th"
    pane.starts.boxes["root"].setChecked(True)
    pane.start_modes["cumulative"].setChecked(True)
    assert pane.starts_row.value.text() == "Root, 5th (Cumulative)"
    assert store().value("chordConstruction/startMode") == "cumulative"
    q = view.question
    assert q is not None and q.starting_slots == [0, 2]
    assert staff.subcaption == "Given: Root, 5th"
    settings.chord_construction.starts = {"none"}
    settings.chord_construction.start_mode = "single"
    es.load_chord_construction()
    assert settings.chord_construction.start_mode == "cumulative"
    assert settings.chord_construction.starts == {"root", "fifth"}
