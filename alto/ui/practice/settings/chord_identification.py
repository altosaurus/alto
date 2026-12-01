"""
The settings panel for Chord Identification: clefs, range, staff key,
scale key, chords, question type, and inversions.

`settings_panel_for` in `settings_panel` builds it for the exercise and
adds the Buttons row.

Examples
--------
>>> from alto import settings
>>> panel = ChordIdentificationSettingsPanel(
...     settings.chord_identification
... )
>>> panel.stack.count()  # the menu and six pages
7
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from alto import settings
from alto.ui.practice.settings.chord_choice import (
    ChordNamingPanel,
    with_note,
)
from alto.ui.practice.settings.exercise_settings import (
    save_chord_identification,
)
from alto.ui.practice.settings.settings_menu import (
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    StaffRangePanel,
    show_keys,
)


class ChordIdentificationSettingsPanel(StaffRangePanel, ChordNamingPanel):
    """
    The settings of the chord identification exercise: a menu with a
    page for each group of settings, and an Inversions switch.

    The Staff Key is the signature written on the staff, and the Scale
    Key is the key whose tonic the chord is built on; they need not be
    the same. Edits are live: each changes the settings, saves them and
    emits `changed`.

    Attributes
    ----------
    cfg : ChordIdentificationSettings
        The settings being edited.
    staff_keys : KeyChecklist
        The signatures that can be drawn on the staff.

    Examples
    --------
    >>> panel = ChordIdentificationSettingsPanel(
    ...     settings.ChordIdentificationSettings()
    ... )
    >>> panel.chords_row.value.text()
    '9 of 9'
    """

    cfg: settings.ChordIdentificationSettings

    def __init__(
        self,
        cfg: settings.ChordIdentificationSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : ChordIdentificationSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = ChordIdentificationSettingsPanel(
        ...     settings.ChordIdentificationSettings()
        ... )
        >>> panel.inversions_row.isOn()
        False
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self._add_clefs_row()
        self._add_range_row()
        self.staff_key_row = MenuRow("Staff Key")
        self.staff_key_row.setToolTip("Signatures drawn on the staff")
        self.staff_keys_diagram = KeyDiagram()
        self.staff_key_row.attach(self.staff_keys_diagram)
        for index, row in enumerate(
            (self.clefs_row, self.range_row, self.staff_key_row),
            1,
        ):
            row.clicked.connect(lambda _=False, i=index: self._go(i))
            mlay.addWidget(row)
        self._add_chord_rows(mlay, first_page=4)
        mlay.addStretch()

        self.staff_keys = KeyChecklist(cfg.staff_keys)
        self.staff_keys.changed.connect(self._staff_keys_edited)
        staff_page = self._menu_page(
            "Staff Key",
            body=with_note(
                self.staff_keys,
                text=(
                    "The key signature drawn at the start of the staff. It "
                    "need not be the chord's key: with two flats on the "
                    "staff, a C major chord needs a natural on its E."
                ),
            ),
        )
        self._add_pages(
            menu,
            self._clefs_page(settings.RANGE_KEYS),
            self._range_page(),
            staff_page,
            *self._chord_pages(),
        )
        self._add_question_type(mlay)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: the clefs, ranges, staff keys,
        scale keys and how many chord types.

        Examples
        --------
        >>> panel = ChordIdentificationSettingsPanel(
        ...     settings.ChordIdentificationSettings(
        ...         clefs={"bass", "tenor"}
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> panel.clef_pictures.toolTip()
        'Bass, Tenor'
        """
        cfg = self.cfg
        clefs = cfg.active_clefs()
        self.clef_pictures.set_clefs(clefs)
        self.range_pictures.set_items([(c, *cfg.range_for(c)) for c in clefs])
        self.range_row.fit()
        show_keys(
            self.staff_key_row,
            diagram=self.staff_keys_diagram,
            enabled=True,
            keys=set(cfg.active_staff_keys()),
        )
        self._refresh_chord_summaries()

    def _persist(self) -> None:
        """
        Save the chord identification settings and show them in the
        menu.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = ChordIdentificationSettingsPanel(
        ...     settings.ChordIdentificationSettings(
        ...         clefs={"alto"}
        ...     )
        ... )
        >>> panel._persist()
        >>> str(store().value("chordIdentification/clefs"))
        'alto'
        >>> store().remove("chordIdentification")
        """
        save_chord_identification(self.cfg)
        self._refresh_summaries()

    def _staff_keys_edited(self) -> None:
        """
        Take the checked staff signatures into the settings, save them
        and say so.

        Examples
        --------
        >>> cfg = settings.ChordIdentificationSettings()
        >>> panel = ChordIdentificationSettingsPanel(cfg)
        >>> panel.staff_keys.boxes[-2].setChecked(True)
        >>> sorted(cfg.staff_keys)
        [-2, 0]
        """
        self.cfg.staff_keys = self.staff_keys.selected()
        self._save_and_emit()
