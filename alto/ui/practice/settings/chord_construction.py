"""
The settings panel for Chord Construction: clefs, chord qualities,
inversions, the chord symbols shown, and where the chord starts.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = ChordConstructionSettingsPanel(settings.chord_construction)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from PySide6.QtWidgets import (
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.exercises.library import CHORD_SYMBOLS
from alto.settings import CLEFS
from alto.ui.practice.settings.exercise_settings import save_chord_construction
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ClefsPanel,
    MenuRow,
    add_radio_option,
    chord_type_checklist,
)

_CHORD_START_MODE_TIPS: Mapping[str, str] = MappingProxyType(
    dict[str, str](
        {
            "single": "Give each chord one of the checked notes",
            "cumulative": "Give each chord all of the checked notes",
            "mixed": "Give each chord any combination of the checked notes",
        },
    ),
)  # what each way of giving the starting notes does
_CHORD_START_LABELS: Mapping[str, str] = MappingProxyType(
    dict[str, str](
        {
            "none": "None",
            "root": "Root",
            "third": "3rd",
            "fifth": "5th",
            "seventh": "7th",
        },
    ),
)
_CHORD_START_SHORT: Mapping[str, str] = MappingProxyType(
    dict[str, str](
        {
            "none": "None",
            "root": "Root",
            "third": "3rd",
            "fifth": "5th",
            "seventh": "7th",
        },
    ),
)


class ChordConstructionSettingsPanel(ClefsPanel):
    """
    The settings of the chord construction exercise: a menu with Clefs,
    Chord types, Starting notes and Chord symbols pages.

    Edits are live: each changes the settings, saves them and emits
    `changed`.

    Attributes
    ----------
    cfg : ChordConstructionSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages.
    boxes : dict of str to QCheckBox
        The clef checkboxes.
    types : ChoiceChecklist
        The chord types.
    starts : ChoiceChecklist
        The chord tones that may already be on the staff.
    symbols_row : MenuRow
        The menu row for how chords are written.
    symbols : QWidget
        The Letters and Symbols radio buttons.

    Examples
    --------
    >>> panel = ChordConstructionSettingsPanel(
    ...     settings.ChordConstructionSettings()
    ... )
    >>> panel.types_row.value.text(), panel.stack.count()
    ('5 of 9', 5)
    >>> panel.starts_row.value.text()
    'None'
    >>> panel.symbols_row.value.text()
    'Letters'
    """

    cfg: settings.ChordConstructionSettings

    def __init__(
        self,
        cfg: settings.ChordConstructionSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : ChordConstructionSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = ChordConstructionSettingsPanel(
        ...     settings.ChordConstructionSettings()
        ... )
        >>> "half-diminished 7th" in panel.types.boxes
        True
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self._add_clefs_row(page=1)

        def example(kind: str) -> str:
            """
            Write a chord type on C in both styles.

            Parameters
            ----------
            kind : str
                A key of `CHORDS`.

            Returns
            -------
            str
                Such as "Cdim, C°"; one symbol when both agree.

            Examples
            --------
            The dominant 7th is C7 in both styles.
            """
            forms = dict.fromkeys(
                f"C{CHORD_SYMBOLS[style][kind]}"
                for style in settings.CHORD_SYMBOL_STYLES
            )
            return ", ".join(forms)

        self.types_row = MenuRow("Chord types")
        self.types_row.clicked.connect(lambda: self._go(2))
        self.starts_row = MenuRow("Starting notes")
        self.starts_row.setToolTip(
            "Put one of the chord's notes on the staff before you start",
        )
        self.starts_row.clicked.connect(lambda: self._go(3))
        mlay.addWidget(self.clefs_row)
        mlay.addWidget(self.types_row)
        mlay.addWidget(self.starts_row)
        mlay.addStretch()

        clefs_page = self._clefs_page(CLEFS)
        self.types = chord_type_checklist(
            cfg.types,
            label=lambda kind: f"{kind.capitalize()} ({example(kind)})",
        )
        self.types.changed.connect(self._types_edited)
        types_page = self._menu_page("Chord types", body=self.types)
        self.starts = ChoiceChecklist(
            [
                (
                    "",
                    [
                        (start, _CHORD_START_LABELS[start])
                        for start in settings.CHORD_STARTS
                    ],
                ),
            ],
            selected=cfg.starts,
        )
        self.starts.changed.connect(self._starts_edited)
        modes = QWidget()
        modes_layout = QVBoxLayout(modes)
        modes_layout.setContentsMargins(0, 0, 0, 0)
        heading = QLabel("Given")
        heading.setStyleSheet("color: gray;")
        modes_layout.addWidget(heading)
        self.start_modes: dict[str, QRadioButton] = {}
        for mode in settings.CHORD_START_MODES:
            radio = QRadioButton(mode.capitalize())
            radio.setToolTip(_CHORD_START_MODE_TIPS[mode])
            radio.setChecked(mode == cfg.start_mode)
            radio.toggled.connect(
                lambda checked, chosen=mode: self._start_mode_edited(
                    chosen,
                    checked=checked,
                ),
            )
            modes_layout.addWidget(radio)
            self.start_modes[mode] = radio
        starts_note = QLabel(
            "Single gives each chord one of the checked notes, "
            "Cumulative all of them together, and Mixed any combination "
            "of them. Keep None checked to have some chords start on a "
            "blank staff. Given notes are written without their signs "
            "and named under the chord's name. You place the rest "
            "around them, then add the sharps and flats the chord "
            "needs. A triad has no 7th, so it is never given one.",
        )
        starts_note.setWordWrap(True)
        starts_note.setStyleSheet("color: gray;")
        starts_body = QWidget()
        starts_layout = QVBoxLayout(starts_body)
        starts_layout.setContentsMargins(0, 0, 0, 0)
        starts_layout.addWidget(self.starts)
        starts_layout.addSpacing(8)
        starts_layout.addWidget(modes)
        starts_layout.addSpacing(8)
        starts_layout.addWidget(starts_note)
        starts_page = self._menu_page("Starting notes", body=starts_body)
        self._add_pages(menu, clefs_page, types_page, starts_page)
        self.symbols_row, self.symbols = add_radio_option(
            self,
            layout=mlay,
            title="Chord symbols",
            choices=tuple(
                style.capitalize() for style in settings.CHORD_SYMBOL_STYLES
            ),
            selected=cfg.symbols.capitalize(),
            changed=self._symbols_edited,
        )
        examples = QLabel(
            "Letters: C, Cm, Cdim, Caug, Cmaj7, C7, Cm7, Cm7♭5, Cdim7"
            "<br><br>Symbols: C, C−, C°, C+, CΔ7, C7, C−7, Cø7, C°7",
        )
        examples.setWordWrap(True)
        examples.setStyleSheet("color: gray;")
        layout = self.symbols.layout()
        if layout is not None:
            layout.addWidget(examples)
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
        >>> from alto.ui.store import store
        >>> cfg = settings.ChordConstructionSettings()
        >>> panel = ChordConstructionSettingsPanel(cfg)
        >>> panel._symbols_edited("Symbols")
        >>> cfg.symbols, str(store().value("chordConstruction/symbols"))
        ('symbols', 'symbols')
        >>> store().remove("chordConstruction")
        """
        self.cfg.symbols = label.lower()
        self._save_and_emit()

    def _start_mode_edited(self, mode: str, *, checked: bool) -> None:
        """
        Take how the starting notes are given into the settings, save it
        and say so.

        Parameters
        ----------
        mode : str
            The radio button's mode, from `CHORD_START_MODES`.
        checked : bool
            Whether that button was just checked; unchecking does
            nothing. Keyword-only.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ChordConstructionSettings()
        >>> panel = ChordConstructionSettingsPanel(cfg)
        >>> panel.start_modes["mixed"].setChecked(True)
        >>> saved = store().value("chordConstruction/startMode")
        >>> cfg.start_mode, str(saved), panel.starts_row.value.text()
        ('mixed', 'mixed', 'None (Mixed)')
        >>> store().remove("chordConstruction")
        """
        if not checked:
            return
        self.cfg.start_mode = mode
        self._refresh_summaries()
        self._save_and_emit()

    def _starts_edited(self) -> None:
        """
        Take the checked starting notes into the settings, save them and
        say so.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ChordConstructionSettings()
        >>> panel = ChordConstructionSettingsPanel(cfg)
        >>> panel.starts.boxes["third"].setChecked(True)
        >>> sorted(cfg.starts), panel.starts_row.value.text()
        (['none', 'third'], 'None, 3rd')
        >>> store().remove("chordConstruction")
        """
        self.cfg.starts = self.starts.selected()
        self._refresh_summaries()
        self._save_and_emit()

    def _refresh_summaries(self) -> None:
        """
        Show the clefs and how many chord types are chosen.

        Examples
        --------
        >>> cfg = settings.ChordConstructionSettings(types={"minor"})
        >>> panel = ChordConstructionSettingsPanel(cfg)
        >>> panel._refresh_summaries()
        >>> panel.types_row.value.text()
        '1 of 9'
        """
        self.clef_pictures.set_clefs(self.cfg.active_clefs())
        self.types_row.value.setText(
            f"{len(self.cfg.active_types())} of "
            f"{len(settings.ARPEGGIO_TYPES)}",
        )
        starts = [s for s in settings.CHORD_STARTS if s in self.cfg.starts]
        summary = ", ".join(_CHORD_START_SHORT[s] for s in starts or ["none"])
        if self.cfg.start_mode != "single":
            summary += f" ({self.cfg.start_mode.capitalize()})"
        self.starts_row.value.setText(summary)

    def _persist(self) -> None:
        """
        Save the chord construction settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = ChordConstructionSettingsPanel(
        ...     settings.ChordConstructionSettings(clefs={"alto"})
        ... )
        >>> panel._persist()
        >>> str(store().value("chordConstruction/clefs"))
        'alto'
        >>> store().remove("chordConstruction")
        """
        save_chord_construction(self.cfg)

    def _types_edited(self) -> None:
        """
        Take the checked chord types into the settings, save them and
        say so.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ChordConstructionSettings()
        >>> panel = ChordConstructionSettingsPanel(cfg)
        >>> panel.types.boxes["minor 7th"].setChecked(True)
        >>> "minor 7th" in cfg.types
        True
        >>> store().remove("chordConstruction")
        """
        self.cfg.types = self.types.selected()
        self._save_and_emit()
