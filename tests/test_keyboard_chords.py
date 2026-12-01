"""
Keyboard Chord Identification highlights the keys of a chord built on
the tonic of a chosen key, inside the chosen range, and accepts either
spelling of a black key's root.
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
    KEYBOARD_ROOTS,
    KeyboardChords,
)
from alto.theory.scales import (
    CHORDS,
    build,
    mode_tonic,
)
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.settings.exercise_settings import load_keyboard_chords
from alto.ui.practice.settings.keyboard_chords import (
    KeyboardChordSettingsPanel,
)
from alto.ui.practice.settings.settings_panel import settings_panel_for
from alto.ui.shell.home import EXERCISE_ICONS

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


def show_all_buttons() -> None:
    """
    Switch Keyboard Chord Identification's Buttons setting to All.
    """
    exercise = KeyboardChords()
    assert isinstance(exercise, ChoiceExercise)
    exercise.button_settings().button_mode = "all"


def test_chords_are_built_on_the_tonic_inside_the_range() -> None:
    """
    Check that every key and chord type gives the chord's keys on its
    tonic, in any inversion, with every key inside the range.
    """
    cfg = settings.keyboard_chords
    cfg.low, cfg.high, cfg.inversions = 55, 79, True
    rng = random.Random(3)
    for mode, keys in (
        ("Major (Ionian)", "keys"),
        ("Natural minor (Aeolian)", "minor_keys"),
    ):
        for key in range(-7, 8):
            cfg.keys, cfg.minor_keys = set(), set()
            setattr(cfg, keys, {key})
            tonic = mode_tonic(key, mode=mode)
            for kind, intervals in CHORDS.items():
                cfg.types = {kind}
                q = KeyboardChords().generate(rng)
                if not q.choices:  # needs a triple sharp or flat
                    assert "Scale Key" in q.prompt
                    continue
                pitches = {n.midi % 12 for n in q.keyboard_notes}
                expected = {
                    n.midi % 12 for n in build(tonic, intervals=intervals)
                }
                assert pitches == expected and q.answer == kind
                assert all(55 <= n.midi <= 79 for n in q.keyboard_notes)
                assert q.keyboard_range == (55, 79) and not q.staff
                assert Question.from_dict(q.to_dict()) == q


def test_a_range_too_narrow_asks_for_other_settings() -> None:
    """
    Check that a range with no room for a chord asks for a wider one.
    """
    cfg = settings.keyboard_chords
    cfg.low, cfg.high = 60, 64
    q = KeyboardChords().generate(random.Random(1))
    assert q.choices == [] and "Range" in q.prompt


def test_black_key_roots_accept_either_spelling() -> None:
    """
    Check that a chord on a black key names its root both ways, and
    that either spelling, alone or from the two rows of buttons, is
    right.
    """
    cfg = settings.keyboard_chords
    cfg.keys, cfg.minor_keys = {-5}, set()  # D♭ major
    cfg.types = {"minor", "major"}
    cfg.question_type = "root_quality"
    rng = random.Random(2)
    q = KeyboardChords().generate(rng)
    root = "C♯ / D♭"
    assert q.answer in (f"{root} major", f"{root} minor")
    kind = q.answer.removeprefix(root + " ")
    assert q.check(f"C♯ {kind}") and q.check(f"D♭ {kind}")
    assert q.answer in q.choices and len(q.choices) == 5
    cfg.question_type = "root_symbol"
    show_all_buttons()
    q = KeyboardChords().generate(rng)
    assert q.choices == list(KEYBOARD_ROOTS) and q.octaves == ["major", "m"]
    second = "major" if q.answer == "C♯ / D♭" else "m"
    assert q.check(q.join_parts(root, second=second))
    assert q.check("D♭" + ("" if second == "major" else "m"))


def test_keyboard_roots_name_white_keys_once() -> None:
    """
    Check the twelve root buttons: one name for a white key, two for a
    black key.
    """
    assert len(KEYBOARD_ROOTS) == 12
    assert [r for r in KEYBOARD_ROOTS if " / " not in r] == list("CDEFGAB")


def test_settings_change_the_signature() -> None:
    """
    Check that the range, keys, types, inversions and question type each
    keep their own history.
    """
    exercise = KeyboardChords()
    cfg = settings.keyboard_chords
    signatures = {exercise.settings_signature()}
    for attribute, value in (
        ("low", 50),
        ("keys", {1}),
        ("types", {"major"}),
        ("inversions", True),
        ("question_type", "root_quality"),
    ):
        default = getattr(cfg, attribute)
        setattr(cfg, attribute, value)
        signatures.add(exercise.settings_signature())
        setattr(cfg, attribute, default)
    assert len(signatures) == 6


def test_panel_edits_are_saved_and_loaded(app: QApplication) -> None:
    """
    Edit each setting in the panel, then load the saved settings into
    fresh defaults.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    panel = settings_panel_for(KeyboardChords())
    assert isinstance(panel, KeyboardChordSettingsPanel)
    assert panel.cfg is settings.keyboard_chords
    titles = [
        row.title.text()
        for row in (
            panel.range_row,
            panel.scale_key_row,
            panel.chords_row,
            panel.question_type_row,
        )
    ]
    assert titles == [
        f"<b>{name}</b>"
        for name in ("Range", "Scale Key", "Chords", "Question Type")
    ]
    panel._set_range(52, 76)
    panel._step("high", delta=1)
    panel.scale_keys.major_keys.boxes[3].setChecked(False)
    panel.types.boxes["augmented"].setChecked(False)
    next(
        button
        for button in panel.findChildren(QRadioButton)
        if button.text() == "Root and Quality"
    ).click()
    panel._inversions_toggled(True)
    edited = settings.KeyboardChordSettings(
        low=52,
        high=77,
        keys=set(range(-7, 8)) - {3},
        types=settings.KeyboardChordSettings().types - {"augmented"},
        inversions=True,
        question_type="root_quality",
    )
    assert settings.keyboard_chords == edited
    assert panel.range_keyboard.toolTip() == "E3 to F5"
    settings.keyboard_chords.__dict__.update(
        vars(settings.KeyboardChordSettings()),
    )
    load_keyboard_chords()
    assert settings.keyboard_chords == edited


def test_two_part_answer_is_given_on_the_buttons(app: QApplication) -> None:
    """
    Answer a Root and Quality question with a root button and a quality
    button, and check the keys are shown and the icon exists.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    assert "KeyboardChords" in EXERCISE_ICONS
    cfg = settings.keyboard_chords
    cfg.question_type = "root_quality"
    show_all_buttons()
    view = ExercisePage(KeyboardChords(), rng=random.Random(6))
    q = view.question
    assert q is not None and q.octaves is not None
    assert view.question_view.keyboard is not None
    root = next(r for r in KEYBOARD_ROOTS if q.answer.startswith(r + " "))
    kind = q.answer.removeprefix(root + " ")
    buttons = {
        button.text(): button for button in view.control_area.answers.buttons
    }
    buttons[kind].click()
    assert not view.session.answered
    buttons[root].click()
    assert view.session.answered and view.session.correct == 1
    view.close()
