"""
Tests for limiting exercises to the sounding instrument's natural range.

With the limit on, exercises ask only what the instrument can play, and
the range, interval and key settings stop at its limits. With it off,
the learner's own choices are untouched.
"""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
)

from alto import settings
from alto.audio import INSTRUMENT_BY_KEY, Instrument, sounds
from alto.exercises.base import REGISTRY, PicturePosition, Question
from alto.exercises.library import (
    ArpeggioNames,
    ChordQualities,
    IntervalNames,
    KeyboardIntervals,
    KeyboardNotes,
    NoteNames,
    ScaleIdentification,
)
from alto.exercises.packs import (
    PackExercise,
    load_packs,
)
from alto.instrument_packs import read_range
from alto.learning import Database, Learner
from alto.theory.pitch import Note
from alto.ui import main_window
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.practice.settings.keyboard_intervals import (
    KeyboardIntervalSettingsPanel,
)
from alto.ui.practice.settings.keyboard_notes import KeyboardSettingsPanel
from alto.ui.practice.settings.pack_settings_panel import (
    PackKeyboardSettingsPanel,
    PackSettingsPanel,
)
from alto.ui.practice.settings.settings_menu import RangeEditor
from alto.ui.preferences import app_settings
from alto.ui.preferences.instrument_picker import (
    InstrumentPicker,
    load_range_limit,
    save_range_limit,
)
from alto.ui.store import store
from test_harpsichord_pack import _install as install_harpsichord
from test_harpsichord_pack import _intervals
from test_instrument_packs import isolated_packs  # noqa: F401  # the autouse fixture that keeps registrations local
from viola_pack import FOLDER as VIOLA_FOLDER

if TYPE_CHECKING:
    from collections.abc import Callable


def limit_to(instrument: str) -> tuple[int, int]:
    """
    Choose an instrument and limit exercises to its range.

    Parameters
    ----------
    instrument : str
        The instrument's key.

    Returns
    -------
    tuple of (int, int)
        The range the exercises are now limited to.
    """
    sounds.instrument = instrument
    sounds.limit_to_range = True
    window = settings.natural_range()
    assert window is not None
    return window


def pack_exercise(suffix: str) -> type[PackExercise]:
    """
    Find an installed plugin exercise by the end of its class name.

    Parameters
    ----------
    suffix : str
        The end of the exercise's class name, its id in the plugin.

    Returns
    -------
    type of PackExercise
        The exercise.
    """
    found = next(c for c in REGISTRY if c.__name__.endswith(suffix))
    assert issubclass(found, PackExercise)
    return found


def instruments_page() -> app_settings.AppSettingsDialog:
    """
    Open the settings on the Instruments page.

    Returns
    -------
    AppSettingsDialog
        The settings, with the instrument picker built.
    """
    dialog = app_settings.AppSettingsDialog()
    (item,) = dialog.categories.findItems(
        "\u2003Instruments",
        Qt.MatchFlag.MatchExactly,
    )
    dialog.categories.setCurrentItem(item)
    return dialog


def test_each_instrument_has_a_natural_range() -> None:
    """
    Give every built-in instrument a range inside the recordings it has,
    or near them, with the piano's the whole piano.
    """
    assert INSTRUMENT_BY_KEY["piano"].playable_range == settings.KEYBOARD_FULL
    for instrument in INSTRUMENT_BY_KEY.values():
        low, high = instrument.playable_range
        assert 21 <= low < high <= 108, instrument.key
    assert INSTRUMENT_BY_KEY["flute"].playable_range == (60, 96)
    assert INSTRUMENT_BY_KEY["horn"].playable_range == (34, 77)


def test_a_sound_without_a_range_uses_its_recordings(tmp_path: Path) -> None:
    """
    Fall back to the span of the recordings, or of the files in the
    folder, or the whole piano.

    Parameters
    ----------
    tmp_path : Path
        A folder of recordings.
    """
    assert Instrument(
        "x",
        label="X",
        folder="x",
        samples=tuple([(50, tmp_path), (70, tmp_path)]),
    ).playable_range == (50, 70)
    assert Instrument(
        "flute2",
        label="Flute",
        folder="samples/flute",
    ).playable_range == (59, 97)
    assert Instrument(
        "none",
        label="None",
        folder="samples/nothing-here",
    ).playable_range == (21, 108)


def test_the_limit_is_off_until_asked_for() -> None:
    """
    Say nothing about a range until the learner limits exercises, then
    give the sounding instrument's.
    """
    assert sounds.natural_range() is None and settings.natural_range() is None
    sounds.instrument = "flute"
    sounds.limit_to_range = True
    assert sounds.natural_range() == (60, 96) and settings.natural_range() == (
        60,
        96,
    )
    assert sounds.natural_range("horn") == (
        34,
        77,
    )  # an exercise may sound another instrument than the learner's


def test_the_choice_is_saved_and_read_back() -> None:
    """
    Remember whether exercises keep to the instrument's range.
    """
    sounds.limit_to_range = True
    save_range_limit()
    sounds.limit_to_range = False
    load_range_limit()
    assert settings.natural_range() is not None
    store().setValue("audio/limitToRange", "not a choice")
    load_range_limit()
    assert settings.natural_range() is None


def test_the_sound_settings_have_the_switch(app: QApplication) -> None:
    """
    Offer the check box on the Sound page, and tell the window when the
    limit or the instrument changes under it.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    del app
    picker = InstrumentPicker()
    seen: list[bool] = []
    picker.range_limit_changed.connect(seen.append)
    picker.limit.setChecked(True)
    assert (
        sounds.limit_to_range
        and seen == [True]
        and str(store().value("audio/limitToRange")) == "true"
    )
    picker.limit.setChecked(False)
    assert not sounds.limit_to_range and seen == [True, False]
    assert "unnatural" in picker.advisory.text() and picker.advisory.wordWrap()
    picker.show_group("Flute")
    facts = [
        widget.text()
        for widget in (
            picker.facts.itemAt(i).widget()
            for i in range(picker.facts.count())
        )
        if isinstance(widget, QLabel)
    ]
    assert "C4 to C7" in facts
    dialog = instruments_page()
    dialog.instruments.use("marimba")  # with the limit off, nothing changes
    assert not dialog.range_changed
    dialog.instruments.limit.setChecked(True)
    assert dialog.range_changed
    again = instruments_page()
    again.instruments.use("piano")  # with the limit on, the range changes
    assert again.range_changed


def test_the_window_rebuilds_the_exercises_once_the_settings_close(
    app: QApplication,
) -> None:
    """
    Remake the open page, so its settings show the new limits, only
    when the range changed in the settings.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    del app
    window = main_window.MainWindow()
    rebuilds = QSignalSpy(window.preferences.rebuild_requested)
    window.open_settings()
    dialog = window.preferences.dialog
    assert dialog is not None
    dialog.close()
    assert rebuilds.count() == 0
    window.open_settings()
    dialog = window.preferences.dialog
    assert dialog is not None
    dialog.range_changed = True
    dialog.close()
    assert rebuilds.count() == 1
    window.close()


def test_staff_ranges_stop_at_the_instruments_range() -> None:
    """
    Narrow the notes a clef asks to the instrument's, restoring the
    learner's own range when the limit is off.
    """
    own = settings.NoteNameSettings(ranges={"treble": (22, 52)})
    assert own.range_for("treble") == (22, 52)
    limit_to("flute")  # C4 to C7
    assert own.range_for("treble") == (28, 49) and own.unlimited_range_for(
        "treble",
    ) == (22, 52)
    assert settings.NoteNameSettings().range_for("bass") == (
        28,
        40,
    )  # the bass range, F1 to A5, narrowed to C4 to A5
    sounds.limit_to_range = False
    assert own.range_for("treble") == (22, 52)


def test_a_range_beyond_the_instrument_becomes_its_nearest_note() -> None:
    """
    Keep something to ask when the learner's range is wholly outside the
    instrument's.
    """
    limit_to("flute")
    assert settings.limit_steps(2, high=8) == (
        28,
        28,
    )  # below the flute: its lowest note
    assert settings.limit_steps(60, high=70) == (
        49,
        49,
    )  # above it: its highest
    assert settings.limit_keys(100, high=108) == (
        95,
        96,
    ) and settings.limit_keys(20, high=30, spread=0) == (60, 60)


def test_the_note_range_pickers_stop_at_the_instrument(
    app: QApplication,
) -> None:
    """
    Stop a range editor at the instrument's limits and show the notes
    the exercise now asks.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    del app
    assert (
        RangeEditor("treble", low=22, high=52).limits
        == settings.RANGE_LIMITS["treble"]
    )
    limit_to("flute")
    editor = RangeEditor("treble", low=28, high=49)
    assert editor.limits == (28, 49)


def test_intervals_too_wide_for_the_instrument_are_unavailable() -> None:
    """
    Count fewer written positions in a clef's range, so wide intervals
    cannot be asked.
    """
    cfg = settings.IntervalSettings(ranges={"treble": (22, 52)})
    assert cfg.staff_span("treble") == 31
    limit_to("flute")
    assert (
        cfg.staff_span("treble") == 22
    )  # C4 to C7 is the 22 positions between the staff steps 28 and 49


@pytest.mark.parametrize(
    "instrument",
    ["flute", "horn", "vibraphone", "viola_bowed", "marimba"],
)
@pytest.mark.parametrize(
    "exercise",
    [
        NoteNames,
        KeyboardNotes,
        IntervalNames,
        KeyboardIntervals,
        ScaleIdentification,
        ChordQualities,
        ArpeggioNames,
    ],
)
def test_exercises_ask_only_what_the_instrument_plays(
    exercise: type,
    instrument: str,
) -> None:
    """
    Draw questions whose notes all lie in the instrument's range.

    Parameters
    ----------
    exercise : type
        The exercise.
    instrument : str
        The instrument the limit follows.
    """
    window = limit_to(instrument)
    rng = random.Random(7)
    asked = [exercise().draw(rng) for _ in range(30)]
    assert all(question.fits(window) for question in asked)


def test_a_question_reports_its_pitches_and_whether_they_fit() -> None:
    """
    Gather the pitches a question draws, whatever it uses to show them.
    """
    staff = Question(
        "?",
        choices=["a"],
        answer="a",
        staff=[[Note.parse("C4"), Note.parse("E4")]],
    )
    keyboard = Question(
        "?",
        choices=["a"],
        answer="a",
        keyboard=Note.parse("A3"),
        keyboard_notes=[Note.parse("B3")],
    )
    place = Question(
        "?",
        choices=[],
        answer="C5",
        construct=Note.parse("C5"),
        construct_scale=[Note.parse("D5")],
    )
    marked = Question(
        "?",
        choices=["a"],
        answer="a",
        picture=PicturePosition("x", (0, 0), note="G4"),
    )
    chord = Question(
        "?",
        choices=["a"],
        answer="a",
        picture=PicturePosition("x", (0, 0), notes=("C4", "E4")),
    )
    assert staff.sounding_midis() == [
        60,
        64,
    ] and keyboard.sounding_midis() == [59, 57]
    assert (
        place.sounding_midis() == [72, 74]
        and marked.sounding_midis() == [67]
        and chord.sounding_midis() == [60, 64]
    )
    assert (
        staff.fits((60, 64)) and not staff.fits((61, 64)) and staff.fits(None)
    )


def test_an_exercise_that_cannot_fit_asks_anyway() -> None:
    """
    Give up after a number of tries instead of looping forever, when no
    question fits the range.
    """

    class Low(NoteNames):
        """
        Ask only a note far below any instrument.
        """

        def generate(self, rng: random.Random) -> Question:
            """
            Make a question about a low note.

            Parameters
            ----------
            rng : random.Random
                Unused.

            Returns
            -------
            Question
                One that does not fit.
            """
            del rng
            return Question(
                "?",
                choices=["a"],
                answer="a",
                keyboard=Note.parse("C1"),
            )

    limit_to("flute")
    assert Low().draw(random.Random(1), tries=3).keyboard == Note.parse("C1")


def test_stored_questions_outside_the_range_are_not_replayed() -> None:
    """
    Skip a question learned before the limit was set when it lies
    outside the instrument's range.
    """
    database = Database()
    learner = Learner(database, profile=database.add_profile("Ada"))
    exercise = NoteNames()
    rng = random.Random(3)
    for _ in range(40):  # practice some low notes without a limit
        question = exercise.draw(rng)
        learner.record(
            exercise,
            question=question,
            answer=question.answer,
            correct=True,
            attempt_no=1,
            seconds=0.8,
        )
    window = limit_to("flute")
    for _ in range(25):
        assert learner.pick(exercise, rng=rng).fits(window)


def test_the_keyboard_settings_follow_the_instrument(
    app: QApplication,
) -> None:
    """
    Show, step and fill the keyboard range within the instrument's, and
    give back the learner's range when the limit is off.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    del app
    cfg = settings.KeyboardSettings(low=36, high=108)
    panel = KeyboardSettingsPanel(cfg)
    assert (panel.low_label.text(), panel.high_label.text()) == ("C2", "C8")
    limit_to("flute")
    panel._refresh_range()
    assert (panel.low_label.text(), panel.high_label.text()) == (
        "C4",
        "C7",
    ) and (cfg.low, cfg.high) == (36, 108)
    assert (
        panel.span.full == (60, 96) and not panel.arrows["low"][0].isEnabled()
    )
    panel._step("high", delta=5)
    assert (cfg.low, cfg.high) == (60, 96)
    panel.entire.click()
    assert (cfg.low, cfg.high) == (60, 96)
    sounds.limit_to_range = False
    assert (
        KeyboardSettingsPanel(
            settings.KeyboardSettings(low=36, high=108),
        ).low_label.text()
        == "C2"
    )


def test_keyboard_intervals_follow_the_instrument(app: QApplication) -> None:
    """
    Keep the keyboard interval range inside the instrument's, and drop
    the intervals that no longer fit.

    Parameters
    ----------
    app : QApplication
        Shared Qt application.
    """
    del app
    cfg = settings.KeyboardIntervalSettings(
        low=36,
        high=108,
        intervals=set(range(1, 70)),
    )
    assert cfg.limited_bounds() == cfg.bounds() == (36, 108)
    limit_to("vibraphone")  # F3 to F6
    assert cfg.limited_bounds() == (53, 89)
    assert cfg.bounds() == (36, 108)  # the learner's own choice is kept
    assert max(cfg.active_intervals()) == 36
    panel = KeyboardIntervalSettingsPanel(cfg)
    assert (panel.low_label.text(), panel.high_label.text()) == (
        "F3",
        "F6",
    ) and panel.span.full == (53, 89)
    panel._step("high", delta=10)
    assert cfg.limited_bounds() == (53, 89)
    panel.entire.click()
    assert cfg.limited_bounds() == (53, 89)
    assert (cfg.low, cfg.high) == (
        53,
        89,
    )  # a range the learner sets is saved as the limit makes it
    sounds.limit_to_range = False
    assert settings.KeyboardIntervalSettings(low=36, high=108).bounds() == (
        36,
        108,
    )


def test_a_plugin_keyboard_exercise_follows_the_sounding_instrument(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Narrow a plugin's keyboard range to the instrument that sounds in
    it, which can be another than the pack's own.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    assert install_harpsichord(tmp_path) == []
    exercise = _intervals()
    cls = type(exercise)
    assert (
        cls.key_limits() == cls.key_span == (28, 89)
        and cls.sounding_range() is None
    )
    sounds.limit_to_range = True
    assert cls.sounding_range() == (
        28,
        89,
    )  # the harpsichord's own keyboards, E1 to F6
    assert cls.chosen_keys() == cls.key_default
    settings.pack_exercises[cls.__name__] = settings.PackExerciseSettings(
        clefs={"alto"},
        sound="flute",
        keys=(30, 80),
    )
    assert (
        cls.sounding_range() == (60, 96)
        and cls.key_limits() == (60, 89)
        and cls.chosen_keys() == (60, 80)
    )
    panel = PackKeyboardSettingsPanel(cls)
    assert panel.span is not None and panel.span.full == (60, 89)
    assert (panel.low_label.text(), panel.high_label.text()) == ("C4", "G♯5")
    panel._step("low", delta=-5)
    panel._set_keys(
        20,
        30,
    )  # a range wholly below the flute's cannot be chosen
    assert cls.chosen_keys() == (60, 80)
    settings.pack_exercises[cls.__name__].keys = (
        30,
        40,
    )  # one chosen before the limit was set
    assert cls.chosen_keys() == (60, 61)
    panel.entire.click()
    assert panel.cfg.keys == (60, 89)
    cards = exercise.active_cards()
    assert cards and all(card.fits((60, 96)) for card in cards)
    settings.pack_exercises.pop(cls.__name__, None)


def install_viola(
    tmp_path: Path,
    *,
    edit: Callable[[dict], None] | None = None,
) -> None:
    """
    Install the viola example, optionally with its manifest changed.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    edit : callable or None, default None
        Changes the parsed manifest. Keyword-only.
    """
    folder = tmp_path / "plugins" / "viola"
    shutil.copytree(VIOLA_FOLDER, folder)
    if edit is not None:
        data = json.loads((folder / "pack.json").read_text())
        edit(data)
        (folder / "pack.json").write_text(json.dumps(data))
    assert load_packs(tmp_path / "plugins") == []


def test_a_plugin_note_exercise_follows_the_instrument(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Ask only the notes the instrument plays, and stop the range picker
    at them.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    install_viola(
        tmp_path,
        edit=lambda m: m["instruments"][0].update(range=["C3", "D4"]),
    )  # a viola that plays two octaves
    cls = pack_exercise("first-position")
    every = cls().active_cards()
    assert any(
        Note.parse(card.fingerboard.note).midi > 62
        for card in every
        if card.fingerboard
    )
    sounds.limit_to_range = True
    assert cls.sounding_range() == (48, 62)  # the pack's own instrument
    cards = cls().active_cards()
    assert cards and all(
        Note.parse(card.fingerboard.note).midi <= 62
        for card in cards
        if card.fingerboard
    )
    assert (
        cls().practice_signature() != cls.catalog_signature
    )  # cards from a limited range are tracked on their own
    settings.pack_exercises[cls.__name__] = settings.PackExerciseSettings(
        clefs={"alto"},
        sound="horn",
    )
    assert cls.sounding_range() == (
        34,
        77,
    )  # the learner chose another instrument for this exercise
    panel = PackSettingsPanel(cls)
    assert (
        panel._limits("alto") == cls.step_limits()
        and panel._range_for("alto") == cls.step_range()
    )
    settings.pack_exercises.pop(cls.__name__, None)


def test_picture_questions_with_pitches_are_filtered(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Keep only the picture questions whose recorded pitch the instrument
    plays, when the exercise has no range setting.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    install_viola(tmp_path)
    parts = pack_exercise("viola-parts")
    sounds.limit_to_range = True
    sounds.instrument = "viola_bowed"
    assert parts().active_cards() and len(parts().active_cards()) == len(
        parts.cards,
    )  # none of its cards sounds a note


@pytest.mark.parametrize(
    ("value", "expected"),
    [(["C3", "E6"], (48, 88)), (None, None)],
)
def test_a_manifest_can_give_an_instrument_range(
    value: object,
    expected: tuple[int, int] | None,
) -> None:
    """
    Read the range of an instrument from its manifest, or leave it to
    the keyboards and recordings.

    Parameters
    ----------
    value : object
        The manifest's ``range``.
    expected : tuple of (int, int) or None
        What it reads as.
    """
    assert read_range(value, where="pack.v.va") == expected


@pytest.mark.parametrize(
    "value",
    [["C3"], "C3 to E6", ["E6", "C3"], ["C3", "C3"], [3, 4]],
)
def test_a_bad_instrument_range_is_refused(value: object) -> None:
    """
    Refuse a range that is not two pitches, lowest first.

    Parameters
    ----------
    value : object
        The manifest's ``range``.
    """
    with pytest.raises(ValueError, match="range of pack.v.va|note"):
        read_range(value, where="pack.v.va")


def test_a_plugin_instrument_declares_or_inherits_its_range(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Use the manifest's range, else the span of the instrument's
    keyboards, else the span of its recordings.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    install_viola(
        tmp_path,
        edit=lambda m: m["instruments"][0].update(range=["C3", "E6"]),
    )
    assert INSTRUMENT_BY_KEY["pack.viola.bowed-viola"].natural_range == (
        48,
        88,
    )
    assert INSTRUMENT_BY_KEY["pack.viola.bowed-viola"].playable_range == (
        48,
        88,
    )


def test_a_plugin_keyboard_instrument_defaults_to_its_keyboards(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Take a keyboard instrument's range from its keyboards when the
    manifest gives none.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    assert install_harpsichord(tmp_path) == []
    assert INSTRUMENT_BY_KEY[
        "pack.harpsichord.flemish-harpsichord"
    ].natural_range == (28, 89)  # E1 to F6


def test_the_view_shows_the_limited_range(
    tmp_path: Path,
    app: QApplication,
) -> None:
    """
    Open an exercise with a limit set and see the settings panel stop at
    the instrument.

    Parameters
    ----------
    tmp_path : Path
        The plugins folder's parent.
    app : QApplication
        Shared Qt application.
    """
    del app
    limit_to("flute")
    page = ExercisePage(KeyboardNotes(), rng=random.Random(2))
    question = page.controller.question
    assert question is not None and question.fits((60, 96))
