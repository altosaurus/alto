"""Tests for the controls guide on the help pane's Controls tab."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from alto.exercises.library import (
    ChordConstruction,
    KeySignatureConstruction,
    NoteNames,
)
from alto.ui.notation.staff_input import (
    PREVIEW,
    SELECTED,
    ScaleInput,
)
from alto.ui.practice.controls_panel import (
    CHORD_KEYS,
    CHORD_MOUSE,
    FORK_KEYS,
    FORK_MOUSE,
    FORK_SCALE,
    ControlsPanel,
    controls_panel_for,
)
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.key_fork import (
    FORK_W,
    KeyFork,
)
from alto.ui.store import store
from alto.ui.widgets import HELP_TAB_SETTING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


def test_chord_construction_help_has_a_controls_tab(
    app: QApplication,
) -> None:
    """
    Check that Chord Construction's help pane switches between About
    and its controls guide, and that an exercise without a guide shows
    only its help, with no switch.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    plain = ExercisePage(NoteNames(), rng=random.Random(1))
    assert plain.help_panel.switch is None
    assert plain.help_panel.pages.count() == 1
    store().setValue(HELP_TAB_SETTING, "About")
    view = ExercisePage(ChordConstruction(), rng=random.Random(1))
    panel = view.help_panel
    switch = panel.switch
    assert switch is not None
    assert [b.text() for b in switch.buttons] == ["About", "Controls"]
    assert isinstance(panel.pages.widget(1), ControlsPanel)
    assert panel.pages.currentIndex() == 0
    assert view.help_pane.open_width > plain.help_pane.open_width
    view.show()
    view.toolbar.help_btn.setChecked(True)
    switch.buttons[1].click()
    assert panel.pages.currentIndex() == 1
    view.close()


def test_the_help_pane_remembers_the_tab_chosen_last(
    app: QApplication,
) -> None:
    """
    Check that the next help pane opens on the tab chosen last, so a
    learner who uses the controls guide lands on it again.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    store().setValue(HELP_TAB_SETTING, "About")
    first = ExercisePage(ChordConstruction(), rng=random.Random(1))
    assert first.help_panel.switch is not None
    first.help_panel.switch.buttons[1].click()
    again = ExercisePage(ChordConstruction(), rng=random.Random(2))
    assert again.help_panel.pages.currentIndex() == 1
    assert again.help_panel.switch is not None
    assert again.help_panel.switch.current() == 1
    assert store().value(HELP_TAB_SETTING) == "Controls"
    store().setValue(HELP_TAB_SETTING, 1)  # as an earlier version saved it
    old = ExercisePage(ChordConstruction(), rng=random.Random(3))
    assert old.help_panel.pages.currentIndex() == 1
    store().setValue(HELP_TAB_SETTING, "Nowhere")
    odd = ExercisePage(ChordConstruction(), rng=random.Random(4))
    assert odd.help_panel.pages.currentIndex() == 0
    store().setValue(HELP_TAB_SETTING, "About")


def test_the_pictures_show_each_mouse_step_as_the_exercise_draws_it(
    app: QApplication,
) -> None:
    """
    Check that the pictures show the pale next note, the next note's
    sign, and a selected note with its ×, and that they take neither
    the mouse nor the keyboard.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    panel = controls_panel_for(ChordConstruction())
    assert panel is not None
    place, sign, select = panel.pictures
    assert isinstance(place, ScaleInput) and isinstance(sign, ScaleInput)
    assert isinstance(select, ScaleInput)
    assert [str(n) for n in place.columns[0]] == ["C4", "E4"]
    assert place.note_colors[0, place.columns[0][1]] == PREVIEW
    assert [str(n) for n in sign.columns[0]] == ["C4", "E♭4"]
    assert sign.notes == place.notes
    chosen = select.focus
    assert chosen is not None and str(chosen) == "E4"
    assert select.note_colors[0, chosen] == SELECTED
    panel.resize(400, 900)
    panel.show()
    select.grab()  # the × is placed beside the note as it is drawn
    assert select.remove_rect() is not None
    for picture in panel.pictures:
        assert picture.testAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
        )
        assert picture.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert picture.accessibleName()
    assert len(panel.pictures) == len(CHORD_MOUSE)
    panel.close()


def test_the_keyboard_list_puts_each_key_on_a_cap(app: QApplication) -> None:
    """
    Check that every key of the list is drawn on a cap, and that the
    range from A to G has a plain ellipsis between its caps.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    panel = controls_panel_for(ChordConstruction())
    assert panel is not None
    names = [cap.text() for cap in panel.keycaps]
    assert names == [name for keys, _ in CHORD_KEYS for name in keys]
    assert {"Return", "Delete", "Backspace", "Page Up"} <= set(names)
    for cap in panel.keycaps:
        assert (cap.styleSheet() == "") == (cap.text() == "…")


def test_chord_construction_help_points_to_the_controls_tab() -> None:
    """Check that the help text says where to find the controls."""
    text = ChordConstruction().instructions()
    assert "<b>Controls</b> shows how to place" in text
    assert "Right click" not in text and "Page Up" not in text


def test_key_signature_construction_shows_the_fork_in_its_controls(
    app: QApplication,
) -> None:
    """
    Check that the guide draws each mouse step on a smaller fork that
    takes neither the mouse nor the keyboard, puts the words under it,
    and lists the fork's keys; and that the real fork has no tooltip.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    """
    view = ExercisePage(KeySignatureConstruction(), rng=random.Random(1))
    panel = view.help_panel.pages.widget(1)
    assert isinstance(panel, ControlsPanel)
    assert [cap.text() for cap in panel.keycaps] == [
        name for keys, _ in FORK_KEYS for name in keys
    ]
    forks = [p for p in panel.pictures if isinstance(p, KeyFork)]
    assert [fork.value for fork in forks] == [s.value for s in FORK_MOUSE]
    for fork in forks:
        assert fork.locked and fork.width() < FORK_W
        assert fork.width() == round(FORK_W * FORK_SCALE)
        assert fork.testAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
        )
        assert fork.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert fork.accessibleName() and not fork.accessibleDescription()
        assert not fork.grab().isNull()
    real = view.question_view.editor
    assert isinstance(real, KeyFork)
    assert not real.toolTip() and real.accessibleDescription()
    text = KeySignatureConstruction().instructions()
    assert "<b>Controls</b> shows how to pick" in text
    assert "Up or Right arrow" not in text
