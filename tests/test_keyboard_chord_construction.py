"""
Keyboard Chord Construction names a chord built on the tonic of a
chosen key and asks for its keys, in close position from its lowest
note, in any octave inside the chosen range.
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from alto import settings
from alto.exercises.base import Question
from alto.exercises.library import (
    CHORD_SYMBOLS,
    KeyboardChordConstruction,
)
from alto.theory.pitch import Note
from alto.theory.scales import (
    CHORDS,
    mode_tonic,
)
from alto.ui import motion
from alto.ui.practice.exercise_controller import AnswerResult
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.settings.exercise_settings import (
    load_keyboard_chord_construction,
)
from alto.ui.practice.settings.keyboard_chords import (
    KeyboardChordConstructionSettingsPanel,
)
from alto.ui.practice.settings.settings_panel import settings_panel_for
from alto.ui.shell.home import EXERCISE_ICONS

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


def test_chords_are_named_and_fit_the_range() -> None:
    """
    Check that every key, chord type and inversion gives a chord on the
    tonic, stacked in close position inside the range, with a slash for
    an inverted chord's lowest note.
    """
    cfg = settings.keyboard_chord_construction
    cfg.low, cfg.high, cfg.inversions = 55, 79, True
    rng = random.Random(5)
    for key in range(-7, 8):
        cfg.keys, cfg.minor_keys = {key}, set()
        tonic = mode_tonic(key, mode="Major (Ionian)")
        for kind in CHORDS:
            cfg.types = {kind}
            q = KeyboardChordConstruction().generate(rng)
            if not q.construct_keys:  # needs a triple sharp or flat
                assert "Scale Key" in q.prompt
                continue
            keys = [note.midi for note in q.construct_keys]
            assert keys == sorted(keys) and keys[-1] - keys[0] < 12
            assert all(55 <= k <= 79 for k in keys)
            symbol = tonic.name + CHORD_SYMBOLS["letters"][kind]
            lowest = q.construct_keys[0]
            assert q.caption == (
                symbol
                if lowest.pitch_class == tonic.pitch_class
                else f"{symbol}/{lowest.name}"
            )
            assert q.keyboard_range == (55, 79) and not q.choices
            assert Question.from_dict(q.to_dict()) == q


def test_a_range_too_narrow_asks_for_other_settings() -> None:
    """
    Check that a range with no room for a chord asks for a wider one.
    """
    cfg = settings.keyboard_chord_construction
    cfg.low, cfg.high = 60, 64
    exercise = KeyboardChordConstruction()
    q = exercise.generate(random.Random(1))
    assert not q.construct_keys and "Range" in q.prompt
    assert exercise.card_prompt(q) == q.prompt


def test_keys_count_in_any_octave_with_the_same_spacing() -> None:
    """
    Check that the chord counts an octave away, but not in another
    inversion, spread wider, or missing a key.
    """
    settings.keyboard_chord_construction.types = {"major"}
    q = KeyboardChordConstruction().generate(random.Random(2))
    keys = [note.midi for note in q.construct_keys]
    assert q.check_keys(keys) and q.check_keys([k - 12 for k in keys])
    assert not q.check_keys([*keys[1:], keys[0] + 12])
    assert not q.check_keys([keys[0], keys[1] + 12, keys[2] + 12])
    assert not q.check_keys(keys[:2]) and not q.check_keys([])


def test_symbol_style_changes_the_caption_not_the_card() -> None:
    """
    Check that the symbol style rewrites a stored chord's caption and
    leaves its card and its history unchanged, while the other settings
    each keep their own history.
    """
    exercise = KeyboardChordConstruction()
    cfg = settings.keyboard_chord_construction
    cfg.types = {"diminished"}
    q = exercise.generate(random.Random(3))
    before = exercise.settings_signature()
    cfg.symbols = "symbols"
    again = exercise.refresh(q)
    assert again.caption.startswith(q.caption.removesuffix("dim"))
    assert "°" in again.caption and again.item_key() == q.item_key()
    assert exercise.settings_signature() == before
    broken = replace(q, construct_keys=[Note.parse(n) for n in ("C4", "D4")])
    with pytest.raises(ValueError, match="not a chord"):
        exercise.refresh(broken)
    signatures = {before}
    for attribute, value in (
        ("low", 50),
        ("keys", {1}),
        ("types", {"major"}),
        ("inversions", True),
    ):
        default = getattr(cfg, attribute)
        setattr(cfg, attribute, value)
        signatures.add(exercise.settings_signature())
        setattr(cfg, attribute, default)
    assert len(signatures) == 5


def test_panel_edits_are_saved_and_loaded(app: QApplication) -> None:
    """
    Edit each setting in the panel, then load the saved settings into
    fresh defaults.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    panel = settings_panel_for(KeyboardChordConstruction())
    assert isinstance(panel, KeyboardChordConstructionSettingsPanel)
    assert panel.cfg is settings.keyboard_chord_construction
    assert [
        row.title.text()
        for row in (
            panel.range_row,
            panel.scale_key_row,
            panel.chords_row,
            panel.symbols_row,
        )
    ] == [
        f"<b>{name}</b>"
        for name in ("Range", "Scale Key", "Chords", "Chord symbols")
    ]
    panel._set_range(52, 76)
    panel._step("low", delta=-1)
    panel.scale_keys.minor_keys.boxes[-2].setChecked(False)
    panel.types.boxes["minor 7th"].setChecked(False)
    panel._symbols_edited("Symbols")
    panel._inversions_toggled(True)
    edited = settings.KeyboardChordConstructionSettings(
        low=51,
        high=76,
        minor_keys=set(range(-7, 8)) - {-2},
        types=settings.KeyboardChordConstructionSettings().types
        - {"minor 7th"},
        inversions=True,
        symbols="symbols",
    )
    assert settings.keyboard_chord_construction == edited
    settings.keyboard_chord_construction.__dict__.update(
        vars(settings.KeyboardChordConstructionSettings()),
    )
    load_keyboard_chord_construction()
    assert settings.keyboard_chord_construction == edited


def test_chord_is_played_on_the_keys(app: QApplication) -> None:
    """
    Press keys on the practice screen: a wrong chord is cleared for
    another try, Undo lets go of the last key, and the chord an octave
    up is right.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    assert "KeyboardChordConstruction" in EXERCISE_ICONS
    settings.keyboard_chord_construction.low = 36
    view = ExercisePage(KeyboardChordConstruction(), rng=random.Random(4))
    music = view.question_view
    q = view.question
    assert q is not None and music.keyboard is not None
    assert music.keyboard.playable and q.caption in music.prompt.text()
    placement = view.control_area.answers.placement
    assert not placement.answer_button.isEnabled()
    keys = [note.midi for note in q.construct_keys]
    for key in keys[1:]:
        music.press_key(key)
    assert placement.answer_button.isEnabled()
    music.press_key(keys[0] + 12)
    placement.answer_button.click()
    assert view.session.correct == 0 and not view.session.answered
    assert music.place_status.text() == "Not that chord. Try again."
    motion.settle()
    assert music.pressed_keys == []
    for key in (*keys, 30):  # 30 is below the keyboard
        view.controller.played_pitch(key - 12)
    placement.undo_button.click()
    assert music.pressed_keys == [key - 12 for key in keys[:-1]]
    music.press_key(keys[-1] - 12)
    placement.answer_button.click()
    assert view.session.answered and view.session.correct == 0
    view.close()


def test_first_try_is_right(app: QApplication) -> None:
    """
    Check that the right keys on the first try count as correct.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeyboardChordConstruction(), rng=random.Random(7))
    q = view.question
    assert q is not None
    for note in q.construct_keys:
        view.question_view.press_key(note.midi)
    view.question_view.submit_placement()
    assert view.session.answered and view.session.correct == 1
    view.close()


def test_a_final_miss_shows_the_chord(app: QApplication) -> None:
    """
    Check that a miss that ends the question shows the chord asked for,
    and that nothing is graded without keys.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeyboardChordConstruction(), rng=random.Random(8))
    q = view.question
    music = view.question_view
    assert q is not None and music.keyboard is not None
    view.controller.submit_keys([])
    assert view.session.attempts == 0
    view.controller.session = view.session.after_attempt(
        False,
        calendar_review=True,
        shuffle=False,
    )
    view.show_progress(view.controller.session, False)
    view.show_result(
        AnswerResult("keys", False, "C4"),
        mode="Wait",
    )
    assert music.keyboard._lit() == {note.midi for note in q.construct_keys}
    view.close()
