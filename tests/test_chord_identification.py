"""
Chord Identification builds chords on the tonics of the chosen keys,
keeps them inside each clef's range, and saves its settings.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QRadioButton

from alto import settings
from alto.exercises.base import (
    ChoiceExercise,
    Question,
)
from alto.exercises.library import (
    SPELLED_ROOTS,
    ChordQualities,
)
from alto.theory.pitch import Note
from alto.theory.scales import (
    CHORDS,
    arpeggio,
    mode_tonic,
)
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.settings.chord_identification import (
    ChordIdentificationSettingsPanel,
)
from alto.ui.practice.settings.exercise_settings import (
    load_chord_identification,
)
from alto.ui.practice.settings.settings_panel import settings_panel_for
from alto.ui.store import store

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

MAJOR = "Major (Ionian)"
MINOR = "Natural minor (Aeolian)"


def chord_of(question: Question) -> list[Note]:
    """
    Return the chord a question draws, lowest note first.

    Parameters
    ----------
    question : Question
        A chord identification question.

    Returns
    -------
    list of Note
        The notes of its single stack.
    """
    assert question.staff is not None and len(question.staff) == 1
    return question.staff[0]


def show_all_buttons() -> None:
    """
    Switch Chord Identification's Buttons setting to All.
    """
    exercise = ChordQualities()
    assert isinstance(exercise, ChoiceExercise)
    exercise.button_settings().button_mode = "all"


def test_every_key_and_type_builds_the_chord_on_the_tonic() -> None:
    """
    Check that each major and minor key gives chords on its tonic, in
    every inversion, with the checked type as the answer, and that a
    chord needing a triple sharp or flat asks for other settings.
    """
    cfg = settings.chord_identification
    cfg.inversions = True
    rng = random.Random(5)
    for mode in (MAJOR, MINOR):
        for key in range(-7, 8):
            cfg.keys, cfg.minor_keys = (
                ({key}, set()) if mode == MAJOR else (set(), {key})
            )
            tonic = mode_tonic(key, mode=mode)
            for kind, intervals in CHORDS.items():
                cfg.types = {kind}
                spellings = [
                    [
                        (n.letter, n.accidental)
                        for n in arpeggio(
                            tonic,
                            intervals=intervals,
                            inversion=inversion,
                        )[:-1]
                    ]
                    for inversion in range(len(intervals))
                ]
                writable = [
                    s for s in spellings if all(abs(a) <= 2 for _, a in s)
                ]
                q = ChordQualities().generate(rng)
                if not writable:
                    assert q.choices == [] and "Scale Key" in q.prompt
                    continue
                notes = chord_of(q)
                assert [(n.letter, n.accidental) for n in notes] in writable
                assert notes == sorted(notes, key=lambda n: n.diatonic)
                assert q.answer == kind and q.choices == [kind]
                assert q.explanation.startswith(f"{tonic.name} {kind}")
                assert Question.from_dict(q.to_dict()) == q


def test_default_chords_avoid_double_sharps_and_flats() -> None:
    """
    Check that the default settings never draw a double sharp or flat,
    and that a key whose chords all need one still gets questions.
    """
    rng = random.Random(8)
    for _ in range(300):
        assert all(
            abs(note.accidental) <= 1
            for note in chord_of(ChordQualities().generate(rng))
        )
    cfg = settings.chord_identification
    cfg.keys, cfg.minor_keys, cfg.types = {7}, set(), {"augmented"}
    notes = chord_of(ChordQualities().generate(rng))
    assert [n.name for n in notes] == ["C♯", "E♯", "G𝄪"]


def test_chords_stay_inside_each_clef_range() -> None:
    """
    Check that every note of every chord is inside its clef's range, and
    that a range too narrow for any chord asks for a change of
    settings.
    """
    cfg = settings.chord_identification
    cfg.clefs = {"treble", "alto", "grand"}
    cfg.inversions = True
    cfg.ranges = {
        "treble": (Note.parse("C4").diatonic, Note.parse("C5").diatonic),
        "alto": (Note.parse("G3").diatonic, Note.parse("F4").diatonic),
    }
    rng = random.Random(3)
    clefs = set()
    for _ in range(300):
        q = ChordQualities().generate(rng)
        low, high = cfg.range_for(q.clef)
        notes = chord_of(q)
        assert low <= notes[0].diatonic and notes[-1].diatonic <= high
        clefs.add(q.clef)
    assert clefs == {"treble", "alto", "grand"}
    cfg.clefs = {"treble"}
    cfg.ranges = {"treble": (30, 33)}
    q = ChordQualities().generate(rng)
    assert q.choices == [] and "Range" in q.prompt and not q.staff


def test_inversions_switch_moves_the_root_off_the_bottom() -> None:
    """
    Check that chords are in root position with Inversions off, and that
    other chord tones come to the bottom with it on.
    """
    cfg = settings.chord_identification
    rng = random.Random(4)

    def lowest_is_root(q: Question) -> bool:
        """
        Say whether the root, named in the explanation, is lowest.

        Parameters
        ----------
        q : Question
            A chord identification question.

        Returns
        -------
        bool
            Whether the lowest note is the root.
        """
        return q.explanation.startswith(chord_of(q)[0].name + " ")

    asked = [ChordQualities().generate(rng) for _ in range(100)]
    assert all(lowest_is_root(q) for q in asked)
    cfg.inversions = True
    asked = [ChordQualities().generate(rng) for _ in range(100)]
    assert not all(lowest_is_root(q) for q in asked)
    assert any("inversion" in q.explanation for q in asked)


def test_staff_keys_and_checked_types_shape_the_question() -> None:
    """
    Check that the staff's signature comes from Staff Key, independently
    of the chord's key, and that only the checked types are offered.
    """
    cfg = settings.chord_identification
    cfg.staff_keys = {-2, 3}
    cfg.keys, cfg.minor_keys = {0}, set()
    cfg.types = {"major", "minor 7th"}
    rng = random.Random(6)
    asked = [ChordQualities().generate(rng) for _ in range(60)]
    assert {q.key for q in asked} == {-2, 3}
    assert all(chord_of(q)[0].name in {"C", "E", "G", "B♭"} for q in asked)
    assert all(set(q.choices) == {"major", "minor 7th"} for q in asked)


def test_signature_is_empty_only_at_the_default_settings() -> None:
    """
    Check that questions saved before the settings existed still match
    the defaults, and that every setting changes the signature.
    """
    exercise = ChordQualities()
    assert exercise.settings_signature() == ""
    cfg = settings.chord_identification
    cfg.note_values = {"half"}  # not used: chords are whole notes
    assert exercise.settings_signature() == ""
    signatures = set()
    for attribute, value in (
        ("clefs", {"alto"}),
        ("ranges", {"treble": (30, 40)}),
        ("staff_keys", {1}),
        ("keys", {2}),
        ("minor_keys", set()),
        ("types", {"major"}),
        ("inversions", True),
    ):
        default = getattr(cfg, attribute)
        setattr(cfg, attribute, value)
        signatures.add(exercise.settings_signature())
        setattr(cfg, attribute, default)
    assert "" not in signatures and len(signatures) == 7


def test_panel_edits_are_saved_and_loaded(app: QApplication) -> None:
    """
    Edit each setting in the panel, then load the saved settings into
    fresh defaults.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    exercise = ChordQualities()
    panel = settings_panel_for(exercise)
    assert isinstance(panel, ChordIdentificationSettingsPanel)
    assert panel.cfg is settings.chord_identification
    titles = [
        row.title.text()
        for row in (
            panel.clefs_row,
            panel.range_row,
            panel.staff_key_row,
            panel.scale_key_row,
            panel.chords_row,
        )
    ]
    assert titles == [
        f"<b>{name}</b>"
        for name in ("Clefs", "Range", "Staff Key", "Scale Key", "Chords")
    ]
    asked = []
    panel.changed.connect(lambda: asked.append(1))
    panel.boxes["grand"].setChecked(True)
    panel._range_edited("treble", 28, 42)
    panel.staff_keys.boxes[-3].setChecked(True)
    for box in panel.scale_keys.minor_keys.boxes.values():
        box.setChecked(False)
    panel.types.boxes["diminished 7th"].setChecked(False)
    panel.inversions_row.setOn(True)
    panel._inversions_toggled(True)
    assert len(asked) >= 6
    assert panel.scale_key_row.value.text() == "15 major · 0 minor"
    assert panel.chords_row.value.text() == "8 of 9"
    types = settings.ChordIdentificationSettings().types - {"diminished 7th"}
    edited = settings.ChordIdentificationSettings(
        clefs={"treble", "bass", "grand"},
        ranges={"treble": (28, 42)},
        staff_keys={-3, 0},
        minor_keys=set(),
        types=types,
        inversions=True,
    )
    assert settings.chord_identification == edited
    settings.chord_identification.__dict__.update(
        vars(settings.ChordIdentificationSettings()),
    )
    load_chord_identification()
    assert settings.chord_identification == edited
    assert store().contains("chordIdentification/minorKeys")


def test_unusable_saved_values_fall_back_to_the_defaults() -> None:
    """
    Check that nothing usable in the saved settings leaves the
    defaults in place.
    """
    saved = store()
    for name, value in (
        ("clefs", "bogus"),
        ("staffKeys", "x"),
        ("types", "nonsense"),
        ("range/treble", "50,10"),
        ("range/bass", "a,b"),
    ):
        saved.setValue(f"chordIdentification/{name}", value)
    load_chord_identification()
    assert (
        settings.chord_identification == settings.ChordIdentificationSettings()
    )


def test_grand_staff_and_inverted_chords_are_drawn(app: QApplication) -> None:
    """
    Open the exercise with a grand staff, a staff signature and
    inversions, and draw several questions.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    cfg = settings.chord_identification
    cfg.clefs, cfg.staff_keys, cfg.inversions = {"grand"}, {-4}, True
    view = ExercisePage(ChordQualities(), rng=random.Random(2))
    view.resize(900, 700)
    view.show()
    for _ in range(5):
        q = view.question
        assert q is not None and q.clef == "grand" and q.key == -4
        assert not view.grab().isNull()
        view.next_question()
    view.close()


def test_root_and_quality_offers_complete_answers_or_two_rows() -> None:
    """
    Check that Root and Quality offers a few complete answers in Limited
    mode, and a root row and a quality row in All mode.
    """
    cfg = settings.chord_identification
    cfg.question_type = "root_quality"
    cfg.types = {"major", "minor", "dominant 7th"}
    rng = random.Random(9)
    for _ in range(40):
        q = ChordQualities().generate(rng)
        root, _, kind = q.answer.partition(" ")
        assert q.explanation.startswith(f"{root} {kind}")
        assert q.answer in q.choices and len(q.choices) == 5
        same_root = [c for c in q.choices if c.startswith(root + " ")]
        same_type = [c for c in q.choices if c.endswith(" " + kind)]
        assert len(same_root) == 3 and len(same_type) == 3  # with the answer
        assert not q.octaves
    show_all_buttons()
    q = ChordQualities().generate(rng)
    root, _, kind = q.answer.partition(" ")
    assert q.choices == list(SPELLED_ROOTS) and root in q.choices
    assert q.octaves == ["major", "minor", "dominant 7th"]
    assert (q.first_label, q.second_label) == ("Root", "Quality")
    assert q.join_parts(root, second=kind) == q.answer
    assert Question.from_dict(q.to_dict()) == q


def test_root_and_symbol_follows_chord_construction_style() -> None:
    """
    Check that Root and Symbol writes the answer in Chord Construction's
    symbol style, and that its major button adds nothing in All mode.
    """
    cfg = settings.chord_identification
    cfg.question_type = "root_symbol"
    cfg.keys, cfg.minor_keys = {-2}, set()  # chords on B♭
    cfg.types = {"major", "half-diminished 7th"}
    rng = random.Random(2)
    answers = {ChordQualities().generate(rng).answer for _ in range(30)}
    assert answers == {"B♭", "B♭m7♭5"}
    settings.chord_construction.symbols = "symbols"
    answers = {ChordQualities().generate(rng).answer for _ in range(30)}
    assert answers == {"B♭", "B♭ø7"}
    show_all_buttons()
    q = ChordQualities().generate(rng)
    assert q.octaves == ["major", "ø7"] and q.second_label == "Symbol"
    assert q.join_parts("B♭", second="major") == "B♭"
    assert q.join_parts("B♭", second="ø7") == "B♭ø7"


def test_question_type_and_symbol_style_change_the_signature() -> None:
    """
    Check that each question type, and the symbol style for symbol
    answers, keeps its own history.
    """
    exercise = ChordQualities()
    cfg = settings.chord_identification
    signatures = set()
    for question_type in settings.CHORD_QUESTION_TYPES:
        cfg.question_type = question_type
        signatures.add(exercise.settings_signature())
    settings.chord_construction.symbols = "symbols"
    signatures.add(exercise.settings_signature())
    cfg.question_type = "quality"
    assert exercise.settings_signature() == ""
    assert len(signatures) == 4


def test_question_type_is_chosen_saved_and_answered(app: QApplication) -> None:
    """
    Choose Root and Symbol in the panel with All buttons, then answer
    a major chord with its root and the major button.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    panel = settings_panel_for(ChordQualities())
    assert isinstance(panel, ChordIdentificationSettingsPanel)
    assert panel.question_type_row.value.text() == "Quality Only"
    radio = next(
        button
        for button in panel.findChildren(QRadioButton)
        if button.text() == "Root and Symbol"
    )
    radio.click()
    assert panel.question_type_row.value.text() == "Root and Symbol"
    cfg = settings.chord_identification
    cfg.question_type = "quality"
    load_chord_identification()
    assert cfg.question_type == "root_symbol"
    cfg.types = {"major"}
    show_all_buttons()
    view = ExercisePage(ChordQualities(), rng=random.Random(4))
    q = view.question
    assert q is not None and q.octaves == ["major"]
    buttons = {
        button.text(): button for button in view.control_area.answers.buttons
    }
    buttons["major"].click()
    assert not view.session.answered
    buttons[q.answer].click()
    assert view.session.answered and view.session.correct == 1
    view.close()
