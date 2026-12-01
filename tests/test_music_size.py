"""
Tests for the size of a question's music, set in Settings.
"""

from __future__ import annotations

import random
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import (
    QGuiApplication,
    QScreen,
)
from PySide6.QtWidgets import QPushButton

from alto.exercises.library import (
    ChordConstruction,
    NoteNames,
)
from alto.ui import main_window
from alto.ui.appearance import (
    music_size,
    zoom,
)
from alto.ui.main_window import MainWindow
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
    before = music_size.percent()
    dialog = AppSettingsDialog()
    dialog.categories.setCurrentRow(5)
    assert dialog.appearance_pages.currentIndex() == 4
    dialog.music_size.setValue(150)
    assert view.staff.GAP == pytest.approx(gap / before * 150)
    assert view.staff.minimumHeight() > height
    assert int(store().value(music_size.SETTING)) == 150
    dialog.music_size.setValue(before)
    assert view.staff.GAP == pytest.approx(gap)


@pytest.mark.usefixtures("app")
def test_a_new_question_and_its_editor_are_drawn_at_the_saved_size() -> None:
    """
    Check that a question shown after the size was chosen, and the
    staff it is answered on, are drawn at that size.
    """
    plain = shown(QuestionView(ChordConstruction())).scale_input.GAP
    before = music_size.factor()
    music_size.set_percent(80)
    view = shown(QuestionView(ChordConstruction()), seed=2)
    assert view.scale_input.GAP == pytest.approx(plain / before * 0.8)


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


@pytest.mark.usefixtures("app")
@pytest.mark.parametrize(
    ("height", "percent"),
    [
        (960, 140),
        (938, 140),
        (937, 130),
        (820, 100),
        (700, 80),
        (500, 80),
    ],
)
def test_the_automatic_size_is_the_largest_that_fits_the_window(
    *,
    height: int,
    percent: int,
) -> None:
    """
    Check that the automatic size is the largest step that leaves room
    for the tallest exercise, within its limits.

    Parameters
    ----------
    height : int
        The window's height in pixels. Keyword-only.
    percent : int
        The music size expected for it. Keyword-only.
    """
    assert music_size.fitted_percent(height) == percent
    music_size.fit_window(height)
    assert music_size.automatic() and music_size.percent() == percent


@pytest.mark.usefixtures("app")
def test_the_zoom_leaves_less_room_for_the_music() -> None:
    """
    Check that at a larger zoom the same window fits smaller music,
    since everything around it is drawn larger too.
    """
    assert music_size.fitted_percent(960) == music_size.FIT_MAXIMUM
    zoom.set_percent(110)
    assert music_size.fitted_percent(960) == 110


@pytest.mark.usefixtures("app")
def test_the_music_follows_the_window_until_a_size_is_chosen() -> None:
    """
    Check that resizing the window redraws a question at the size that
    fits, that a size chosen in Settings stops it following, and that
    choosing Automatic again makes it follow once more.
    """
    window = MainWindow()
    window.resize(1100, 960)
    window.show()
    window.open_exercise(NoteNames)
    view = window.navigation.exercise_page
    assert view is not None and view.question_view.staff is not None
    large = view.question_view.staff.GAP
    window.resize(1100, 820)
    assert view.question_view.staff.GAP == pytest.approx(large / 1.4)
    dialog = AppSettingsDialog()
    dialog.categories.setCurrentRow(5)
    dialog.music_size.setValue(120)
    window.resize(1100, 960)
    assert music_size.percent() == 120
    assert view.question_view.staff.GAP == pytest.approx(large / 1.4 * 1.2)
    dialog.music_size.setValue(dialog.music_size.minimum())
    assert dialog.music_size.text() == "Automatic"
    assert view.question_view.staff.GAP == pytest.approx(large)
    window.close()


def test_the_window_opens_no_taller_than_most_of_the_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Check that a new window opens at its full height on a tall screen
    and at most of a short one's, where the music then fits it.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Puts screens of two heights in place of the real one.
    """
    screen = Mock(spec=QScreen)
    monkeypatch.setattr(QGuiApplication, "primaryScreen", lambda: screen)
    screen.availableGeometry.return_value = QRect(0, 0, 1920, 1400)
    assert main_window.default_size()[1] == main_window.DEFAULT_HEIGHT
    screen.availableGeometry.return_value = QRect(0, 0, 1366, 728)
    height = main_window.default_size()[1]
    assert height == int(728 * main_window.SCREEN_FRACTION)
    assert music_size.fitted_percent(height) == music_size.FIT_MINIMUM
