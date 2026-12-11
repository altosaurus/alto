"""Tests for the options guide on the help pane's Options tab."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

import pytest

from alto.exercises.library import (
    ChordConstruction,
    KeyboardIntervals,
    KeySignatureConstruction,
    KeySignatures,
)
from alto.ui.diagrams.keyboard import KeyboardWidget
from alto.ui.notation.staff import StaffWidget
from alto.ui.practice.controls_panel import ControlsPanel
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.options_guide import (
    KEY_CONSTRUCTION_OPTIONS,
    OptionsGuide,
)
from alto.ui.practice.settings.settings_menu import MenuRow
from alto.ui.store import store
from alto.ui.widgets import HELP_TAB_SETTING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


@pytest.mark.parametrize("exercise", [KeySignatures, KeyboardIntervals])
def test_identification_help_matches_the_question_and_settings(
    app: QApplication,
    exercise: type[KeySignatures | KeyboardIntervals],
) -> None:
    """
    Check the identification example and its guide to the settings.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    exercise : type
        Identification exercise whose guide is displayed.
    """
    view = ExercisePage(exercise())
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
    (picture,) = controls.pictures
    if exercise is KeyboardIntervals:
        assert isinstance(picture, KeyboardWidget)
        assert (picture.highlight, picture.additional_highlights) == (60, {66})
    else:
        assert isinstance(picture, StaffWidget)
        assert (picture.key, picture.caption) == (2, "_ Major")
    switch.buttons[2].click()
    options = help_panel.pages.currentWidget()
    assert isinstance(options, OptionsGuide)
    menu = view.settings_panel.stack.widget(0)
    assert menu is not None
    assert [name.text() for name in options.names] == [
        row.title.text().removeprefix("<b>").removesuffix("</b>")
        for row in menu.findChildren(MenuRow)
    ]
    view.close()


def test_key_signature_construction_help_explains_each_setting(
    app: QApplication,
) -> None:
    """
    Check that the help pane has About, Controls and Options, that the
    Options tab names every row of the settings pane in its order, and
    that the tab is remembered by name.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    store().setValue(HELP_TAB_SETTING, "About")
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(1))
    panel = view.help_panel
    switch = panel.switch
    assert switch is not None
    assert [b.text() for b in switch.buttons] == [
        "About",
        "Controls",
        "Options",
    ]
    switch.buttons[2].click()
    guide = panel.pages.currentWidget()
    assert isinstance(guide, OptionsGuide)
    # the guide follows the settings pane's own rows, by name and order
    menu = view.settings_panel.stack.widget(0)
    assert menu is not None
    rows = [
        row.title.text().removeprefix("<b>").removesuffix("</b>")
        for row in menu.findChildren(MenuRow)
    ]
    names = [name.text() for name in guide.names]
    assert names == rows
    assert names == [note.name for note in KEY_CONSTRUCTION_OPTIONS]
    assert store().value(HELP_TAB_SETTING) == "Options"
    chord = ExercisePage(ChordConstruction(), rng=random.Random(1))
    # Chord Construction has no Options tab, so its help opens on About
    assert chord.help_panel.pages.currentIndex() == 0
    again = ExercisePage(KeySignatureConstruction(), rng=random.Random(2))
    assert isinstance(again.help_panel.pages.currentWidget(), OptionsGuide)
    store().setValue(HELP_TAB_SETTING, "About")
    text = KeySignatureConstruction().instructions()
    assert "<b>Options</b> explains the settings" in text
