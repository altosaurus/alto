"""Figured bass notation and playback in the lesson."""

import random
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from alto.audio import sounds
from alto.lessons.figured_bass import FIGURED_BASS
from alto.theory.pitch import Note
from alto.ui.lessons.lesson import StepView


@pytest.mark.parametrize("width", [380, 960])
def test_figures_and_realizations(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    width: int,
) -> None:
    """
    Read the figures below the note and follow the chord at its onset.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Captures the playback request.
    width : int
        Available lesson width.
    """
    sample = Mock()
    monkeypatch.setattr(sounds, "play_sample", sample)
    for step in FIGURED_BASS.steps[:-1]:
        view = StepView(step, rng=random.Random(0))
        view.resize(width, 600)
        view.show()
        app.processEvents()
        bass, realization = view.staves
        (row,) = bass.lesson_systems(bass.width())
        (chord_row,) = realization.lesson_systems(realization.width())
        assert row.bottoms == chord_row.bottoms
        figures = row.figures_rect
        assert figures.center().x() == pytest.approx(row.centers[0])
        assert figures.top() > row.bottoms["bass"]
        assert bass.rect().contains(figures.toAlignedRect())
        ink = bass.grab().toImage().copy(figures.toAlignedRect())
        assert any(
            ink.pixelColor(x, y).lightness() < 100
            for x in range(ink.width())
            for y in range(ink.height())
        )
        assert " over ".join(step.staves[0].figures) in bass.accessibleName()
        assert bass.clef == realization.clef == "bass"
        assert bass.columns == [[realization.columns[0][0]]]
        assert view.hear_button is not None
        view.hear_button.click()
        assert sample.call_args.args[0] == realization.columns
        assert realization.columns == [
            [Note.parse(name) for name in step.hear[0]],
        ]
        onset = sample.call_args.kwargs["on_step"]
        onset(0)
        assert bass.playback_column == realization.playback_column == 0
        onset(None)
        assert bass.playback_column is realization.playback_column is None
        view.close()
