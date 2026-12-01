"""
The settings panel for the interval exercises on the staff: clefs,
range, staff key, display, quality, intervals, accidentals, note
value, buttons, inversions, and consonance.

Interval Identification and Interval Construction each get one, with
their own settings. `settings_panel_for` in `settings_panel` builds
it.

Examples
--------
>>> from alto import settings
>>> panel = IntervalSettingsPanel(settings.intervals)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.theory.pitch import ACCIDENTAL_SYMBOLS
from alto.ui.appearance.zoom import (
    css,
    px,
)
from alto.ui.diagrams.pictures import (
    RangePictures,
    ValuePictures,
)
from alto.ui.practice.settings.interval_range import IntervalRangeSlider
from alto.ui.practice.settings.settings_menu import (
    ROW_PICTURE_WIDTH,
    ChoiceChecklist,
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    StaffRangePanel,
    ToggleRow,
    buttons_page,
    guard_last,
    show_keys,
)
from alto.ui.store import store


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
        >>> from alto.ui.store import store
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
