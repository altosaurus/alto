"""
`settings_panel_for`, which picks the settings panel for any exercise,
and the rows that every exercise's panel shares.

Each exercise with settings has a panel: a menu of rows (Clefs, Range,
Key signatures ...) that each lead to a page. Edits
are live: they change the shared settings object, are saved, and a
`changed` signal tells the exercise to ask a new
question. The built-in exercises' panels are in
`alto.ui.practice.settings`, one module per family, and `PANELS` maps
each exercise to its panel. Plugin exercises' panels are in
`pack_settings_panel`, the widgets the panels are built from
are in `settings_menu`, and loading and saving the settings is
in `exercise_settings`. This module adds the rows every
exercise shares, such as Next Question and Daily Limits, and the
rhythm and choice-button options.

Examples
--------
>>> panel = settings_panel_for(ClefBasics())
>>> type(panel).__name__
'ClefBasicsSettingsPanel'
"""

from __future__ import annotations

from collections.abc import (
    Callable,
)

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.exercises.base import (
    ChoiceExercise,
    Exercise,
)
from alto.exercises.library import (
    ArpeggioNames,
    BeatConstruction,
    BeatIdentification,
    ChordConstruction,
    ChordQualities,
    CircleOfFifths,
    ClefBasics,
    IntervalConstruction,
    IntervalNames,
    KeyboardChordConstruction,
    KeyboardChords,
    KeyboardIntervals,
    KeyboardNotes,
    KeySignatureConstruction,
    KeySignatures,
    NotationIdentification,
    NoteConstruction,
    NoteNames,
    OrderOfKeys,
    RythmicEquations,
    ScaleConstruction,
    ScaleIdentification,
)
from alto.exercises.packs import PackExercise
from alto.learning import Learner
from alto.learning.calendar import CALENDAR_SCHEDULERS
from alto.ui.appearance.zoom import (
    px,
)
from alto.ui.diagrams.pictures import (
    RHYTHM_SYMBOL_NAMES,
    ValuePictures,
)
from alto.ui.practice.settings.arpeggio import ArpeggioSettingsPanel
from alto.ui.practice.settings.chord_construction import (
    ChordConstructionSettingsPanel,
)
from alto.ui.practice.settings.chord_identification import (
    ChordIdentificationSettingsPanel,
)
from alto.ui.practice.settings.circle_of_fifths import CircleSettingsPanel
from alto.ui.practice.settings.clef_basics import ClefBasicsSettingsPanel
from alto.ui.practice.settings.intervals import IntervalSettingsPanel
from alto.ui.practice.settings.key_signatures import KeySignatureSettingsPanel
from alto.ui.practice.settings.keyboard_chords import (
    KeyboardChordConstructionSettingsPanel,
    KeyboardChordSettingsPanel,
)
from alto.ui.practice.settings.keyboard_intervals import (
    KeyboardIntervalSettingsPanel,
)
from alto.ui.practice.settings.keyboard_notes import KeyboardSettingsPanel
from alto.ui.practice.settings.notation import NotationSettingsPanel
from alto.ui.practice.settings.note_construction import (
    NoteConstructionSettingsPanel,
)
from alto.ui.practice.settings.note_names import NoteNameSettingsPanel
from alto.ui.practice.settings.pack_settings_panel import (
    PackKeyboardSettingsPanel,
    PackSettingsPanel,
)
from alto.ui.practice.settings.practice_limits import DailyLimitsEditor
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ExerciseSettingsPanel,
    MenuRow,
    SlideStack,
    ToggleRow,
    add_radio_option,
    buttons_page,
    scrolling,
    subpage,
)
from alto.ui.store import (
    bool_value,
    save_bool,
    store,
    text_value,
)


def settings_panel_for(
    exercise: Exercise,
    *,
    learner: Learner | None = None,
) -> ExerciseSettingsPanel:
    """
    Return the settings panel for an exercise.

    Parameters
    ----------
    exercise : Exercise
        The exercise.
    learner : Learner or None
        Profile whose calendar limits can be overridden.

    Returns
    -------
    ExerciseSettingsPanel
        A panel with the exercise options and the shared Next Question
        setting.

    Examples
    --------
    >>> from alto.exercises.library import (
    ...     IntervalNames,
    ...     NoteNames,
    ... )
    >>> type(
    ...     settings_panel_for(NoteNames())
    ... ).__name__
    'NoteNameSettingsPanel'
    >>> type(
    ...     settings_panel_for(IntervalNames())
    ... ).__name__
    'IntervalSettingsPanel'
    """
    panel = _exercise_panel(exercise)

    if panel is None:
        panel = ExerciseSettingsPanel()
        stack = panel.stack = SlideStack()
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(stack)
        menu = QWidget()
        layout = QVBoxLayout(menu)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("<h3>Settings</h3>"))
        layout.addStretch()
        stack.addWidget(menu)
    else:
        stack = panel.stack
        menu = stack.widget(0)
        assert menu is not None
        layout = menu.layout()
        assert isinstance(layout, QVBoxLayout)
    if isinstance(exercise, BeatIdentification):

        def save_component(value: str) -> None:
            """
            Apply the rhythm component to practice and future sessions.

            Parameters
            ----------
            value : str
                Selected answer format.

            Examples
            --------
            Choosing Beat and meter opens a classification question.
            """
            settings.beat_rhythm_component = value
            store().setValue("beatIdentification/rhythmComponent", value)
            panel.changed.emit()

        add_radio_option(
            panel,
            layout=layout,
            title="Rhythm Component",
            choices=settings.BEAT_RHYTHM_COMPONENTS,
            selected=settings.beat_rhythm_component,
            changed=save_component,
        )
    if isinstance(exercise, RythmicEquations):
        _add_rhythm_options(panel, layout=layout)
    if isinstance(exercise, (BeatIdentification, BeatConstruction)):
        prefix = (
            "beatIdentification"
            if isinstance(exercise, BeatIdentification)
            else "beatConstruction"
        )
        _add_beat_note_types(panel, layout=layout, prefix=prefix)
        tuplets = ToggleRow("Tuplets")
        tuplets.setOn(settings.beat_tuplets[prefix])
        tuplets.setToolTip(
            "Occasionally include numbered groups, most often triplets"
            if prefix == "beatIdentification"
            else "Include simple-meter triplets and compound-meter duplets",
        )
        layout.insertWidget(layout.count() - 1, tuplets)

        def save_tuplets(on: bool) -> None:
            """
            Save this exercise's tuplet switch and refresh its rhythm.

            Parameters
            ----------
            on : bool
                Whether numbered tuplet groups can appear.

            Examples
            --------
            Turning Tuplets on allows three eighths in one quarter beat.
            """
            settings.beat_tuplets[prefix] = on
            save_bool(store(), key=f"{prefix}/tuplets", value=on)
            panel.changed.emit()

        tuplets.switched.connect(save_tuplets)
    if isinstance(exercise, ChoiceExercise):
        _add_choice_buttons(panel, exercise=exercise, layout=layout)

    key = f"nextQuestion/{type(exercise).__name__}"
    modes = ("Immediately", "Wait", "After Animation")
    saved_mode = text_value(store(), key=key, default=panel.next_question_mode)
    if saved_mode in modes:
        panel.next_question_mode = saved_mode

    def select(mode: str) -> None:
        """
        Save how this exercise proceeds after a correct answer.

        Parameters
        ----------
        mode : str
            The selected radio button's label.

        Examples
        --------
        Choosing Wait keeps the next correct answer on screen for
        review.
        """
        panel.next_question_mode = mode
        store().setValue(key, mode)

    panel.next_question_row, panel.next_question_choices = add_radio_option(
        panel,
        layout=layout,
        title="Next Question",
        choices=modes,
        selected=panel.next_question_mode,
        changed=select,
    )
    if isinstance(exercise, KeySignatureConstruction):
        click_key = "keyConstruction/submitOnForkClick"
        submit = panel.submit_on_fork_click = QCheckBox("Submit on click")
        submit.setToolTip(
            "Submits answer immediately after selecting the number of "
            "sharps or flats.",
        )
        submit.setChecked(bool_value(store(), key=click_key, default=False))
        submit.toggled.connect(
            lambda on: save_bool(store(), key=click_key, value=on),
        )
        choices_layout = panel.next_question_choices.layout()
        assert isinstance(choices_layout, QVBoxLayout)
        choices_layout.addWidget(submit)
    if learner is not None:
        panel.limits_editor = DailyLimitsEditor(
            learner,
            exercise=type(exercise).__name__,
        )
        panel.limits_row = MenuRow("Daily Limits")
        layout.insertWidget(layout.count() - 1, panel.limits_row)
        panel.limits_page = stack.addWidget(
            subpage(
                "Daily Limits",
                body=panel.limits_editor,
                back=lambda: stack.slide_to(0),
            ),
        )
        panel.limits_row.clicked.connect(
            lambda: stack.slide_to(panel.limits_page),
        )
        panel.limits_editor.changed.connect(panel.changed)
        panel.refresh_limits(
            learner.mode,
            self_grading=learner.mode in CALENDAR_SCHEDULERS
            and learner.self_grading,
        )
    stack.removeWidget(menu)
    stack.insertWidget(0, scrolling(menu))
    stack.setCurrentIndex(0)
    return panel


def _add_beat_note_types(
    panel: ExerciseSettingsPanel,
    *,
    layout: QVBoxLayout,
    prefix: str,
) -> None:
    """
    Add an illustrated checklist of durations used in written rhythms.

    Parameters
    ----------
    panel : ExerciseSettingsPanel
        Settings panel for the exercise.
    layout : QVBoxLayout
        Main settings menu.
    prefix : str
        Preference key for the exercise.

    Examples
    --------
    Selecting only Whole gives one whole note or rest per measure.
    """
    row = MenuRow("Note Type", tall=True)
    selected = settings.beat_note_types[prefix]
    types = settings.BEAT_NOTE_TYPES
    choices = ChoiceChecklist(
        [("", [(v, RHYTHM_SYMBOL_NAMES[v]) for v in types])],
        selected=selected,
    )
    preview = ValuePictures([v for v in types if v in selected])
    row.attach(preview)
    for value in types:
        ValuePictures([value], scale=1.25, center_stemless=True).label_button(
            choices.boxes[value],
        )
    row.value.setText(f"{len(selected)} selected")
    layout.insertWidget(layout.count() - 1, row)
    page = panel.stack.addWidget(
        subpage(
            "Note Type",
            body=scrolling(choices),
            back=lambda: panel.stack.slide_to(0),
            fill=True,
        ),
    )
    row.clicked.connect(lambda: panel.stack.slide_to(page))

    def save() -> None:
        """
        Apply the checked durations and remember them for next time.

        Examples
        --------
        Checking Half makes half notes available in this exercise.
        """
        values = choices.selected()
        settings.beat_note_types[prefix] = values
        preview.set_values([v for v in types if v in values])
        store().setValue(f"{prefix}/noteTypes", ",".join(sorted(values)))
        row.value.setText(f"{len(values)} selected")
        panel.changed.emit()

    choices.changed.connect(save)


def _rhythm_operator_summary() -> str:
    """
    Describe the selected signs and operator counts.

    Returns
    -------
    str
        The value shown on the Operators menu row.

    Examples
    --------
    >>> "1 left" in _rhythm_operator_summary()
    True
    """
    lines = []
    for side in ("left", "right"):
        count = getattr(settings, f"rhythm_{side}_operators")
        selected = getattr(settings, f"rhythm_{side}_signs")
        signs = " ".join(
            op for op in settings.RHYTHM_OPERATORS if op in selected
        )
        lines.append(f"{count} {side} · {signs}")
    return "\n".join(lines)


def _rhythm_selection_summary(title: str, *, selected: set[str]) -> str:
    """
    Format the current selection on a rhythm settings row.

    Parameters
    ----------
    title : str
        The option shown on the row.
    selected : set of str
        Enabled choices.

    Returns
    -------
    str
        Summary for this option.

    Examples
    --------
    >>> _rhythm_selection_summary("Answer Type", selected={"symbol"})
    'Symbol'
    """
    if title == "Answer Type":
        return ", ".join(
            label
            for key, label in settings.RHYTHM_ANSWER_TYPES.items()
            if key in selected
        )
    return str(len(selected))


def _operator_options(
    panel: ExerciseSettingsPanel,
    *,
    menu: MenuRow,
) -> QWidget:
    """
    Build a count field and a sign checklist for each side.

    Parameters
    ----------
    panel : ExerciseSettingsPanel
        Panel that refreshes the exercise when a setting changes.
    menu : MenuRow
        Row whose summary includes the counts.

    Returns
    -------
    QWidget
        Operator settings grouped by side of the equals sign.

    Examples
    --------
    A right count of two puts two signs after the equals sign.
    """
    body = QWidget()
    grid = QGridLayout(body)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setColumnStretch(0, 1)

    for index, side in enumerate(("left", "right")):
        title = f"{side.title()} operators"
        label = QLabel(title)
        field = QSpinBox()
        field.setAccessibleName(title)
        field.setRange(0, settings.MAX_RHYTHM_OPERATORS)
        field.setValue(getattr(settings, f"rhythm_{side}_operators"))
        field.setKeyboardTracking(False)
        label.setBuddy(field)
        grid.addWidget(label, 2 * index, 0)
        grid.addWidget(field, 2 * index, 1)
        choices = ChoiceChecklist(
            [("", list(settings.RHYTHM_OPERATORS.items()))],
            selected=getattr(settings, f"rhythm_{side}_signs"),
        )
        choices.setAccessibleName(title)
        for box in choices.boxes.values():
            box.setAccessibleName(f"{side.title()} {box.text()}")
        grid.addWidget(choices, 2 * index + 1, 0, 1, 2)

        def save(
            *,
            side: str = side,
            field: QSpinBox = field,
            choices: ChoiceChecklist = choices,
        ) -> None:
            """
            Apply this side's count and signs to the next question.

            Parameters
            ----------
            side : str
                Side of the equals sign.
            field : QSpinBox
                Operator count for this side.
            choices : ChoiceChecklist
                Signs allowed on this side.

            Examples
            --------
            Checking Division on the right updates the right selection.
            """
            count = field.value()
            signs = choices.selected()
            setattr(settings, f"rhythm_{side}_operators", count)
            setattr(settings, f"rhythm_{side}_signs", signs)
            saved = store()
            saved.setValue(f"rythmicEquations/{side}Operators", count)
            saved.setValue(
                f"rythmicEquations/{side}Signs",
                ",".join(sorted(signs)),
            )
            menu.value.setText(_rhythm_operator_summary())
            panel.changed.emit()

        field.valueChanged.connect(save)
        choices.changed.connect(save)
    return body


def _add_rhythm_options(
    panel: ExerciseSettingsPanel,
    *,
    layout: QVBoxLayout,
) -> None:
    """
    Add checklists for the operations and note symbols used in rhythm
    equations.

    Parameters
    ----------
    panel : ExerciseSettingsPanel
        The pane to extend.
    layout : QVBoxLayout
        The main settings menu. Keyword-only.

    Examples
    --------
    Rythmic Equations offers Operators and Symbols alongside the shared
    Buttons page.
    """
    stack = panel.stack

    def save_switch(on: bool, *, key: str) -> None:
        """
        Save a rhythm switch and refresh the question.

        Parameters
        ----------
        on : bool
            Whether to enable the option.
        key : str
            Rhythm setting controlled by this switch.

        Examples
        --------
        Enabling Ties can show two notes connected by a curved line.
        """
        setattr(settings, f"rhythm_{key}", on)
        store().setValue(f"rythmicEquations/{key}", "true" if on else "false")
        panel.changed.emit()

    for key, tip in (
        ("ties", "Show two tied notes as one duration"),
        ("beams", "Show two beamed notes as one duration"),
        (
            "parentheses",
            "Group operations on sides with two or more operators",
        ),
    ):
        switch = ToggleRow(key.title())
        switch.setOn(getattr(settings, f"rhythm_{key}"))
        switch.setToolTip(tip)
        switch.switched.connect(lambda on, key=key: save_switch(on, key=key))
        layout.insertWidget(layout.count() - 1, switch)
    operators = MenuRow("Operators")
    operators.value.setText(_rhythm_operator_summary())
    layout.insertWidget(layout.count() - 1, operators)
    operator_page = stack.addWidget(
        subpage(
            "Operators",
            body=scrolling(_operator_options(panel, menu=operators)),
            back=lambda: stack.slide_to(0),
            fill=True,
        ),
    )
    operators.clicked.connect(lambda: stack.slide_to(operator_page))
    for title, attribute, key, labels in (
        (
            "Answer Type",
            "rhythm_answer_types",
            "answerTypes",
            settings.RHYTHM_ANSWER_TYPES,
        ),
        ("Symbols", "rhythm_symbols", "symbols", RHYTHM_SYMBOL_NAMES),
    ):
        row = MenuRow(title)
        selected = getattr(settings, attribute)
        positions: dict[object, tuple[int, int]] | None = None
        if title == "Symbols":
            notes = [name for name in labels if f"{name}-rest" in labels]
            positions = {
                symbol: (row_index, column)
                for row_index, name in enumerate(notes)
                for column, symbol in enumerate((name, f"{name}-rest"))
            }
            dotted = [name for name in labels if name.startswith("dotted-")]
            positions.update(
                {
                    name: (len(notes) + index, 0)
                    for index, name in enumerate(dotted)
                },
            )
        choices = ChoiceChecklist(
            [("", list(labels.items()))],
            selected=selected,
            positions=positions,
        )
        if title == "Symbols":
            for name, label in labels.items():
                box = choices.boxes[name]
                box.setAccessibleName(label)
                box.setText("")
                box.setIcon(ValuePictures.icon(name, scale=1.0))
                box.setIconSize(QSize(px(18), px(40)))
        row.value.setText(_rhythm_selection_summary(title, selected=selected))
        layout.insertWidget(layout.count() - 1, row)
        page = stack.addWidget(
            subpage(
                title,
                body=scrolling(choices),
                back=lambda: stack.slide_to(0),
                fill=True,
            ),
        )
        row.clicked.connect(
            lambda _checked=False, index=page: stack.slide_to(index),
        )

        def save(
            *,
            choices: ChoiceChecklist = choices,
            row: MenuRow = row,
            attribute: str = attribute,
            title: str = title,
            key: str = key,
        ) -> None:
            """
            Save the edited checklist and ask a new question.

            Parameters
            ----------
            choices : ChoiceChecklist
                The edited checklist.
            row : MenuRow
                The corresponding menu entry.
            attribute : str
                The settings attribute to update.
            title : str
                The settings page name.
            key : str
                Storage key for this option.

            Examples
            --------
            Checking Number adds questions with numeric answers.
            """
            selected = choices.selected()
            setattr(settings, attribute, selected)
            store().setValue(
                f"rythmicEquations/{key}",
                ",".join(sorted(selected)),
            )
            row.value.setText(
                _rhythm_selection_summary(title, selected=selected),
            )
            panel.changed.emit()

        choices.changed.connect(save)


def _add_choice_buttons(
    panel: ExerciseSettingsPanel,
    *,
    exercise: ChoiceExercise,
    layout: QVBoxLayout,
) -> None:
    """
    Append the Buttons row and its page to a multiple-choice exercise.

    Parameters
    ----------
    panel : ExerciseSettingsPanel
        The exercise settings panel.
    exercise : ChoiceExercise
        The exercise that owns the button preferences.
    layout : QVBoxLayout
        The settings menu containing the row.

    Examples
    --------
    Chord Identification uses this row to limit the number of answers.
    """
    stack = panel.stack
    cfg = exercise.button_settings()
    row = panel.choice_buttons_row = MenuRow("Buttons")
    row.value.setText(cfg.button_mode.title())
    layout.insertWidget(layout.count() - 1, row)

    def save() -> None:
        """
        Save this exercise's selection and apply it to the next
        question.

        Examples
        --------
        Editing the count in Note Identification leaves the keyboard
        exercise's count alone.
        """
        saved = store()
        prefix = f"answerButtons/{type(exercise).__name__}"
        saved.setValue(f"{prefix}/mode", cfg.button_mode)
        saved.setValue(f"{prefix}/count", cfg.button_count)
        row.value.setText(cfg.button_mode.title())
        panel.changed.emit()

    page = stack.addWidget(
        buttons_page(cfg, changed=save, back=lambda: stack.slide_to(0)),
    )
    row.clicked.connect(lambda: stack.slide_to(page))


# The panel of each built-in exercise, by its class. A subclass of one
# of these gets the same panel.
PANELS: dict[type[Exercise], Callable[[], ExerciseSettingsPanel]] = {
    NotationIdentification: NotationSettingsPanel,
    NoteNames: lambda: NoteNameSettingsPanel(settings.note_names),
    IntervalConstruction: lambda: IntervalSettingsPanel(
        settings.interval_construction,
        prefix="intervalConstruction",
    ),
    IntervalNames: lambda: IntervalSettingsPanel(settings.intervals),
    KeyboardIntervals: lambda: KeyboardIntervalSettingsPanel(
        settings.keyboard_intervals,
    ),
    KeyboardNotes: lambda: KeyboardSettingsPanel(settings.keyboard),
    NoteConstruction: lambda: NoteConstructionSettingsPanel(
        settings.construction,
    ),
    ArpeggioNames: lambda: ArpeggioSettingsPanel(settings.arpeggio),
    ChordConstruction: lambda: ChordConstructionSettingsPanel(
        settings.chord_construction,
    ),
    ChordQualities: lambda: ChordIdentificationSettingsPanel(
        settings.chord_identification,
    ),
    KeyboardChords: lambda: KeyboardChordSettingsPanel(
        settings.keyboard_chords,
    ),
    KeyboardChordConstruction: lambda: KeyboardChordConstructionSettingsPanel(
        settings.keyboard_chord_construction,
    ),
    KeySignatures: lambda: KeySignatureSettingsPanel(settings.key_signatures),
    OrderOfKeys: lambda: KeySignatureSettingsPanel(
        settings.order_of_keys,
        prefix="orderOfKeys",
        keys_title="Key Signatures",
    ),
    KeySignatureConstruction: lambda: KeySignatureSettingsPanel(
        settings.key_construction,
        prefix="keyConstruction",
    ),
    ScaleIdentification: lambda: KeySignatureSettingsPanel(
        settings.scale_identification,
        prefix="scaleIdentification",
    ),
    ScaleConstruction: lambda: KeySignatureSettingsPanel(
        settings.scale_construction,
        prefix="scaleConstruction",
    ),
    ClefBasics: lambda: ClefBasicsSettingsPanel(settings.clef_basics),
    CircleOfFifths: lambda: CircleSettingsPanel(settings.circle),
}


def _exercise_panel(exercise: Exercise) -> ExerciseSettingsPanel | None:
    """
    Build the exercise-specific settings pages.

    A plugin exercise gets a panel made from the controls it declares; a
    built-in one gets its entry in `PANELS`, or the entry of
    the nearest class it is a subclass of.

    Parameters
    ----------
    exercise : Exercise
        The exercise being opened.

    Returns
    -------
    ExerciseSettingsPanel or None
        Its specialized panel, if it has one.

    Examples
    --------
    >>> type(_exercise_panel(NoteNames())).__name__
    'NoteNameSettingsPanel'
    >>> class Drill(KeyboardNotes):
    ...     name = "Drill"
    >>> type(_exercise_panel(Drill())).__name__
    'KeyboardSettingsPanel'
    >>> from alto.exercises.library import (
    ...     CircleOfFifths,
    ... )
    >>> type(_exercise_panel(CircleOfFifths())).__name__
    'CircleSettingsPanel'
    """
    if isinstance(exercise, PackExercise) and exercise.controls:
        return (
            PackKeyboardSettingsPanel(type(exercise))
            if exercise.is_keyboard
            else PackSettingsPanel(type(exercise))
        )
    build = next(
        (PANELS[cls] for cls in type(exercise).__mro__ if cls in PANELS),
        None,
    )
    return None if build is None else build()
