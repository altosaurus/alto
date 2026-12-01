"""
The settings panel for Keyboard Notes: range, black keys, octave
numbers, key signatures, and note names.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = KeyboardSettingsPanel(settings.keyboard)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from alto import settings
from alto.settings import key_name
from alto.ui.diagrams.keyboard import KeyboardSpan
from alto.ui.diagrams.pictures import NamePicture
from alto.ui.practice.settings.exercise_settings import save_keyboard
from alto.ui.practice.settings.note_names import _note_naming_page
from alto.ui.practice.settings.settings_menu import (
    KeyboardRangePanel,
    KeyDiagram,
    KeySignaturePage,
    MenuRow,
    ToggleRow,
    show_key_choice,
    take_key_page,
)


class KeyboardSettingsPanel(KeyboardRangePanel):
    """
    The settings of the keyboard exercise: a menu with a page for the
    range of keys.

    The menu includes Range, Black keys, Octave number, Key signatures
    and Note names.
    Edits are live: each changes the settings, saves them
    and emits `changed`.

    Attributes
    ----------
    cfg : KeyboardSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages.
    span : KeyboardSpan
        The miniature piano on the Range page, which can be dragged to
        choose the keys.
    low_label, high_label : QLabel
        The names of the lowest and highest key asked.
    key_page : KeySignaturePage
        The key signature sub-page.

    Examples
    --------
    >>> panel = KeyboardSettingsPanel(
    ...     settings.KeyboardSettings()
    ... )
    >>> (
    ...     panel.low_label.text(),
    ...     panel.high_label.text(),
    ... )
    ('C3', 'C5')
    """

    def __init__(
        self,
        cfg: settings.KeyboardSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : KeyboardSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> KeyboardSettingsPanel(
        ...     settings.KeyboardSettings()
        ... ).stack.count()  # the menu, range, keys and note names
        4
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self._add_range_row()
        self.black_keys_row = ToggleRow("Black keys")
        self.black_keys_row.setToolTip(
            "Also ask the black keys, answered by either of their names",
        )
        self.black_keys_row.setOn(cfg.black_keys)
        self.black_keys_row.switched.connect(self._black_keys_toggled)
        self.octave_row = ToggleRow("Octave number")
        self.octave_row.setToolTip(
            "Answer with the octave as well, for example C4",
        )
        self.octave_row.setOn(cfg.require_octave)
        self.octave_row.switched.connect(self._octave_toggled)
        self.keys_row = MenuRow(
            "Key signatures",
        )  # opens a page: use them or not, and which keys
        self.keys_row.setToolTip(
            (
                "Show a key signature above the keyboard and require the "
                "name that fits it"
            ),
        )
        self.keys_row.clicked.connect(lambda: self._go(2))
        self.keys_diagram = KeyDiagram()
        self.keys_row.attach(self.keys_diagram)
        self.names_row = MenuRow("Note names")
        self.name_picture = NamePicture(cfg.naming)
        self.names_row.attach(self.name_picture)
        self.names_row.clicked.connect(lambda: self._go(3))
        for row in (
            self.range_row,
            self.black_keys_row,
            self.octave_row,
            self.keys_row,
            self.names_row,
        ):
            mlay.addWidget(row)
        mlay.addStretch()

        # layer 2: range
        self.span = KeyboardSpan()
        body = self._range_body(
            self.span,
            changed=self._set_range,
            single_note=True,
        )
        range_page = self._menu_page("Range", body=body)

        # layer 2: key signatures
        self.key_page = KeySignaturePage(cfg.key_signature, selected=cfg.keys)
        self.key_page.changed.connect(self._keys_edited)
        keys_page = self._menu_page("Key signatures", body=self.key_page)

        self.naming_radios, names_page = _note_naming_page(
            cfg,
            preview=self.name_picture,
            changed=self._save_and_emit,
            back=lambda: self._go(0),
        )

        self.stack.addWidget(menu)
        self.stack.addWidget(range_page)
        self.stack.addWidget(keys_page)
        self.stack.addWidget(names_page)
        self._refresh_range()
        self._show_keys()

    def _refresh_range(self) -> None:
        """
        Show the range everywhere it appears and enable only the arrows
        that can still move.

        Examples
        --------
        >>> cfg_ = settings.KeyboardSettings()
        >>> panel = KeyboardSettingsPanel(cfg_)
        >>> cfg_.low = 50
        >>> panel._refresh_range()
        >>> panel.low_label.text()
        'D3'
        """
        # the learner's choice may reach past the sounding instrument's
        low, high = self.cfg.limited_range()
        self.low_label.setText(key_name(low))
        self.high_label.setText(key_name(high))
        self.span.set_span(low, hi=high)
        first, last = settings.keyboard_limits()
        self.span.full = (first, last)  # it can change while it is open
        self.arrows["low"][0].setEnabled(low > first)
        self.arrows["low"][1].setEnabled(
            low < high,
        )  # the lowest key can't pass the highest
        self.arrows["high"][0].setEnabled(high > low)
        self.arrows["high"][1].setEnabled(high < last)
        self.range_keyboard.set_span(low, hi=high)
        self.range_keyboard.setToolTip(f"{key_name(low)} to {key_name(high)}")

    def _step(
        self,
        which: str,
        *,
        delta: int,
    ) -> None:
        """
        Move one end of the range by some keys, keeping the lowest below
        the highest and both on the piano.

        Parameters
        ----------
        which : str
            "low" or "high".
        delta : int
            How many keys to move; positive is higher. Keyword-only.

        Examples
        --------
        >>> cfg = settings.KeyboardSettings()
        >>> panel = KeyboardSettingsPanel(cfg)
        >>> panel._step("low", delta=2)
        >>> cfg.low
        50
        >>> panel._step(
        ...     "high", delta=-100
        ... )  # the highest key cannot pass the lowest
        >>> cfg.high
        50
        """
        low, high = self.cfg.limited_range()
        first, last = settings.keyboard_limits()
        if which == "low":
            low = min(max(low + delta, first), high)
        else:
            high = max(min(high + delta, last), low)
        self._set_range(low, high)

    def _set_range(  # noqa: PLR0917  (a Qt slot: the signal passes positional arguments)
        self,
        low: int,
        high: int,
    ) -> None:
        """
        Take a new range into the settings, show it, save it and say so.

        Nothing happens if the range has not changed.

        Parameters
        ----------
        low : int
            The lowest key asked, as a MIDI number.
        high : int
            The highest key asked.

        Examples
        --------
        >>> cfg = settings.KeyboardSettings()
        >>> panel = KeyboardSettingsPanel(cfg)
        >>> panel._set_range(60, 72)
        >>> (cfg.low, cfg.high), panel.low_label.text()
        ((60, 72), 'C4')
        """
        if (low, high) == (self.cfg.low, self.cfg.high):
            return
        self.cfg.low, self.cfg.high = low, high
        self._refresh_range()
        self._save_and_emit()

    def _black_keys_toggled(self, on: bool) -> None:
        """
        Take the Black keys switch into the settings, save it and say
        so.

        Parameters
        ----------
        on : bool
            Whether the black keys are asked.

        Examples
        --------
        >>> cfg = settings.KeyboardSettings()
        >>> KeyboardSettingsPanel(
        ...     cfg
        ... )._black_keys_toggled(False)
        >>> cfg.black_keys
        False
        """
        self.cfg.black_keys = on
        self._save_and_emit()

    def _octave_toggled(self, on: bool) -> None:
        """
        Take the Octave number switch into the settings, save it and say
        so.

        Parameters
        ----------
        on : bool
            Whether the answer must include the octave.

        Examples
        --------
        >>> cfg = settings.KeyboardSettings()
        >>> KeyboardSettingsPanel(cfg)._octave_toggled(
        ...     True
        ... )
        >>> cfg.require_octave
        True
        """
        self.cfg.require_octave = on
        self._save_and_emit()

    def _show_keys(self) -> None:
        """
        Update the menu's key signature summary.

        Examples
        --------
        >>> panel = KeyboardSettingsPanel(
        ...     settings.KeyboardSettings()
        ... )
        >>> panel._show_keys()
        >>> panel.keys_row.value.text()  # key signatures are off
        'Off'
        """
        show_key_choice(self)

    def _keys_edited(self) -> None:
        """
        Take the key signature page into the settings, save it and say
        so.

        Examples
        --------
        >>> cfg = settings.KeyboardSettings()
        >>> panel = KeyboardSettingsPanel(cfg)
        >>> panel.key_page.switch_row.setOn(True)
        >>> panel._keys_edited()
        >>> cfg.key_signature
        True
        """
        take_key_page(self)
        self._save_and_emit()

    def _persist(self) -> None:
        """
        Save the keyboard settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = KeyboardSettingsPanel(
        ...     settings.keyboard
        ... )
        >>> panel._persist()
        >>> store().contains("keyboard/keys")
        True
        >>> store().remove("keyboard")
        """
        save_keyboard()
