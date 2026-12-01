"""Tests for the Time Signatures lesson and its accented examples."""

from __future__ import annotations

import random
import re
from fractions import Fraction
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from alto.audio import sounds
from alto.exercises import REGISTRY
from alto.exercises.library import (
    BeatConstruction,
    BeatIdentification,
)
from alto.lessons import LESSONS
from alto.lessons.duration import DURATION
from alto.lessons.time_signatures import (
    BEAT_NOTES,
    TIME_SIGNATURES,
    beats_per_measure,
    classify,
    fill_the_measure,
    name_the_grouping,
    simple_or_compound,
    which_beat_note,
)
from alto.settings import (
    COMPOUND_METERS,
    RHYTHM_DURATIONS,
    beat_note,
    metric_levels,
)
from alto.ui.diagrams.reference import NoteReferencePanel
from alto.ui.lessons.lesson import StepView
from alto.ui.shell.home import lesson_icon


def test_the_lesson_follows_duration_and_leads_to_the_beat_exercises(
    app: QApplication,
) -> None:
    """
    Check where the lesson is listed, that it closes once on its last
    step, and that both beat exercises link back to it.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    keys = [lesson.key for lesson in LESSONS]
    assert keys.index("time-signatures") == keys.index("duration") + 1
    assert TIME_SIGNATURES.category == DURATION.category == "Rhythm"
    names = {exercise.__name__ for exercise in REGISTRY}
    assert TIME_SIGNATURES.exercise in names
    assert set(TIME_SIGNATURES.related_exercises) <= names
    assert [step.closing for step in TIME_SIGNATURES.steps] == [
        *[False] * (len(TIME_SIGNATURES.steps) - 1),
        True,
    ]
    icon = lesson_icon(TIME_SIGNATURES)
    assert icon == TIME_SIGNATURES.icon and 'fill="COLOR"' in icon
    assert icon != lesson_icon(DURATION)
    for exercise in (BeatIdentification(), BeatConstruction()):
        panel = NoteReferencePanel(exercise)
        assert panel.lesson_button.toolTip() == "Open Time Signatures"


def test_every_example_fills_its_measures_and_plays_with_accents(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that each step's rhythm fills whole measures of its meter and
    that its button plays it with the meter's accents, a compound beat
    as long as a simple one.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Captures the rhythm instead of playing it.
    """
    preview = Mock()
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(sounds, "play_rhythm", preview)
    meters = []
    for step in TIME_SIGNATURES.steps:
        assert step.accent_beats and step.rhythm
        meter = step.rhythm_meter
        meters.append(meter)
        length = sum(beat_note(value)[2] for value in step.rhythm)
        bar = Fraction(meter[0] * RHYTHM_DURATIONS["whole"], meter[1])
        assert length % bar == 0
        view = StepView(step, rng=random.Random(0))
        assert view.hear_button is not None and view.rhythm is not None
        assert view.rhythm.meter == meter
        view.hear_button.click()
        quarter_ms = 400 if meter in COMPOUND_METERS else 600
        expected = tuple(
            round(quarter_ms * beat_note(value)[2] / 4)
            for value in step.rhythm
        )
        assert preview.call_args.args == (expected,)
        assert preview.call_args.kwargs["levels"] == metric_levels(
            step.rhythm,
            meter=meter,
        )
    assert meters == [(4, 4), (3, 4), (2, 2), (2, 4), (3, 4), (6, 8), (9, 8)]
    first = TIME_SIGNATURES.steps[0].rhythm[:4]
    assert metric_levels(first, meter=(4, 4)) == (1.0, 0.6, 0.8, 0.6)
    six_eight = TIME_SIGNATURES.steps[5]
    assert metric_levels(six_eight.rhythm, meter=(6, 8))[6:] == (1.0, 0.6)


def test_duration_still_clicks_every_note_alike(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that a step without accents keeps its even clicks.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Captures the rhythm instead of playing it.
    """
    preview = Mock()
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(sounds, "play_rhythm", preview)
    step = DURATION.steps[0]
    assert not step.accent_beats
    view = StepView(step)
    assert view.hear_button is not None
    view.hear_button.click()
    assert preview.call_args.kwargs["levels"] == (1.0,) * 4


def test_the_fixed_questions_are_answered_in_the_lesson(
    app: QApplication,
) -> None:
    """
    Check that the top-number and 6/8 questions accept their answers.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    for index, answer in ((1, "3"), (5, "2")):
        view = StepView(TIME_SIGNATURES.steps[index])
        assert view.task is not None and view.task.correct == answer
        button = next(b for b in view.choice_buttons if b.text() == answer)
        button.click()
        assert "Right." in view.feedback.text()


def test_the_beat_note_and_grouping_questions_match_their_signature() -> None:
    """Check every signature the two reading questions can ask about."""
    notes = {}
    groupings = {}
    for seed in range(80):
        task = which_beat_note(random.Random(seed))
        notes[task.prompt] = task
        task = name_the_grouping(random.Random(seed))
        groupings[task.prompt] = task
    assert len(notes) == len(groupings) == 6
    for prompt, task in notes.items():
        top, bottom = map(int, re.findall(r"(\d+)/(\d+)", prompt)[0])
        assert task.correct == BEAT_NOTES[bottom] and str(top) in (
            task.explanation
        )
    for prompt, task in groupings.items():
        top = int(re.findall(r"(\d+)/", prompt)[0])
        assert task.correct == ("", "", "Duple", "Triple", "Quadruple")[top]


def test_each_unfinished_measure_is_filled_by_its_answer() -> None:
    """Check the beat arithmetic in every fill-the-measure question."""
    seen = {}
    for seed in range(80):
        task = fill_the_measure(random.Random(seed))
        seen[task.prompt] = task
    assert len(seen) == 7
    for task in seen.values():
        assert task.correct in task.choices and len(set(task.choices)) == 3
        held, used, left = map(
            int,
            re.findall(r"(\d+) beats?", task.explanation),
        )
        assert used + left == held
        assert task.explanation.endswith(f"for a {task.correct.lower()}.")


def test_the_closing_question_classifies_simple_and_compound() -> None:
    """Check each meter's classification and the choices offered."""
    assert [classify(meter) for meter in ((2, 4), (6, 8), (9, 8))] == [
        "Simple duple",
        "Compound duple",
        "Compound triple",
    ]
    assert beats_per_measure((12, 8)) == 4
    asked = set()
    for seed in range(80):
        task = simple_or_compound(random.Random(seed))
        asked.add(task.correct)
        assert task.correct in task.choices and len(set(task.choices)) == 3
        kind = "eighth notes group" if "Compound" in task.correct else "divide"
        assert kind in task.explanation
    assert len(asked) == 6
