"""
The settings panel for Arpeggio Names: clefs, arpeggio types,
inversions, and key signatures.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = ArpeggioSettingsPanel(settings.arpeggio)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QLabel,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.settings import CLEFS
from alto.theory.scales import INVERSION_NAMES
from alto.ui.practice.settings.exercise_settings import save_arpeggio
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ClefsPanel,
    KeyDiagram,
    KeySignaturePage,
    MenuRow,
    chord_type_checklist,
    show_keys,
    take_key_page,
)

_INVERSION_SHORT = (
    "Root",
    "1st",
    "2nd",
    "3rd",
)


def settings_inversion_names() -> tuple[str, ...]:
    """
    Return the inversions as they are written in the settings.

    Returns
    -------
    tuple of str
        'Root position', '1st inversion', '2nd inversion' and '3rd
        inversion'.

    Examples
    --------
    >>> settings_inversion_names()
    ('Root position', '1st inversion', '2nd inversion', '3rd inversion')
    """
    return tuple(n.capitalize() for n in INVERSION_NAMES)


class ArpeggioSettingsPanel(ClefsPanel):
    """
    The settings of the arpeggio exercise: a menu with a page for each
    group of settings.

    The menu has Clefs, Arpeggio types, Inversions and Key signatures.
    Edits are live: each changes the settings, saves them
    and emits `changed`.

    Attributes
    ----------
    cfg : ArpeggioSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages.
    boxes : dict of str to QCheckBox
        The clef checkboxes.
    types : ChoiceChecklist
        The chord types.
    inversions : ChoiceChecklist
        The inversions.
    key_page : KeySignaturePage
        The key signature sub-page.

    Examples
    --------
    >>> panel = ArpeggioSettingsPanel(
    ...     settings.ArpeggioSettings()
    ... )
    >>> panel.types_row.value.text()
    '4 of 9'
    """

    cfg: settings.ArpeggioSettings

    def __init__(
        self,
        cfg: settings.ArpeggioSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : ArpeggioSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> ArpeggioSettingsPanel(
        ...     settings.ArpeggioSettings()
        ... ).stack.count()  # the menu and four pages
        5
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self._add_clefs_row(page=1)
        self.types_row = MenuRow("Arpeggio types")
        self.types_row.clicked.connect(lambda: self._go(2))
        self.inversions_row = MenuRow("Inversions")
        self.inversions_row.clicked.connect(lambda: self._go(3))
        self.keys_row = MenuRow("Key signatures")
        self.keys_row.setToolTip(
            (
                "Draw a key signature; the arpeggio then only gets signs "
                "where it differs from it"
            ),
        )
        self.keys_row.clicked.connect(lambda: self._go(4))
        self.keys_diagram = KeyDiagram()
        self.keys_row.attach(self.keys_diagram)
        for row in (
            self.clefs_row,
            self.types_row,
            self.inversions_row,
            self.keys_row,
        ):
            mlay.addWidget(row)
        mlay.addStretch()

        # layer 2: clefs (the ones with a single staff)
        clefs_page = self._clefs_page(CLEFS)

        # layer 2: arpeggio types, and inversions
        self.types = chord_type_checklist(cfg.types, label=str.capitalize)
        self.types.changed.connect(self._types_edited)
        types_page = self._menu_page("Arpeggio types", body=self.types)
        names = settings_inversion_names()
        self.inversions = ChoiceChecklist(
            [("", [(i, names[i]) for i in settings.INVERSIONS])],
            selected=cfg.inversions,
        )
        self.inversions.changed.connect(self._inversions_edited)
        note = QLabel(
            (
                "A triad has no 3rd inversion, so that choice only applies"
                " to seventh chords."
            ),
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")
        inv_body = QWidget()
        inv_lay = QVBoxLayout(inv_body)
        inv_lay.setContentsMargins(0, 0, 0, 0)
        inv_lay.addWidget(self.inversions)
        inv_lay.addWidget(note)
        inversions_page = self._menu_page("Inversions", body=inv_body)

        # layer 2: key signatures
        self.key_page = KeySignaturePage(cfg.key_signature, selected=cfg.keys)
        self.key_page.changed.connect(self._keys_edited)
        keys_page = self._menu_page("Key signatures", body=self.key_page)

        self._add_pages(
            menu,
            clefs_page,
            types_page,
            inversions_page,
            keys_page,
        )
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: the clefs, how many types, which
        inversions and the keys.

        Examples
        --------
        >>> panel = ArpeggioSettingsPanel(
        ...     settings.ArpeggioSettings(
        ...         inversions={0, 2}
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> panel.inversions_row.value.text()
        'Root, 2nd'
        """
        cfg = self.cfg
        self.clef_pictures.set_clefs(cfg.active_clefs())
        types = cfg.active_types()
        self.types_row.value.setText(
            f"{len(types)} of {len(settings.ARPEGGIO_TYPES)}",
        )
        inversions = cfg.active_inversions()
        self.inversions_row.value.setText(
            "All"
            if len(inversions) == len(settings.INVERSIONS)
            else ", ".join(_INVERSION_SHORT[i] for i in inversions),
        )
        show_keys(
            self.keys_row,
            diagram=self.keys_diagram,
            enabled=cfg.key_signature,
            keys=set(cfg.active_keys()),
        )

    def _persist(self) -> None:
        """
        Save the arpeggio settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg_ = settings.ArpeggioSettings(
        ...     clefs={"tenor"}
        ... )
        >>> panel = ArpeggioSettingsPanel(cfg_)
        >>> panel._persist()
        >>> str(store().value("arpeggio/clefs"))
        'tenor'
        >>> store().setValue(
        ...     "arpeggio/clefs", "treble,bass"
        ... )
        """
        save_arpeggio(self.cfg)

    def _types_edited(self) -> None:
        """
        Take the checked chord types into the settings, save them and
        say so.

        Examples
        --------
        >>> cfg = settings.ArpeggioSettings()
        >>> panel = ArpeggioSettingsPanel(cfg)
        >>> panel.types.boxes["minor 7th"].setChecked(
        ...     True
        ... )
        >>> "minor 7th" in cfg.types
        True
        """
        self.cfg.types = self.types.selected()
        self._save_and_emit()

    def _inversions_edited(self) -> None:
        """
        Take the checked inversions into the settings, save them and say
        so.

        Examples
        --------
        >>> cfg = settings.ArpeggioSettings()
        >>> panel = ArpeggioSettingsPanel(cfg)
        >>> panel.inversions.boxes[3].setChecked(False)
        >>> 3 in cfg.inversions
        False
        """
        self.cfg.inversions = self.inversions.selected()
        self._save_and_emit()

    def _keys_edited(self) -> None:
        """
        Take the key signature page into the settings, update the menu,
        save and say so.

        Examples
        --------
        >>> cfg = settings.ArpeggioSettings()
        >>> panel = ArpeggioSettingsPanel(cfg)
        >>> panel.key_page.switch_row.setOn(True)
        >>> panel._keys_edited()
        >>> cfg.key_signature
        True
        """
        take_key_page(self)
        self._save_and_emit()
