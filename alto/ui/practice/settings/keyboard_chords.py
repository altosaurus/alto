"""
The settings panels for the keyboard chord exercises: range, scale key,
chords and inversions, with the question type for Keyboard Chord
Identification and the chord symbols for Keyboard Chord Construction.

`settings_panel_for` in `settings_panel` builds them for the exercises
and adds the Buttons row where there are buttons.

Examples
--------
>>> from alto import settings
>>> panel = KeyboardChordSettingsPanel(settings.keyboard_chords)
>>> panel.stack.count()  # the menu and four pages
5
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.ui.diagrams.keyboard import KeyboardSpan
from alto.ui.practice.settings.chord_choice import (
    ChordChoicePanel,
    ChordNamingPanel,
    add_symbols_option,
)
from alto.ui.practice.settings.exercise_settings import (
    save_keyboard_chord_construction,
    save_keyboard_chords,
)
from alto.ui.practice.settings.settings_menu import (
    KeyboardRangePanel,
    MenuRow,
)


class KeyboardChordPanel(KeyboardRangePanel, ChordChoicePanel):
    """
    The settings both keyboard chord exercises share: the keys a chord
    may use, and the chords to ask.

    Edits are live: each changes the settings, saves them and emits
    `changed`.

    Attributes
    ----------
    cfg : KeyboardChordChoice
        The settings being edited.
    span : KeyboardSpan
        The Range page's piano, dragged to choose the keys.

    Examples
    --------
    >>> panel = KeyboardChordConstructionSettingsPanel(
    ...     settings.KeyboardChordConstructionSettings()
    ... )
    >>> panel.low_label.text(), panel.high_label.text()
    ('C3', 'C5')
    """

    cfg: settings.KeyboardChordChoice

    def _build_chord_menu(
        self,
        cfg: settings.KeyboardChordChoice,
    ) -> QVBoxLayout:
        """
        Build the menu and the Range, Scale Key and Chords pages.

        Parameters
        ----------
        cfg : KeyboardChordChoice
            The settings to edit.

        Returns
        -------
        QVBoxLayout
            The menu's rows, for the panel to add its own.

        Examples
        --------
        >>> panel = KeyboardChordConstructionSettingsPanel(
        ...     settings.KeyboardChordConstructionSettings()
        ... )
        >>> panel.range_row.title.text()
        '<b>Range</b>'
        """
        self.cfg = cfg
        cfg.low, cfg.high = cfg.bounds()
        menu, mlay = self._build_menu()
        mlay.addWidget(self._add_range_row())
        self._add_chord_rows(mlay, first_page=2)
        mlay.addStretch()
        self.span = KeyboardSpan()
        range_page = self._menu_page(
            "Range",
            body=self._range_body(
                self.span,
                changed=self._set_range,
                hint="Choose a range that fits every key of a chord.",
            ),
        )
        self._add_pages(menu, range_page, *self._chord_pages())
        return mlay

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: the range, scale keys and how many
        chord types.

        Examples
        --------
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings(low=60, high=72)
        ... )
        >>> panel._refresh_summaries()
        >>> panel.range_keyboard.toolTip()
        'C4 to C5'
        """
        self._show_range(self.cfg.low, high=self.cfg.high, span=self.span)
        self._refresh_chord_summaries()

    def _step(self, which: str, *, delta: int) -> None:
        """
        Move one end of the range by some keys, keeping at least two
        keys in it.

        Parameters
        ----------
        which : str
            The end to move, "low" or "high".
        delta : int
            How many keys to move it, up (positive) or down.
            Keyword-only.

        Examples
        --------
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings()
        ... )
        >>> panel._step("low", delta=1)
        >>> panel.cfg.low
        49
        """
        low, high = self.cfg.bounds()
        if which == "low":
            low = min(low + delta, high - 1)
        else:
            high = max(high + delta, low + 1)
        self._set_range(low, high)

    def _set_range(  # noqa: PLR0917 (the Qt signal supplies two positional arguments)
        self,
        low: int,
        high: int,
    ) -> None:
        """
        Take a chosen range into the settings, save it and say so.

        Parameters
        ----------
        low : int
            The lowest key, as a MIDI number.
        high : int
            The highest key.

        Examples
        --------
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings()
        ... )
        >>> panel._set_range(64, 60)
        >>> panel.cfg.bounds()
        (60, 64)
        """
        self.cfg.low, self.cfg.high = settings.two_key_bounds(low, high=high)
        self._save_and_emit()


class KeyboardChordSettingsPanel(KeyboardChordPanel, ChordNamingPanel):
    """
    The settings of the keyboard chord identification exercise: those
    of `KeyboardChordPanel`, and what to name.

    Attributes
    ----------
    cfg : KeyboardChordSettings
        The settings being edited.

    Examples
    --------
    >>> panel = KeyboardChordSettingsPanel(
    ...     settings.KeyboardChordSettings()
    ... )
    >>> panel.low_label.text(), panel.high_label.text()
    ('C3', 'C5')
    """

    cfg: settings.KeyboardChordSettings

    def __init__(
        self,
        cfg: settings.KeyboardChordSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : KeyboardChordSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings()
        ... )
        >>> panel.question_type_row.value.text()
        'Quality Only'
        """
        super().__init__(parent)
        self._add_question_type(self._build_chord_menu(cfg))
        self._refresh_summaries()

    def _persist(self) -> None:
        """
        Save the keyboard chord settings and show them in the menu.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings(low=55)
        ... )
        >>> panel._persist()
        >>> str(store().value("keyboardChords/low"))
        '55'
        >>> store().remove("keyboardChords")
        """
        save_keyboard_chords(self.cfg)
        self._refresh_summaries()


class KeyboardChordConstructionSettingsPanel(KeyboardChordPanel):
    """
    The settings of the keyboard chord construction exercise: those of
    `KeyboardChordPanel`, and how chord symbols are written.

    Attributes
    ----------
    cfg : KeyboardChordConstructionSettings
        The settings being edited.
    symbols_row : MenuRow
        The row that opens the Chord symbols page.
    symbols : QWidget
        The Letters and Symbols radio buttons.

    Examples
    --------
    >>> panel = KeyboardChordConstructionSettingsPanel(
    ...     settings.keyboard_chord_construction
    ... )
    >>> panel.stack.count()  # the menu and four pages
    5
    """

    cfg: settings.KeyboardChordConstructionSettings
    symbols_row: MenuRow
    symbols: QWidget

    def __init__(
        self,
        cfg: settings.KeyboardChordConstructionSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : KeyboardChordConstructionSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = KeyboardChordConstructionSettingsPanel(
        ...     settings.KeyboardChordConstructionSettings()
        ... )
        >>> panel.chords_row.value.text()
        '9 of 9'
        """
        super().__init__(parent)
        self.symbols_row, self.symbols = add_symbols_option(
            self,
            layout=self._build_chord_menu(cfg),
            selected=cfg.symbols,
            changed=self._symbols_edited,
        )
        self._refresh_summaries()

    def _persist(self) -> None:
        """
        Save the keyboard chord construction settings and show them in
        the menu.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = KeyboardChordConstructionSettingsPanel(
        ...     settings.KeyboardChordConstructionSettings(high=70)
        ... )
        >>> panel._persist()
        >>> str(store().value("keyboardChordConstruction/high"))
        '70'
        >>> store().remove("keyboardChordConstruction")
        """
        save_keyboard_chord_construction(self.cfg)
        self._refresh_summaries()

    def _symbols_edited(self, label: str) -> None:
        """
        Write chords in the chosen style, save it and say so.

        Parameters
        ----------
        label : str
            The chosen radio button, "Letters" or "Symbols".

        Examples
        --------
        >>> cfg = settings.KeyboardChordConstructionSettings()
        >>> panel = KeyboardChordConstructionSettingsPanel(cfg)
        >>> panel._symbols_edited("Symbols")
        >>> cfg.symbols
        'symbols'
        """
        self.cfg.symbols = label.lower()
        self._save_and_emit()
