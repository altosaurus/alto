"""
Tests for the size of a question's music, set in Settings.
"""

from __future__ import annotations

import random

import pytest
from PySide6.QtWidgets import QPushButton

from alto.exercises.library import (
    ChordConstruction,
    NoteNames,
)
from alto.ui.appearance import music_size
from alto.ui.practice.question_view import QuestionView
from alto.ui.preferences.app_settings import AppSettingsDialog
from alto.ui.store import store


def shown(view: QuestionView, *, seed: int = 1) -> QuestionView:
    """
    Show a question of the view's exercise.

    Parameters
    ----------
    view : QuestionView
        The view to show a question in.
    seed : int, default 1
        Picks the question. Keyword-only.

    Returns
    -------
    QuestionView
        The same view, with its question on screen.
    """
    assert view.exercise is not None
    question = view.exercise.generate(random.Random(seed))
    view.show_question(question, interval_voices=False)
    return view


@pytest.mark.usefixtures("app")
def test_the_music_size_page_resizes_the_staves_on_screen() -> None:
    """
    Check that the field on the Music size page redraws the staff of a
    question already showing at the new size, and saves the size.
    """
    view = shown(QuestionView(NoteNames()))
    assert view.staff is not None
    gap, height = view.staff.GAP, view.staff.minimumHeight()
    dialog = AppSettingsDialog()
    dialog.categories.setCurrentRow(5)
    assert dialog.appearance_pages.currentIndex() == 4
    dialog.music_size.setValue(150)
    assert view.staff.GAP == pytest.approx(gap / 1.4 * 1.5)
    assert view.staff.minimumHeight() > height
    assert int(store().value(music_size.SETTING)) == 150
    dialog.music_size.setValue(140)
    assert view.staff.GAP == pytest.approx(gap)


@pytest.mark.usefixtures("app")
def test_a_new_question_and_its_editor_are_drawn_at_the_saved_size() -> None:
    """
    Check that a question shown after the size was chosen, and the
    staff it is answered on, are drawn at that size.
    """
    plain = shown(QuestionView(ChordConstruction())).scale_input.GAP
    music_size.set_percent(80)
    view = shown(QuestionView(ChordConstruction()), seed=2)
    assert view.scale_input.GAP == pytest.approx(plain / 1.4 * 0.8)


@pytest.mark.usefixtures("app")
def test_the_music_size_stays_within_its_limits() -> None:
    """
    Check that a saved size out of range is read inside the limits, and
    that the field cannot go past them.
    """
    store().setValue(music_size.SETTING, 3)
    assert music_size.percent() == music_size.MINIMUM
    dialog = AppSettingsDialog()
    dialog.categories.setCurrentRow(5)
    dialog.music_size.setValue(1000)
    assert music_size.percent() == music_size.MAXIMUM


@pytest.mark.usefixtures("app")
def test_the_appearance_overview_links_to_the_music_size_page() -> None:
    """
    Check that the Appearance heading shows the overview, which opens
    the Music size page.
    """
    dialog = AppSettingsDialog()
    dialog.categories.setCurrentRow(0)
    assert dialog.appearance_pages.currentIndex() == 5
    overview = dialog.appearance_pages.currentWidget()
    (link,) = [
        button
        for button in overview.findChildren(QPushButton)
        if button.accessibleName() == "Music size"
    ]
    link.click()
    assert dialog.appearance_pages.currentIndex() == 4
