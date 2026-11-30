"""
The settings panels of the built-in exercises, and `settings_panel_for`,
which picks the panel for any exercise.

Each exercise with settings has a panel: a menu of rows (Clefs, Range,
Key signatures ...) that each lead to a page. Edits
are live: they change the shared settings object, are saved, and a
`changed` signal tells the exercise to ask a new
question. The widgets the panels are built from are in
`alto.ui.settings_menu`, plugin exercises' panels are in
`alto.ui.pack_settings_panel`, and loading and saving the settings is in
`alto.ui.exercise_settings`. Panel families are moving to
`alto.ui.practice.settings` in groups; all but the interval and
Circle of Fifths panels are there.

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

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.circle_schemes import (
    DEFAULT_SCHEME,
    CustomRecord,
)
from alto.exercises.base import (
    ChoiceExercise,
    Exercise,
)
from alto.exercises.library import (
    ArpeggioNames,
    BeatConstruction,
    BeatIdentification,
    ChordConstruction,
    CircleOfFifths,
    ClefBasics,
    IntervalConstruction,
    IntervalNames,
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
from alto.settings import (
    key_name,
)
from alto.theory.pitch import ACCIDENTAL_SYMBOLS
from alto.ui.circle_colors import (
    SchemeEditor,
    SchemePage,
)
from alto.ui.dropdown import FieldComboBox
from alto.ui.exercise_settings import (
    save_circle,
    save_keyboard_intervals,
)
from alto.ui.interval_range import IntervalRangeSlider
from alto.ui.keyboard import KeyboardSpan
from alto.ui.pack_settings_panel import (
    PackKeyboardSettingsPanel,
    PackSettingsPanel,
)
from alto.ui.pictures import (
    RHYTHM_SYMBOL_NAMES,
    RangePictures,
    ValuePictures,
)
from alto.ui.practice.settings.arpeggio import ArpeggioSettingsPanel
from alto.ui.practice.settings.chord_construction import (
    ChordConstructionSettingsPanel,
)
from alto.ui.practice.settings.clef_basics import ClefBasicsSettingsPanel
from alto.ui.practice.settings.key_signatures import KeySignatureSettingsPanel
from alto.ui.practice.settings.keyboard_notes import KeyboardSettingsPanel
from alto.ui.practice.settings.notation import NotationSettingsPanel
from alto.ui.practice.settings.note_construction import (
    NoteConstructionSettingsPanel,
)
from alto.ui.practice.settings.note_names import NoteNameSettingsPanel
from alto.ui.practice_limits import DailyLimitsEditor
from alto.ui.settings_menu import (
    ROW_PICTURE_WIDTH,
    ChoiceChecklist,
    ExerciseSettingsPanel,
    KeyboardRangePanel,
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    SlideStack,
    StaffRangePanel,
    ToggleRow,
    add_radio_option,
    arrow_button,
    buttons_page,
    guard_last,
    scrolling,
    show_keys,
    subpage,
)
from alto.ui.store import (
    save_bool,
    store,
    text_value,
)
from alto.ui.zoom import (
    css,
    px,
)


class IntervalSettingsPanel(StaffRangePanel):
    """
    Choose the notation and answer format for written intervals.

    Examples
    --------
    >>> IntervalSettingsPanel(
    ...     settings.IntervalSettings()
    ... ).stack.count()
    10
    """

    def __init__(
        self,
        cfg: settings.IntervalSettings,
        *,
        prefix: str = "intervals",
    ) -> None:
        """
        Build the interval settings menu with direction choices under
        Melodic.

        Parameters
        ----------
        cfg : IntervalSettings
            The interval exercise settings.
        prefix : str
            Settings-store group for identification or construction.

        Examples
        --------
        >>> IntervalSettingsPanel(
        ...     settings.IntervalSettings()
        ... ).quality_row.value.text()
        'Interval and Quality'
        """
        super().__init__()
        self.prefix = prefix
        self.cfg: settings.IntervalSettings = cfg
        menu, layout = self._build_menu()
        self.stack.addWidget(menu)
        self._add_clefs_row()
        self.range_row = MenuRow("Range", tall=True)
        self.range_pictures = RangePictures(max_width=px(ROW_PICTURE_WIDTH))
        self.range_row.attach(self.range_pictures)
        self.staff_key_row = MenuRow("Staff Key")
        self.key_diagram = KeyDiagram()
        self.staff_key_row.attach(self.key_diagram)
        self.values_row = MenuRow("Note Value")
        self.value_pictures = ValuePictures()
        self.values_row.attach(self.value_pictures)
        self.display_row = MenuRow("Display Mode")
        self.quality_row = MenuRow("Quality")
        self.accidentals_row = MenuRow("Accidentals")
        self.intervals_row = MenuRow("Intervals")
        self.buttons_row = MenuRow("Buttons")
        for index, row in enumerate(
            (
                self.clefs_row,
                self.range_row,
                self.staff_key_row,
                self.display_row,
                self.quality_row,
                self.intervals_row,
                self.accidentals_row,
                self.values_row,
                self.buttons_row,
            ),
            1,
        ):
            row.clicked.connect(
                lambda _checked=False, page=index: self._go(page),
            )
            layout.addWidget(row)
        self.buttons_row.setVisible(prefix == "intervals")
        if prefix == "intervals":
            self.inversions_row = ToggleRow("Inversions")
            self.inversions_row.setToolTip(
                "Identify the inversion of the interval shown on the staff",
            )
            self.inversions_row.setOn(cfg.inversions)
            self.inversions_row.switched.connect(self._save_and_emit)
            layout.insertWidget(
                layout.indexOf(self.quality_row) + 1,
                self.inversions_row,
            )
            self.consonance_row = ToggleRow("Consonance")
            self.consonance_row.setToolTip(
                "Identify whether the interval is consonant or dissonant",
            )
            self.consonance_row.setOn(cfg.consonance)
            self.consonance_row.switched.connect(self._save_and_emit)
            layout.insertWidget(
                layout.indexOf(self.inversions_row) + 1,
                self.consonance_row,
            )
        layout.addStretch()

        clefs = self._clefs_page(
            settings.RANGE_KEYS,
            edited=self._save_and_emit,
        )
        self.stack.addWidget(clefs)
        self.stack.addWidget(self._range_page())
        self.staff_keys = KeyChecklist(cfg.staff_keys)
        self.display = ChoiceChecklist(
            [("", [(style, style) for style in settings.INTERVAL_DISPLAYS])],
            selected=cfg.displays,
        )
        self.direction_choices = ChoiceChecklist(
            [
                (
                    "",
                    [
                        (direction, direction.title())
                        for direction in settings.MELODIC_DIRECTIONS
                    ],
                ),
            ],
            selected=cfg.directions,
        )
        self.direction_choices.changed.connect(self._save_and_emit)
        self.direction_choices.setAccessibleName("Melodic direction")
        self.direction_choices.setContentsMargins(18, 0, 0, 0)
        display_layout = self.display.layout()
        assert isinstance(display_layout, QVBoxLayout)
        display_layout.insertWidget(
            display_layout.indexOf(self.display.boxes["Melodic"]) + 1,
            self.direction_choices,
        )
        self.interval_list = ChoiceChecklist(
            [
                (
                    title,
                    [
                        (name, name)
                        for name, iv in settings.WRITTEN_INTERVALS.items()
                        if lo <= iv.number <= hi
                    ],
                )
                for title, lo, hi in (
                    ("Simple intervals", 2, 8),
                    ("Compound intervals", 9, 15),
                )
            ],
            selected=cfg.intervals,
            allow_empty=True,
            positions={
                name: (
                    (iv.number - 2) % 7,
                    settings.INTERVAL_QUALITY_ORDER[iv.quality],
                )
                for name, iv in settings.WRITTEN_INTERVALS.items()
            },
        )
        self.stack.addWidget(
            self._scrolling_page("Staff Key", body=self.staff_keys),
        )
        self.stack.addWidget(
            self._scrolling_page("Display Mode", body=self.display),
        )
        self.staff_keys.changed.connect(self._save_and_emit)
        self.display.changed.connect(self._save_and_emit)

        quality_page = QWidget()
        quality_layout = QVBoxLayout(quality_page)
        quality_layout.setContentsMargins(0, 0, 0, 0)
        self.quality_modes: dict[str, QRadioButton] = {}
        for mode, label in settings.INTERVAL_QUALITY_MODES.items():
            radio = QRadioButton(label)
            quality_layout.addWidget(radio)
            radio.setChecked(mode == cfg.quality_mode)
            radio.toggled.connect(
                lambda checked: checked and self._save_and_emit(),
            )
            self.quality_modes[mode] = radio
        self.stack.addWidget(
            self._menu_page("Quality", body=quality_page),
        )

        intervals = QWidget()
        interval_layout = QVBoxLayout(intervals)
        interval_layout.setContentsMargins(0, 0, 0, 0)
        self.select_all = ToggleRow("Select all")
        self._previous_intervals = set(cfg.intervals)
        self.select_all.switched.connect(self._select_all)
        interval_layout.addWidget(self.select_all)
        self.interval_span = QLabel()
        interval_layout.addWidget(self.interval_span)
        self.slider = IntervalRangeSlider()
        self.slider.edited.connect(self._select_span)
        interval_layout.addWidget(self.slider)
        interval_layout.addWidget(self.interval_list)
        self.interval_list.changed.connect(self._save_and_emit)
        self.stack.addWidget(
            self._scrolling_page("Intervals", body=intervals),
        )
        self.accidental_list = ChoiceChecklist(
            [
                (
                    "",
                    [
                        (sign, ACCIDENTAL_SYMBOLS[sign] or "♮")
                        for sign in settings.INTERVAL_ACCIDENTALS
                    ],
                ),
            ],
            selected=cfg.accidentals,
            positions={
                0: (0, 0),
                -1: (1, 0),
                1: (1, 1),
                -2: (2, 0),
                2: (2, 1),
            },
        )
        self.accidental_list.setStyleSheet(
            css("QCheckBox { font-size: 22pt; }"),
        )
        for sign, name in settings.INTERVAL_ACCIDENTALS.items():
            box = self.accidental_list.boxes[sign]
            box.setAccessibleName(name)
            box.setToolTip(name)
        self.accidental_list.changed.connect(self._save_and_emit)
        self.stack.addWidget(
            self._menu_page("Accidentals", body=self.accidental_list),
        )
        self.stack.addWidget(self._values_page("Note Value"))
        if prefix == "intervals":
            self.stack.addWidget(
                buttons_page(
                    cfg,
                    changed=self._save_and_emit,
                    back=lambda: self._go(0),
                ),
            )
        self._refresh_summaries()

    def _select_all(self, on: bool) -> None:
        """
        Temporarily include all spellings or restore the previous
        checks.

        Parameters
        ----------
        on : bool
            Whether all intervals should be selected.

        Examples
        --------
        Switch Select all off again to return to practicing thirds.
        """
        if on:
            self._previous_intervals = set(self.cfg.intervals)
        self._set_intervals(
            set(settings.WRITTEN_INTERVALS)
            if on
            else self._previous_intervals,
            restore=not on,
        )

    def _select_span(self, low: int, high: int) -> None:  # noqa: PLR0917 (Qt passes both endpoints positionally)
        """
        Check every spelling whose written interval number is between
        the handles.

        Parameters
        ----------
        low, high : int
            Inclusive written interval numbers.

        Examples
        --------
        Set both ends to three to check all the thirds.
        """
        self._set_intervals(
            {
                name
                for name, iv in settings.WRITTEN_INTERVALS.items()
                if low <= iv.number <= high
            },
        )

    def _set_intervals(
        self,
        names: set[str],
        *,
        restore: bool = False,
    ) -> None:
        """
        Apply a bulk interval selection in one edit.

        Parameters
        ----------
        names : set of str
            Checked interval spellings.
        restore : bool
            Restore the full selection saved before Select all,
            including hidden choices.

        Examples
        --------
        Moving a slider handle generates one new question.
        """
        for name, box in self.interval_list.boxes.items():
            if box.isHidden() and not restore:
                continue  # Preserve choices outside the current staff ranges.
            box.blockSignals(True)
            box.setChecked(name in names)
            box.blockSignals(False)
        self._save_and_emit()

    def _refresh_summaries(self) -> None:
        """
        Show the selected clefs, ranges, signatures, displays and
        interval count.

        Examples
        --------
        >>> IntervalSettingsPanel(
        ...     settings.IntervalSettings()
        ... ).display_row.value.text()
        'Harmonic'
        """
        super()._refresh_summaries()
        show_keys(
            self.staff_key_row,
            diagram=self.key_diagram,
            enabled=True,
            keys=self.cfg.staff_keys,
        )
        self.display_row.value.setText(
            ", ".join(
                d for d in settings.INTERVAL_DISPLAYS if d in self.cfg.displays
            ),
        )
        self.direction_choices.setVisible("Melodic" in self.cfg.displays)
        self.quality_row.value.setText(
            settings.INTERVAL_QUALITY_MODES[self.cfg.quality_mode],
        )
        if self.prefix == "intervals":
            self.quality_row.setEnabled(not self.cfg.consonance)
        self.accidentals_row.value.setText(
            " ".join(
                ACCIDENTAL_SYMBOLS[sign] or "♮"
                for sign in settings.INTERVAL_ACCIDENTALS
                if sign in self.cfg.accidentals
            ),
        )
        self.buttons_row.value.setText(self.cfg.button_mode.title())
        span = max(
            self.cfg.staff_span(clef) for clef in self.cfg.active_clefs()
        )
        available = {
            name
            for name, iv in settings.WRITTEN_INTERVALS.items()
            if iv.number <= span
        }
        for name, box in self.interval_list.boxes.items():
            box.setVisible(name in available)
            box.setEnabled(name in available)
        self.interval_list.headings["Simple intervals"].setVisible(span >= 2)
        self.interval_list.headings["Compound intervals"].setVisible(span >= 9)
        selected = self.cfg.intervals & available
        numbers = [
            settings.WRITTEN_INTERVALS[name].number for name in selected
        ]
        low, high = min(numbers, default=2), max(numbers, default=2)
        self.slider.set_range(
            low,
            high=high,
            minimum=2,
            maximum=min(span, 15),
            active=bool(numbers),
        )
        self.slider.setVisible(bool(available))
        self.select_all.setEnabled(bool(available))
        self.interval_span.setText(
            f"Interval numbers  {low}–{high}"
            if numbers
            else "No intervals selected",
        )
        if not available:
            self.interval_span.setText(
                "Widen a staff range to practice intervals.",
            )
        if not available or selected != available:
            self.select_all.setOn(False)
        count = len(selected)
        self.intervals_row.value.setText(
            f"{count} selected" if count else "None",
        )

    def _persist(self) -> None:
        """
        Take every control's choices into the settings, save them and
        show them in the menu.

        Examples
        --------
        >>> panel = IntervalSettingsPanel(
        ...     settings.IntervalSettings(),
        ...     prefix="intervals",
        ... )
        >>> panel.boxes["alto"].setChecked(True)
        >>> (
        ...     panel.cfg.active_clefs(),
        ...     str(store().value("intervals/clefs")),
        ... )
        (['treble', 'bass', 'alto'], 'alto,bass,treble')
        >>> store().remove("intervals")
        """
        cfg = self.cfg
        cfg.clefs = {c for c, box in self.boxes.items() if box.isChecked()}
        guard_last(self.boxes.values())
        cfg.staff_keys = self.staff_keys.selected()
        cfg.displays = self.display.selected()
        cfg.directions = self.direction_choices.selected()
        cfg.accidentals = self.accidental_list.selected()
        cfg.quality_mode = next(
            mode
            for mode, radio in self.quality_modes.items()
            if radio.isChecked()
        )
        cfg.intervals = self.interval_list.selected()
        saved = store()
        prefix = self.prefix
        if prefix == "intervals":
            cfg.inversions = self.inversions_row.isOn()
            cfg.consonance = self.consonance_row.isOn()
            saved.setValue(
                f"{prefix}/consonance",
                "true" if cfg.consonance else "false",
            )
            saved.setValue(
                f"{prefix}/inversions",
                "true" if cfg.inversions else "false",
            )
            saved.setValue(f"{prefix}/buttonMode", cfg.button_mode)
            saved.setValue(f"{prefix}/buttonCount", cfg.button_count)
        saved.setValue(f"{prefix}/clefs", ",".join(sorted(cfg.clefs)))
        saved.setValue(
            f"{prefix}/staffKeys",
            ",".join(map(str, sorted(cfg.staff_keys))),
        )
        saved.setValue(f"{prefix}/values", ",".join(cfg.active_values()))
        saved.setValue(f"{prefix}/display", ",".join(sorted(cfg.displays)))
        saved.setValue(
            f"{prefix}/accidentals",
            ",".join(map(str, sorted(cfg.accidentals))),
        )
        saved.setValue(f"{prefix}/direction", ",".join(sorted(cfg.directions)))
        saved.setValue(f"{prefix}/quality", cfg.quality_mode)
        saved.setValue(f"{prefix}/intervals", ",".join(sorted(cfg.intervals)))
        saved.remove(f"{prefix}/range")
        for clef, (low, high) in cfg.ranges.items():
            saved.setValue(f"{prefix}/range/{clef}", f"{low},{high}")
        self._refresh_summaries()


class KeyboardIntervalSettingsPanel(KeyboardRangePanel):
    """
    Range and interval selection pages for keyboard interval
    identification.

    Attributes
    ----------
    cfg : KeyboardIntervalSettings
        The settings being edited.
    stack : SlideStack
        The settings menu, range page, and interval page.
    span : KeyboardSpan
        The draggable range selector.
    interval_range : QWidget
        The interval range controls directly below Select all.
    interval_slider : IntervalRangeSlider
        The two-handle interval selector.
    interval_low_label, interval_high_label : FieldComboBox
        Clickable endpoint notation with scrollable interval lists.
    interval_page : ChoiceChecklist
        The interval checkboxes, keyed by distance in half steps.

    Examples
    --------
    >>> panel = KeyboardIntervalSettingsPanel(
    ...     settings.KeyboardIntervalSettings()
    ... )
    >>> panel.stack.count()
    4
    """

    def __init__(
        self,
        cfg: settings.KeyboardIntervalSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the range selector and interval checklist.

        Parameters
        ----------
        cfg : KeyboardIntervalSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> (
        ...     panel.low_label.text(),
        ...     panel.high_label.text(),
        ... )
        ('C3', 'C5')
        """
        super().__init__(parent)
        self.cfg = cfg
        cfg.low, cfg.high = cfg.bounds()
        cfg.intervals = set(cfg.active_intervals())
        self._selection_before_all = set(cfg.intervals)
        self._select_all_active = False
        menu, menu_layout = self._build_menu()
        self._add_range_row()
        self.intervals_row = MenuRow("Intervals")
        self.intervals_row.clicked.connect(lambda: self._go(2))
        menu_layout.addWidget(self.range_row)
        menu_layout.addWidget(self.intervals_row)
        self.buttons_row = MenuRow("Buttons")
        self.buttons_row.clicked.connect(lambda: self._go(3))
        menu_layout.addWidget(self.buttons_row)
        menu_layout.addStretch()
        buttons_body = QWidget()
        buttons_layout = QVBoxLayout(buttons_body)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.button_modes: dict[str, QRadioButton] = {}
        mode_group = QButtonGroup(self)
        for mode, label, tip in (
            (
                "limited",
                "Limited",
                "Show up to the chosen number of answer buttons",
            ),
            ("all", "All", "Show a fixed button for every selected interval"),
            (
                "compact",
                "Compact",
                (
                    "Choose a quality letter and an interval number, in "
                    "either order"
                ),
            ),
        ):
            radio = QRadioButton(label)
            radio.setToolTip(tip)
            mode_group.addButton(radio)
            radio.toggled.connect(
                lambda on, chosen=mode: self._button_mode_chosen(
                    chosen,
                    on=on,
                ),
            )
            buttons_layout.addWidget(radio)
            self.button_modes[mode] = radio
        self.button_count_row = QWidget()
        count_layout = QHBoxLayout(self.button_count_row)
        count_layout.setContentsMargins(0, 0, 0, 0)
        count_layout.addWidget(QLabel("Button count"), 1)
        self.button_count_down = arrow_button(
            Qt.ArrowType.LeftArrow,
            tip="Fewer answer buttons",
        )
        self.button_count_up = arrow_button(
            Qt.ArrowType.RightArrow,
            tip="More answer buttons",
        )
        self.button_count_down.clicked.connect(
            lambda: self._step_button_count(-1),
        )
        self.button_count_up.clicked.connect(
            lambda: self._step_button_count(1),
        )
        self.button_count = QLineEdit()
        self.button_count.setProperty("field", True)
        self.button_count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.button_count.setFixedWidth(px(54))
        self.button_count.setValidator(
            QIntValidator(
                1,
                len(settings.KEYBOARD_INTERVAL_NAMES),
                self.button_count,
            ),
        )
        self.button_count.setAccessibleName("Answer button count")
        self.button_count.setToolTip(
            (
                "Maximum answer buttons in limited mode; fewer are shown "
                "if fewer intervals are selected"
            ),
        )
        self.button_count.editingFinished.connect(self._button_count_edited)
        count_layout.addWidget(self.button_count_down)
        count_layout.addWidget(self.button_count)
        count_layout.addWidget(self.button_count_up)
        buttons_layout.insertWidget(1, self.button_count_row)
        buttons_layout.addStretch()

        self.span = KeyboardSpan()
        body = self._range_body(self.span, changed=self._set_range)
        intervals = QWidget()
        intervals_layout = QVBoxLayout(intervals)
        intervals_layout.setContentsMargins(0, 0, 0, 0)
        self.select_all = ToggleRow("Select all")
        self.select_all.switched.connect(self._select_all_toggled)
        intervals_layout.addWidget(self.select_all)
        self.interval_range = QWidget()
        range_layout = QVBoxLayout(self.interval_range)
        range_layout.setContentsMargins(0, 0, 0, 0)
        self.interval_slider = IntervalRangeSlider()
        self.interval_slider.edited.connect(self._interval_range_edited)
        range_layout.addWidget(self.interval_slider)
        endpoints = QGridLayout()
        endpoints.setColumnStretch(2, 1)
        self.interval_low_label, self.interval_high_label = (
            FieldComboBox(),
            FieldComboBox(),
        )
        self.interval_arrows: dict[str, tuple[QToolButton, QToolButton]] = {}
        for row, (title, label, which) in enumerate(
            (
                ("From", self.interval_low_label, "low"),
                ("To", self.interval_high_label, "high"),
            ),
        ):
            endpoints.addWidget(QLabel(title), row, 0)
            down = arrow_button(
                Qt.ArrowType.LeftArrow,
                tip=f"{title}: smaller interval",
            )
            up = arrow_button(
                Qt.ArrowType.RightArrow,
                tip=f"{title}: larger interval",
            )
            down.clicked.connect(
                lambda _=False, w=which: self.interval_slider.move_endpoint(
                    w,
                    delta=-1,
                ),
            )
            up.clicked.connect(
                lambda _=False, w=which: self.interval_slider.move_endpoint(
                    w,
                    delta=1,
                ),
            )
            label.setProperty("field", True)
            label.setMinimumWidth(px(48))
            label.setMaxVisibleItems(12)
            label.setPlaceholderText("—")
            label.setAccessibleName(
                "Lowest interval" if which == "low" else "Highest interval",
            )
            label.setToolTip(
                "Choose the "
                f"{('lowest' if which == 'low' else 'highest')}"
                " interval",
            )
            label.activated.connect(
                lambda index, w=which: self._interval_endpoint_picked(
                    w,
                    index=index,
                ),
            )
            endpoints.addWidget(down, row, 1)
            endpoints.addWidget(label, row, 2)
            endpoints.addWidget(up, row, 3)
            self.interval_arrows[which] = (down, up)
        range_layout.addLayout(endpoints)
        intervals_layout.addWidget(self.interval_range)
        self.interval_page = ChoiceChecklist(
            [
                (
                    "Simple intervals",
                    [
                        (distance, settings.keyboard_interval_name(distance))
                        for distance in range(1, 13)
                    ],
                ),
                (
                    "Compound intervals",
                    [
                        (distance, settings.keyboard_interval_name(distance))
                        for distance in range(
                            13,
                            len(settings.KEYBOARD_INTERVAL_NAMES) + 1,
                        )
                    ],
                ),
            ],
            selected=cfg.intervals,
            allow_empty=True,
        )
        self.interval_page.changed.connect(self._intervals_edited)
        intervals_layout.addWidget(self.interval_page)
        self.stack.addWidget(menu)
        self.stack.addWidget(
            self._menu_page("Range", body=body),
        )
        self.stack.addWidget(
            self._scrolling_page("Intervals", body=intervals),
        )
        self.stack.addWidget(
            self._menu_page("Buttons", body=buttons_body),
        )
        self._refresh()

    def _refresh(self) -> None:
        """
        Update range labels and disable interval choices that cannot be
        used.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings(
        ...         low=60, high=64
        ...     )
        ... )
        >>> panel.interval_page.boxes[12].isEnabled()
        False
        """
        cfg = self.cfg
        mode = (
            "compact"
            if cfg.compact_buttons
            else "all"
            if cfg.all_interval_buttons
            else "limited"
        )
        for key, radio in self.button_modes.items():
            radio.blockSignals(True)
            radio.setChecked(key == mode)
            radio.blockSignals(False)
        self.buttons_row.value.setText(self.button_modes[mode].text())
        self.button_count.setText(str(cfg.answer_button_limit()))
        self.button_count_row.setEnabled(
            not (cfg.all_interval_buttons or cfg.compact_buttons),
        )
        self.button_count_down.setEnabled(cfg.answer_button_limit() > 1)
        self.button_count_up.setEnabled(
            cfg.answer_button_limit() < len(settings.KEYBOARD_INTERVAL_NAMES),
        )
        self.low_label.setText(key_name(cfg.low))
        self.high_label.setText(key_name(cfg.high))
        self.span.set_span(cfg.low, hi=cfg.high)
        available = cfg.high - cfg.low
        low = min(cfg.intervals) if cfg.intervals else 1
        high = max(cfg.intervals) if cfg.intervals else 1
        active = bool(cfg.intervals)
        self.interval_slider.set_range(
            low,
            high=high,
            maximum=available,
            active=active,
        )
        for picker, value in (
            (self.interval_low_label, low),
            (self.interval_high_label, high),
        ):
            picker.blockSignals(True)
            if picker.count() != available:
                picker.clear()
                picker.addItems(
                    list(settings.KEYBOARD_INTERVAL_NAMES[:available]),
                )
            picker.setCurrentIndex(value - 1 if active else -1)
            picker.blockSignals(False)
        self.interval_arrows["low"][0].setEnabled(not active or low > 1)
        self.interval_arrows["low"][1].setEnabled(not active or low < high)
        self.interval_arrows["high"][0].setEnabled(not active or high > low)
        self.interval_arrows["high"][1].setEnabled(
            not active or high < available,
        )
        self.range_keyboard.set_span(cfg.low, hi=cfg.high)
        self.range_keyboard.setToolTip(
            f"{key_name(cfg.low)} to {key_name(cfg.high)}",
        )
        first, last = settings.KEYBOARD_FULL
        self.arrows["low"][0].setEnabled(cfg.low > first)
        self.arrows["low"][1].setEnabled(cfg.low + 1 < cfg.high)
        self.arrows["high"][0].setEnabled(cfg.high - 1 > cfg.low)
        self.arrows["high"][1].setEnabled(cfg.high < last)
        names = [
            settings.KEYBOARD_INTERVAL_NAMES[distance - 1]
            for distance in sorted(cfg.intervals)
        ]
        all_selected = len(names) == cfg.high - cfg.low
        self.select_all.setOn(self._select_all_active)
        self.intervals_row.value.setText(
            "All" if all_selected else ", ".join(names) if names else "None",
        )
        self.intervals_row.setToolTip(", ".join(names))
        for distance in range(1, len(settings.KEYBOARD_INTERVAL_NAMES) + 1):
            box = self.interval_page.boxes[distance]
            box.setVisible(distance <= cfg.high - cfg.low)
            box.blockSignals(True)
            box.setChecked(distance in cfg.intervals)
            box.setEnabled(distance <= cfg.high - cfg.low)
            box.blockSignals(False)

    def _step(self, which: str, *, delta: int) -> None:
        """
        Adjust one endpoint without collapsing the range to a single
        key.

        Parameters
        ----------
        which : str
            The endpoint, "low" or "high".
        delta : int
            The number of keys to move. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel._step("low", delta=1)
        >>> panel.cfg.low
        49
        >>> panel._step("high", delta=-1)
        >>> (
        ...     panel.cfg.high
        ...     == settings.KeyboardIntervalSettings().high - 1
        ... )
        True
        """
        low, high = self.cfg.low, self.cfg.high
        first, last = settings.KEYBOARD_FULL
        if which == "low":
            low = min(max(low + delta, first), high - 1)
        else:
            high = max(min(high + delta, last), low + 1)
        self._set_range(low, high)

    def _set_range(  # noqa: PLR0917 (the Qt signal supplies two positional arguments)
        self,
        low: int,
        high: int,
    ) -> None:
        """
        Save a dragged range and retain only intervals that fit.

        Parameters
        ----------
        low : int
            The lowest selected MIDI key.
        high : int
            The highest selected MIDI key.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel._set_range(60, 64)
        >>> panel.cfg.active_intervals()
        [1, 2, 3, 4]
        """
        self.cfg.low, self.cfg.high = low, high
        self.cfg.low, self.cfg.high = self.cfg.bounds()
        if self._select_all_active:
            self.cfg.intervals = set(
                range(1, self.cfg.high - self.cfg.low + 1),
            )
        else:
            self.cfg.intervals = set(self.cfg.active_intervals())
        self._save_and_emit()

    def _interval_endpoint_picked(self, which: str, *, index: int) -> None:
        """
        Select an endpoint from its dropdown and keep the interval
        bounds ordered.

        Parameters
        ----------
        which : str
            The endpoint, "low" or "high".
        index : int
            The selected interval's zero-based index. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel._interval_endpoint_picked(
        ...     "low", index=2
        ... )
        >>> (
        ...     min(panel.cfg.intervals),
        ...     max(panel.cfg.intervals),
        ... )
        (3, 12)
        """
        if not 0 <= index < self.cfg.high - self.cfg.low:
            return
        value = index + 1
        selected = self.cfg.intervals
        low = min(selected) if selected else value
        high = max(selected) if selected else value
        if which == "low":
            low, high = value, max(high, value)
        else:
            low, high = min(low, value), value
        self._interval_range_edited(low, high)

    def _interval_range_edited(  # noqa: PLR0917 (the Qt signal supplies two positional arguments)
        self,
        low: int,
        high: int,
    ) -> None:
        """
        Select the interval span chosen with the slider or endpoint
        buttons.

        Parameters
        ----------
        low : int
            The lowest interval distance, in half steps.
        high : int
            The highest interval distance, in half steps.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel.interval_slider.move_endpoint(
        ...     "low", delta=2
        ... )
        >>> panel.cfg.intervals
        {3, 4, 5, 6, 7, 8, 9, 10, 11, 12}
        >>> panel.cfg.bounds()
        (48, 72)
        """
        self._select_all_active = False
        self.cfg.intervals = set(range(low, high + 1))
        self._save_and_emit()

    def _step_button_count(self, delta: int) -> None:
        """
        Adjust the limited answer-button count with an arrow button.

        Parameters
        ----------
        delta : int
            The number of buttons to add or remove.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel._step_button_count(1)
        >>> panel.cfg.button_count
        7
        """
        self.cfg.button_count = max(
            1,
            min(
                len(settings.KEYBOARD_INTERVAL_NAMES),
                self.cfg.answer_button_limit() + delta,
            ),
        )
        self._save_and_emit()

    def _button_count_edited(self) -> None:
        """
        Commit a typed answer-button count, restoring the current value
        if the input is invalid.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel.button_count.setText("8")
        >>> panel._button_count_edited()
        >>> panel.cfg.button_count
        8
        >>> panel.button_count.setText(
        ...     ""
        ... )  # not a number: the field shows the saved count again
        >>> panel._button_count_edited()
        >>> (
        ...     panel.button_count.text(),
        ...     panel.cfg.button_count,
        ... )
        ('8', 8)
        """
        try:
            count = int(self.button_count.text())
        except ValueError:
            self._refresh()
            return
        self.cfg.button_count = max(
            1,
            min(len(settings.KEYBOARD_INTERVAL_NAMES), count),
        )
        self._save_and_emit()

    def _button_mode_chosen(self, mode: str, *, on: bool) -> None:
        """
        Save the selected answer mode while preserving the limited
        button count.

        Parameters
        ----------
        mode : str
            The selected mode: "limited", "all", or "compact".
        on : bool
            Whether this radio button is selected. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel.button_modes["compact"].click()
        >>> (
        ...     panel.cfg.compact_buttons,
        ...     panel.cfg.all_interval_buttons,
        ... )
        (True, False)
        """
        if not on:
            return
        self.cfg.compact_buttons = mode == "compact"
        self.cfg.all_interval_buttons = mode == "all"
        self._save_and_emit()

    def _select_all_toggled(self, on: bool) -> None:
        """
        Temporarily select every interval, or restore the selection from
        before the toggle was enabled.

        Parameters
        ----------
        on : bool
            True to select all available intervals; False to restore the
            previous selection.

        Examples
        --------
        >>> cfg = settings.KeyboardIntervalSettings(
        ...     low=60, high=64, intervals={3}
        ... )
        >>> panel = KeyboardIntervalSettingsPanel(cfg)
        >>> panel._select_all_toggled(True)
        >>> cfg.intervals
        {1, 2, 3, 4}
        >>> panel._select_all_toggled(False)
        >>> cfg.intervals
        {3}
        """
        if on:
            self._selection_before_all = set(self.cfg.intervals)
            self.cfg.intervals = set(
                range(1, self.cfg.high - self.cfg.low + 1),
            )
        else:
            self.cfg.intervals = set(self._selection_before_all)
            self.cfg.intervals = set(self.cfg.active_intervals())
        self._select_all_active = on
        self._save_and_emit()

    def _intervals_edited(self) -> None:
        """
        Save the interval selection and ask a new question.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel.interval_page.boxes[12].setChecked(
        ...     False
        ... )
        >>> 12 in panel.cfg.intervals
        False
        """
        self._select_all_active = False
        selected = self.interval_page.selected()
        self.cfg.intervals = {
            distance
            for distance in range(1, len(settings.KEYBOARD_INTERVAL_NAMES) + 1)
            if distance in selected
        }
        self.cfg.intervals = set(self.cfg.active_intervals())
        self._save_and_emit()

    def _persist(self) -> None:
        """
        Bring the controls up to date with the settings, and save them.

        Examples
        --------
        >>> panel = KeyboardIntervalSettingsPanel(
        ...     settings.KeyboardIntervalSettings()
        ... )
        >>> panel._persist()
        >>> int(
        ...     store().value("keyboardIntervals/low")
        ... ) == panel.cfg.low
        True
        """
        self._refresh()
        save_keyboard_intervals(self.cfg)


class CircleSettingsPanel(ExerciseSettingsPanel):
    """
    The settings of the circle of fifths exercise: which kinds of
    question to ask, and the colors of the circle.

    The menu has two rows. Questions opens a page of switches. Colors
    opens a page of color schemes to choose from, with a
    button to make one of your own, which opens an editor. Edits are
    live: each changes the settings and saves them. A new kind
    of question emits `changed`, and a new color scheme emits
    `restyled`, which keeps the question.

    Attributes
    ----------
    cfg : CircleSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages: the menu, the questions, the color
        schemes and the editor of a scheme.
    questions_row : MenuRow
        The menu row for the questions.
    colors_row : MenuRow
        The menu row for the colors; its value is the name of the chosen
        scheme.
    questions : ChoiceChecklist
        The kinds of question: relative major, relative minor and Roman
        numerals.
    schemes : SchemePage
        The color schemes.
    editor : SchemeEditor
        The editor of a scheme of your own.

    Examples
    --------
    >>> panel = CircleSettingsPanel(
    ...     settings.CircleSettings()
    ... )
    >>> (
    ...     panel.questions_row.value.text(),
    ...     panel.colors_row.value.text(),
    ... )
    ('3 of 3', 'Cyan to indigo')
    """

    def __init__(
        self,
        cfg: settings.CircleSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : CircleSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> CircleSettingsPanel(
        ...     settings.CircleSettings()
        ... # the menu, the questions, the colors and the editor
        ... ).stack.count()
        4
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self.questions_row = MenuRow("Questions")
        self.questions_row.clicked.connect(lambda: self._go(1))
        mlay.addWidget(self.questions_row)
        self.colors_row = MenuRow("Colors")
        self.colors_row.clicked.connect(lambda: self._go(2))
        mlay.addWidget(self.colors_row)
        mlay.addStretch()
        self.questions = ChoiceChecklist(
            [("", list(settings.CIRCLE_QUESTIONS.items()))],
            selected=cfg.questions,
        )
        self.questions.changed.connect(self._questions_edited)
        note = QLabel(
            "Relative major: a minor key is shown, and you name its major. "
            "Relative minor: the other way around. Roman "
            "numerals: a key is shown with its six chords lit, and you give"
            " the numeral of one. One of the checked kinds is "
            "asked at random.",
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")
        body = QWidget()
        blay = QVBoxLayout(body)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.addWidget(self.questions)
        blay.addWidget(note)
        self.schemes = SchemePage()
        self.schemes.chosen.connect(self._scheme_chosen)
        self.schemes.new.connect(self._new_scheme)
        self.schemes.edit_asked.connect(self._edit_scheme)
        self.editor = SchemeEditor()
        self.editor.saved.connect(self._scheme_saved)
        self.editor.deleted.connect(self._scheme_deleted)
        self.editor.canceled.connect(lambda: self._go(2))
        pages = (
            menu,
            self._menu_page("Questions", body=body),
            self._scrolling_page("Colors", body=self.schemes),
            subpage(
                "Your colors",
                body=scrolling(self.editor),
                back=lambda: self._go(2),
                fill=True,
            ),
        )
        for page in pages:
            self.stack.addWidget(page)
        self.schemes.load(current=cfg.scheme, customs=cfg.customs)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: how many kinds of question are on,
        and the name of the color scheme.

        Examples
        --------
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings(
        ...         questions={"minor"},
        ...         scheme="midnight",
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> (
        ...     panel.questions_row.value.text(),
        ...     panel.colors_row.value.text(),
        ... )
        ('1 of 3', 'Midnight')
        """
        self.questions_row.value.setText(
            f"{len(self.cfg.active_questions())}"
            " of "
            f"{len(settings.CIRCLE_QUESTIONS)}",
        )
        self.colors_row.value.setText(self.cfg.active_scheme().name)

    def _questions_edited(self) -> None:
        """
        Take the checked kinds of question into the settings, save them
        and say so.

        Examples
        --------
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel.questions.boxes["numeral"].setChecked(
        ...     False
        ... )
        >>> sorted(cfg.questions)
        ['major', 'minor']
        >>> store().remove("circle")
        """
        self.cfg.questions = self.questions.selected()
        save_circle(self.cfg)
        self.changed.emit()

    def _scheme_chosen(self, key: str) -> None:
        """
        Use a color scheme: take it into the settings, save it and say
        so.

        Parameters
        ----------
        key : str
            The key of the scheme that was clicked.

        Examples
        --------
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._scheme_chosen("ember")
        >>> (
        ...     cfg.scheme,
        ...     panel.schemes.thumbs[
        ...         "ember"
        ...     ].isChecked(),
        ...     panel.colors_row.value.text(),
        ... )
        ('ember', True, 'Ember')
        >>> store().remove("circle")
        """
        self.cfg.scheme = key
        save_circle(self.cfg)
        self.schemes.load(current=key, customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()

    def _new_scheme(self) -> None:
        """
        Open the editor on a new scheme of your own.

        Examples
        --------
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings()
        ... )
        >>> panel._new_scheme()
        >>> (
        ...     panel.editor.record()["id"],
        ...     panel.editor.delete_button.isHidden(),
        ... )
        ('custom-1', True)
        """
        self.editor.load(None, taken=self.cfg.customs)
        self._go(3)

    def _edit_scheme(self, key: str) -> None:
        """
        Open the editor on one of your schemes.

        Parameters
        ----------
        key : str
            Its key.

        Examples
        --------
        >>> from alto.circle_schemes import record_of
        >>> mine = record_of(
        ...     "custom-1",
        ...     name="Mine",
        ...     mode="single",
        ...     colors=["#2f6bd0"],
        ... )
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings(customs=[mine])
        ... )
        >>> panel._edit_scheme("custom-1")
        >>> (
        ...     panel.editor.name.text(),
        ...     panel.editor.delete_button.isHidden(),
        ... )
        ('Mine', False)
        """
        for record in self.cfg.customs:
            if record["id"] == key:
                self.editor.load(record, taken=self.cfg.customs)
                self._go(3)
                return

    def _scheme_saved(self, record: CustomRecord) -> None:
        """
        Keep a scheme of your own, use it, save it and go back to the
        list.

        Parameters
        ----------
        record : CustomRecord
            The scheme from the editor: a new one is added, one that has
            the same key is replaced.

        Examples
        --------
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._new_scheme()
        >>> panel._scheme_saved(panel.editor.record())
        >>> (
        ...     cfg.scheme,
        ...     [r["name"] for r in cfg.customs],
        ...     "custom-1" in panel.schemes.thumbs,
        ... )
        ('custom-1', ['My colors'], True)
        >>> store().remove("circle")
        """
        others = [
            existing
            for existing in self.cfg.customs
            if existing["id"] != record["id"]
        ]
        self.cfg.customs = sorted(
            [*others, record],
            key=lambda item: item["id"],
        )
        self.cfg.scheme = record["id"]
        save_circle(self.cfg)
        self.schemes.load(current=record["id"], customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()
        self.stack.setCurrentIndex(3)
        self._go(2)

    def _scheme_deleted(self, key: str) -> None:
        """
        Delete a scheme of your own; if it was the one in use, go back
        to the default.

        Parameters
        ----------
        key : str
            Its key.

        Examples
        --------
        >>> from alto.circle_schemes import record_of
        >>> mine = record_of(
        ...     "custom-1",
        ...     name="Mine",
        ...     mode="single",
        ...     colors=["#2f6bd0"],
        ... )
        >>> cfg = settings.CircleSettings(
        ...     customs=[mine], scheme="custom-1"
        ... )
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._scheme_deleted("custom-1")
        >>> cfg.customs, cfg.scheme
        ([], 'cyan-indigo')
        >>> store().remove("circle")
        """
        self.cfg.customs = [
            record for record in self.cfg.customs if record["id"] != key
        ]
        if self.cfg.scheme == key:
            self.cfg.scheme = DEFAULT_SCHEME
        save_circle(self.cfg)
        self.schemes.load(current=self.cfg.scheme, customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()
        self._go(2)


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
    Chord Quality uses this row to limit the number of answers.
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
    ...     ChordQualities,
    ... )
    >>> _exercise_panel(ChordQualities()) is None
    True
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
