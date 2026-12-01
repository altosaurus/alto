"""
The settings the keyboard and staff chord panels share: the Scale Key
and Chords pages and the Inversions switch in `ChordChoicePanel`, the
Question Type choices of the identification exercises in
`ChordNamingPanel`, and the Chord Symbols choices.

The staff exercise's panel is in `chord_identification` and the
keyboard exercises' in `keyboard_chords`.

Examples
--------
>>> from alto import settings
>>> from alto.ui.practice.settings.keyboard_chords import (
...     KeyboardChordSettingsPanel,
... )
>>> panel = KeyboardChordSettingsPanel(settings.KeyboardChordSettings())
>>> isinstance(panel, ChordChoicePanel)
True
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QLabel,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ExerciseSettingsPanel,
    MenuRow,
    ScaleKeyPicker,
    ToggleRow,
    add_radio_option,
    chord_type_checklist,
)

if TYPE_CHECKING:
    from collections.abc import Callable


def with_note(body: QWidget, *, text: str) -> QWidget:
    """
    Put a gray explanation under a page's choices.

    Parameters
    ----------
    body : QWidget
        The choices.
    text : str
        The explanation. Keyword-only.

    Returns
    -------
    QWidget
        The choices with the explanation below them.

    Examples
    --------
    >>> noted = with_note(QWidget(), text="Hello")
    >>> [label.text() for label in noted.findChildren(QLabel)]
    ['Hello']
    """
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(body)
    note = QLabel(text)
    note.setWordWrap(True)
    note.setStyleSheet("color: gray;")
    layout.addWidget(note)
    return page


def add_symbols_option(
    panel: ExerciseSettingsPanel,
    *,
    layout: QVBoxLayout,
    selected: str,
    changed: Callable[[str], None],
) -> tuple[MenuRow, QWidget]:
    """
    Add the Chord symbols row and its page of styles, with an example
    of each.

    Parameters
    ----------
    panel : ExerciseSettingsPanel
        Panel that owns the page.
    layout : QVBoxLayout
        The menu's rows.
    selected : str
        The style in force, one of `CHORD_SYMBOL_STYLES`. Keyword-only.
    changed : callable
        Takes the chosen radio button's label, "Letters" or "Symbols".
        Keyword-only.

    Returns
    -------
    tuple of MenuRow and QWidget
        The row and the radio buttons.

    Examples
    --------
    >>> from alto.ui.practice.settings.keyboard_chords import (
    ...     KeyboardChordConstructionSettingsPanel,
    ... )
    >>> built = KeyboardChordConstructionSettingsPanel(
    ...     settings.KeyboardChordConstructionSettings()
    ... )
    >>> built.symbols_row.value.text()
    'Letters'
    """
    row, choices = add_radio_option(
        panel,
        layout=layout,
        title="Chord symbols",
        choices=tuple(
            style.capitalize() for style in settings.CHORD_SYMBOL_STYLES
        ),
        selected=selected.capitalize(),
        changed=changed,
    )
    examples = QLabel(
        "Letters: C, Cm, Cdim, Caug, Cmaj7, C7, Cm7, Cm7♭5, Cdim7"
        "<br><br>Symbols: C, C−, C°, C+, CΔ7, C7, C−7, Cø7, C°7",
    )
    examples.setWordWrap(True)
    examples.setStyleSheet("color: gray;")
    choice_layout = choices.layout()
    if choice_layout is not None:
        choice_layout.addWidget(examples)
    return row, choices


class ChordChoicePanel(ExerciseSettingsPanel):
    """
    A settings pane for the chords an exercise asks: the keys they are
    built in, their types, and inversions.

    A panel adds the rows with `_add_chord_rows` and their pages with
    `_chord_pages`.

    Attributes
    ----------
    cfg : ChordChoice
        The settings being edited.
    scale_key_row, chords_row : MenuRow
        The rows that open the Scale Key and Chords pages.
    scale_keys : ScaleKeyPicker
        The major and minor keys whose tonics chords are built on.
    types : ChoiceChecklist
        The chord types.
    inversions_row : ToggleRow
        The switch that also asks chords in inversion.

    Examples
    --------
    >>> from alto.ui.practice.settings.keyboard_chords import (
    ...     KeyboardChordSettingsPanel,
    ... )
    >>> panel = KeyboardChordSettingsPanel(
    ...     settings.KeyboardChordSettings()
    ... )
    >>> panel.chords_row.value.text()
    '9 of 9'
    """

    cfg: settings.ChordChoice
    scale_key_row: MenuRow
    chords_row: MenuRow
    scale_keys: ScaleKeyPicker
    types: ChoiceChecklist
    inversions_row: ToggleRow

    def _add_chord_rows(self, layout: QVBoxLayout, *, first_page: int) -> None:
        """
        Add the Scale Key and Chords rows and the Inversions switch to
        the menu.

        Parameters
        ----------
        layout : QVBoxLayout
            The menu's rows.
        first_page : int
            Where the Scale Key page sits in the stack; the Chords page
            follows it. Keyword-only.

        Examples
        --------
        Chord Identification's Scale Key page follows its Staff Key.
        """
        self.scale_key_row = MenuRow("Scale Key")
        self.scale_key_row.setToolTip("Keys whose tonic a chord is built on")
        self.scale_key_row.clicked.connect(lambda: self._go(first_page))
        self.chords_row = MenuRow("Chords")
        self.chords_row.clicked.connect(lambda: self._go(first_page + 1))
        self.inversions_row = ToggleRow("Inversions")
        self.inversions_row.setToolTip(
            "Also ask chords with the third, fifth or seventh lowest",
        )
        self.inversions_row.setOn(self.cfg.inversions)
        self.inversions_row.switched.connect(self._inversions_toggled)
        for row in (self.scale_key_row, self.chords_row, self.inversions_row):
            layout.addWidget(row)

    def _chord_pages(self) -> tuple[QWidget, QWidget]:
        """
        Build the Scale Key and Chords pages.

        Returns
        -------
        tuple of QWidget
            The two pages, not yet in the stack.

        Examples
        --------
        The Scale Key page has a Major and a Minor tab.
        """
        cfg = self.cfg
        self.scale_keys = ScaleKeyPicker(
            major_keys=cfg.keys,
            minor_keys=cfg.minor_keys,
        )
        self.scale_keys.major_keys.changed.connect(self._scale_keys_edited)
        self.scale_keys.minor_keys.changed.connect(self._scale_keys_edited)
        scale_page = self._scrolling_page(
            "Scale Key",
            body=with_note(
                self.scale_keys,
                text=(
                    "Each chord is built on the tonic of a checked key: "
                    "D major and B minor give chords on D and on B."
                ),
            ),
        )
        self.types = chord_type_checklist(cfg.types, label=str.capitalize)
        self.types.changed.connect(self._types_edited)
        return scale_page, self._menu_page("Chords", body=self.types)

    def _refresh_chord_summaries(self) -> None:
        """
        Show how many keys and chord types are checked.

        Examples
        --------
        >>> from alto.ui.practice.settings.keyboard_chords import (
        ...     KeyboardChordSettingsPanel,
        ... )
        >>> panel = KeyboardChordSettingsPanel(
        ...     settings.KeyboardChordSettings(
        ...         keys={0}, minor_keys=set()
        ...     )
        ... )
        >>> panel._refresh_chord_summaries()
        >>> panel.scale_key_row.value.text()
        '1 major · 0 minor'
        """
        self.scale_keys.update_summary(self.scale_key_row)
        count = len(self.cfg.active_types())
        self.chords_row.value.setText(
            f"{count} of {len(settings.ARPEGGIO_TYPES)}",
        )

    def _scale_keys_edited(self) -> None:
        """
        Take the checked major and minor keys into the settings, save
        them and say so.

        Examples
        --------
        >>> from alto.ui.practice.settings.keyboard_chords import (
        ...     KeyboardChordSettingsPanel,
        ... )
        >>> cfg = settings.KeyboardChordSettings(
        ...     keys={0}, minor_keys=set()
        ... )
        >>> panel = KeyboardChordSettingsPanel(cfg)
        >>> panel.scale_keys.minor_keys.boxes[1].setChecked(True)
        >>> cfg.minor_keys
        {1}
        """
        self.cfg.keys = self.scale_keys.major_keys.selected()
        self.cfg.minor_keys = self.scale_keys.minor_keys.selected()
        self._save_and_emit()

    def _types_edited(self) -> None:
        """
        Take the checked chord types into the settings, save them and
        say so.

        Examples
        --------
        >>> from alto.ui.practice.settings.keyboard_chords import (
        ...     KeyboardChordSettingsPanel,
        ... )
        >>> cfg = settings.KeyboardChordSettings()
        >>> panel = KeyboardChordSettingsPanel(cfg)
        >>> panel.types.boxes["augmented"].setChecked(False)
        >>> "augmented" in cfg.types
        False
        """
        self.cfg.types = self.types.selected()
        self._save_and_emit()

    def _inversions_toggled(self, on: bool) -> None:
        """
        Ask chords in inversion too, or only in root position, save the
        choice and say so.

        Parameters
        ----------
        on : bool
            Whether inverted chords are asked.

        Examples
        --------
        >>> from alto.ui.practice.settings.keyboard_chords import (
        ...     KeyboardChordSettingsPanel,
        ... )
        >>> cfg = settings.KeyboardChordSettings()
        >>> panel = KeyboardChordSettingsPanel(cfg)
        >>> panel._inversions_toggled(True)
        >>> cfg.inversions
        True
        """
        self.cfg.inversions = on
        self._save_and_emit()


class ChordNamingPanel(ChordChoicePanel):
    """
    The chord settings of an identification exercise, with what the
    learner names about each chord.

    A panel adds the Question Type row with `_add_question_type` once
    its pages are in the stack.

    Attributes
    ----------
    cfg : ChordNaming
        The settings being edited.
    question_type_row : MenuRow
        The row that opens the Question Type page.

    Examples
    --------
    >>> from alto.ui.practice.settings.keyboard_chords import (
    ...     KeyboardChordSettingsPanel,
    ... )
    >>> panel = KeyboardChordSettingsPanel(
    ...     settings.KeyboardChordSettings()
    ... )
    >>> isinstance(panel, ChordNamingPanel)
    True
    """

    cfg: settings.ChordNaming
    question_type_row: MenuRow

    def _add_question_type(self, layout: QVBoxLayout) -> None:
        """
        Add the Question Type row and its page, the row just above the
        Inversions switch.

        Parameters
        ----------
        layout : QVBoxLayout
            The menu's rows.

        Examples
        --------
        The row shows the chosen type, such as Quality Only.
        """
        self.question_type_row, _ = add_radio_option(
            self,
            layout=layout,
            title="Question Type",
            choices=tuple(settings.CHORD_QUESTION_TYPES.values()),
            selected=settings.CHORD_QUESTION_TYPES[self.cfg.question_type],
            changed=self._question_type_chosen,
        )
        self.question_type_row.setToolTip(
            "Name the quality, the root and quality, or the chord symbol",
        )
        layout.removeWidget(self.question_type_row)
        layout.insertWidget(
            layout.indexOf(self.inversions_row),
            self.question_type_row,
        )

    def _question_type_chosen(self, label: str) -> None:
        """
        Ask for what the chosen question type names, save the choice
        and say so.

        Parameters
        ----------
        label : str
            The chosen radio button's label, a value of
            `CHORD_QUESTION_TYPES`.

        Examples
        --------
        >>> from alto.ui.practice.settings.keyboard_chords import (
        ...     KeyboardChordSettingsPanel,
        ... )
        >>> cfg = settings.KeyboardChordSettings()
        >>> panel = KeyboardChordSettingsPanel(cfg)
        >>> panel._question_type_chosen("Root and Symbol")
        >>> cfg.question_type
        'root_symbol'
        """
        self.cfg.question_type = next(
            key
            for key, name in settings.CHORD_QUESTION_TYPES.items()
            if name == label
        )
        self._save_and_emit()
