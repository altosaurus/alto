"""
The settings panel for Keyboard Intervals: range, intervals, and
buttons.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = KeyboardIntervalSettingsPanel(settings.keyboard_intervals)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.settings import key_name
from alto.ui.appearance.zoom import px
from alto.ui.diagrams.keyboard import KeyboardSpan
from alto.ui.practice.settings.exercise_settings import save_keyboard_intervals
from alto.ui.practice.settings.interval_range import IntervalRangeSlider
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    KeyboardRangePanel,
    MenuRow,
    ToggleRow,
    arrow_button,
)
from alto.ui.widgets.dropdown import FieldComboBox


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

        An index past the range leaves the selection as it was.

        >>> panel._interval_endpoint_picked("high", index=99)
        >>> max(panel.cfg.intervals)
        12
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
        >>> from alto.ui.store import store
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
