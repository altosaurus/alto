"""
The settings panel shared by the key signature and scale exercises:
clefs, scales, and key signatures.

Key Signatures, Order of Keys, Key Signature Construction, Scale
Identification and Scale Construction each get one, with their own
settings. `settings_panel_for` in `settings_panel` builds it.

Examples
--------
>>> from alto import settings
>>> panel = KeySignatureSettingsPanel(settings.key_signatures)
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
from alto.ui.practice.settings.exercise_settings import save_key_settings
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ClefsPanel,
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    ScaleKeyPicker,
    ToggleRow,
    buttons_page,
    direction_choices,
    show_keys,
)


# How Chord Construction's starting notes are listed on their page, and
# in the menu row's summary.
class KeySignatureSettingsPanel(ClefsPanel):
    """
    The settings of a key signature exercise: a menu with a page for
    each group of settings.

    The same panel serves key signature identification, key signature
    construction and both scale exercises, each saving
    under its own name.

    The menu has Clefs, Scales and Key signatures. Both scale exercises
    have independent staff and scale key choices;
    construction also has Octave and Steps switches. Edits are live:
    each changes the settings, saves them and emits `changed`.

    Attributes
    ----------
    cfg : KeySignatureSettings
        The settings being edited.
    prefix : str
        What the settings are saved under, such as "keySignatures".
    stack : SlideStack
        The menu and its pages.
    boxes : dict of str to QCheckBox
        The clef checkboxes.
    modes : ChoiceChecklist
        The scales (major, minor and the modes).
    key_list : KeyChecklist
        The key signatures (of the scales, in scale construction).
    staff_key_list : KeyChecklist or None
        The key signatures that may be drawn on the staff; only scale
        construction has it.

    Examples
    --------
    >>> panel = KeySignatureSettingsPanel(
    ...     settings.KeySignatureSettings()
    ... )
    >>> panel.modes_row.value.text()
    '2 of 7'
    """

    cfg: settings.KeySignatureSettings

    def __init__(
        self,
        cfg: settings.KeySignatureSettings,
        *,
        prefix: str = "keySignatures",
        keys_title: str = "Key signatures",
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : KeySignatureSettings
            The settings to edit.
        prefix : str, default "keySignatures"
            What the settings are saved under. Keyword-only.
        keys_title : str, default "Key signatures"
            Title for the signature checklist when the exercise uses a
            single list. Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> KeySignatureSettingsPanel(
        ...     settings.KeySignatureSettings()
        ... ).stack.count()  # the menu and three pages
        4
        """
        super().__init__(parent)
        self.cfg = cfg
        self.prefix = prefix
        menu, mlay = self._build_menu()
        scales = isinstance(
            cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        )  # these have a signature for the staff and one for the scale
        self._add_clefs_row()
        self.modes_row = MenuRow("Scales")
        self.keys_row = MenuRow("Scale Key" if scales else keys_title)
        self.staff_keys_row: MenuRow | None = (
            MenuRow("Staff Key") if scales else None
        )
        self.keys_diagram = KeyDiagram()
        if not scales:
            self.keys_row.attach(self.keys_diagram)
        self.staff_keys_diagram = KeyDiagram()
        if self.staff_keys_row is not None:
            self.staff_keys_row.attach(self.staff_keys_diagram)
        menu_rows = [self.clefs_row, self.modes_row]
        if self.staff_keys_row is not None:
            menu_rows.append(
                self.staff_keys_row,
            )  # the staff's key and the scale's are next to each other
        menu_rows.append(self.keys_row)
        if isinstance(cfg, settings.OrderOfKeysSettings):
            self.starts_row = MenuRow("Starting Accidentals")
            menu_rows.append(self.starts_row)
        if scales:
            self.motion_row = MenuRow("Motion")
            menu_rows.append(self.motion_row)
        if isinstance(cfg, settings.ScaleIdentificationSettings):
            self.buttons_row = MenuRow("Buttons")
            menu_rows.append(self.buttons_row)
            self.question_type_row = MenuRow("Question Type")
            menu_rows.append(self.question_type_row)
        for index, row in enumerate(menu_rows, 1):
            row.clicked.connect(lambda _=False, i=index: self._go(i))
            mlay.addWidget(row)
        self.steps_row: ToggleRow | None = (
            # only scale construction has steps to mark, and an octave
            # to start in
            None
        )
        self.octave_row: ToggleRow | None = None
        if isinstance(cfg, settings.ScaleConstructionSettings):
            octave_row = ToggleRow("Octave")
            octave_row.setToolTip(
                (
                    "Name the octave of the first note, such as G2 Major, "
                    "and require the scale to start there"
                ),
            )
            octave_row.setOn(cfg.octave)
            octave_row.switched.connect(self._octave_toggled)
            mlay.addWidget(octave_row)
            self.octave_row = octave_row
            steps_row = ToggleRow("Steps")
            steps_row.setToolTip(
                (
                    "Also mark the whole and half steps between the notes,"
                    " once they are placed"
                ),
            )
            steps_row.setOn(cfg.steps)
            steps_row.switched.connect(self._steps_toggled)
            mlay.addWidget(steps_row)
            self.steps_row = steps_row
        mlay.addStretch()

        # layer 2: the clefs the signature is drawn on
        clefs_page = self._clefs_page(CLEFS)

        # layer 2: the scales, so the key can be a major or minor key or
        # a mode
        self.modes = ChoiceChecklist(
            [("", [(m, settings.MODE_LABELS[m]) for m in settings.KEY_MODES])],
            selected=cfg.modes,
        )
        self.modes.changed.connect(self._modes_edited)
        modes_note = QLabel(
            "A mode has the key signature of a major key and starts from "
            "another note of it: D Dorian has "
            "the signature of C major.",
        )
        modes_note.setWordWrap(True)
        modes_note.setStyleSheet("color: gray;")
        modes_body = QWidget()
        mlay2 = QVBoxLayout(modes_body)
        mlay2.setContentsMargins(0, 0, 0, 0)
        mlay2.addWidget(self.modes)
        mlay2.addWidget(modes_note)
        modes_page = self._menu_page("Scales", body=modes_body)

        # layer 2: the key signatures asked
        if isinstance(
            cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        ):
            self.scale_keys = ScaleKeyPicker(
                major_keys=set(cfg.active_keys())
                if cfg.minor_keys is None
                else cfg.keys,
                minor_keys=set(cfg.active_keys())
                if cfg.minor_keys is None
                else cfg.minor_keys,
            )
            self.key_list = self.scale_keys.major_keys
            self.scale_keys.minor_keys.changed.connect(self._keys_edited)
        else:
            self.key_list = KeyChecklist(cfg.keys)
        self.key_list.changed.connect(self._keys_edited)
        pages = [menu, clefs_page, modes_page]
        self.staff_key_list: KeyChecklist | None = None
        if isinstance(
            cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        ):
            # layer 2: the signature drawn on the staff, which need not
            # be the scale's own
            staff_key_list = KeyChecklist(cfg.staff_keys)
            staff_key_list.changed.connect(self._staff_keys_edited)
            self.staff_key_list = staff_key_list
            staff_note = QLabel(
                "The key signature drawn at the start of the staff. It need"
                " not be the scale's: with two flats on the "
                "staff, a C major scale needs a natural on its B and E.",
            )
            staff_note.setWordWrap(True)
            staff_note.setStyleSheet("color: gray;")
            staff_body = QWidget()
            staff_lay = QVBoxLayout(staff_body)
            staff_lay.setContentsMargins(0, 0, 0, 0)
            staff_lay.addWidget(staff_key_list)
            staff_lay.addWidget(staff_note)
            pages.append(
                self._menu_page("Staff Key", body=staff_body),
            )
            pages.append(
                self._scrolling_page("Scale Key", body=self.scale_keys),
            )
            pages.append(
                self._menu_page(
                    "Motion",
                    body=direction_choices(cfg, edited=self._save_and_emit),
                ),
            )
        else:
            pages.append(
                self._menu_page(keys_title, body=self.key_list),
            )

        if isinstance(cfg, settings.OrderOfKeysSettings):
            self.starts_list = KeyChecklist(
                cfg.starting_accidentals,
                counts_only=True,
            )

            def save_starts() -> None:
                """
                Apply the counts checked in Starting Accidentals.

                Examples
                --------
                Checking two flats allows signatures to begin with two
                printed flats.
                """
                cfg.starting_accidentals = self.starts_list.selected()
                self._refresh_summaries()
                self._save_and_emit()

            self.starts_list.changed.connect(save_starts)
            pages.append(
                self._scrolling_page(
                    "Starting Accidentals",
                    body=self.starts_list,
                ),
            )

        if isinstance(cfg, settings.ScaleIdentificationSettings):
            pages.append(
                buttons_page(
                    cfg,
                    changed=self._save_and_emit,
                    back=lambda: self._go(0),
                ),
            )

            question_types = ChoiceChecklist(
                [("", [("key", "Key"), ("mode", "Mode")])],
                selected={"key", "mode"}
                if cfg.question_type == "combined"
                else {cfg.question_type},
            )

            def save_question_type() -> None:
                """
                Save the selected parts of the scale question.

                Examples
                --------
                Clear Key on the Question Type page to save Mode alone.
                """
                selected = question_types.selected()
                cfg.question_type = (
                    "combined"
                    if len(selected) == 2
                    else next(iter(selected), "combined")
                )
                self._save_and_emit()

            question_types.changed.connect(save_question_type)
            pages.append(
                self._menu_page("Question Type", body=question_types),
            )

        for page in pages:
            self.stack.addWidget(page)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: the clefs, how many scales and the
        keys.

        Examples
        --------
        >>> panel = KeySignatureSettingsPanel(
        ...     settings.KeySignatureSettings(
        ...         modes={"Dorian"}
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> panel.modes_row.value.text()
        '1 of 7'
        """
        cfg = self.cfg
        self.clef_pictures.set_clefs(cfg.active_clefs())
        if isinstance(cfg, settings.ScaleIdentificationSettings):
            self.buttons_row.value.setText(cfg.button_mode.title())
        modes = cfg.active_modes()
        self.modes_row.value.setText(
            f"{len(modes)} of {len(settings.KEY_MODES)}",
        )
        if isinstance(
            cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        ):
            self.scale_keys.update_summary(self.keys_row)
        else:
            show_keys(
                self.keys_row,
                diagram=self.keys_diagram,
                enabled=True,
                keys=set(cfg.active_keys()),
            )
        if isinstance(cfg, settings.OrderOfKeysSettings):
            allowed = cfg.available_starts()
            selected = cfg.starting_accidentals.intersection(allowed) or {0}
            cfg.starting_accidentals = selected
            for count, box in self.starts_list.boxes.items():
                box.blockSignals(True)
                box.setChecked(count in selected)
                box.blockSignals(False)
                box.setEnabled(count in allowed and selected != {count})
            summary = (
                self.starts_list.boxes[next(iter(selected))].text()
                if len(selected) == 1
                else f"{len(selected)} of 15"
            )
            self.starts_row.value.setText(summary)
        if self.staff_keys_row is not None and isinstance(
            cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        ):
            show_keys(
                self.staff_keys_row,
                diagram=self.staff_keys_diagram,
                enabled=True,
                keys=set(cfg.active_staff_keys()),
            )

    def _persist(self) -> None:
        """
        Save the key signature settings, under the exercise's own name.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = KeySignatureSettingsPanel(
        ...     settings.KeySignatureSettings(
        ...         clefs={"alto"}
        ...     )
        ... )
        >>> panel._persist()
        >>> str(store().value("keySignatures/clefs"))
        'alto'
        >>> store().setValue(
        ...     "keySignatures/clefs", "treble,bass"
        ... )
        """
        save_key_settings(self.cfg, prefix=self.prefix)

    def _modes_edited(self) -> None:
        """
        Take the checked scales into the settings, save them and say so.

        Examples
        --------
        >>> cfg = settings.KeySignatureSettings()
        >>> panel = KeySignatureSettingsPanel(cfg)
        >>> panel.modes.boxes["Dorian"].setChecked(True)
        >>> "Dorian" in cfg.modes
        True
        """
        self.cfg.modes = self.modes.selected()
        self._save_and_emit()

    def _staff_keys_edited(self) -> None:
        """
        Take the checked staff key signatures into the settings, save
        them and say so.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ScaleConstructionSettings()
        >>> panel = KeySignatureSettingsPanel(
        ...     cfg, prefix="doctestScales"
        ... )
        >>> # noinspection PyUnresolvedReferences
        >>> panel.staff_key_list.boxes[-2].setChecked(
        ...     True
        ... )
        >>> cfg.staff_keys == {0, -2}
        True
        >>> store().remove("doctestScales")
        """
        if (
            isinstance(
                self.cfg,
                (
                    settings.ScaleConstructionSettings,
                    settings.ScaleIdentificationSettings,
                ),
            )
            and self.staff_key_list is not None
        ):
            self.cfg.staff_keys = self.staff_key_list.selected()
            self._save_and_emit()

    def _octave_toggled(self, on: bool) -> None:
        """
        Switch naming the octave of the first note on or off, save it
        and say so.

        Parameters
        ----------
        on : bool
            Whether the scale has to start in the octave named.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ScaleConstructionSettings()
        >>> panel = KeySignatureSettingsPanel(
        ...     cfg, prefix="doctestScales"
        ... )
        >>> panel._octave_toggled(True)
        >>> cfg.octave
        True
        >>> store().remove("doctestScales")
        """
        if isinstance(self.cfg, settings.ScaleConstructionSettings):
            self.cfg.octave = on
            self._save_and_emit()

    def _steps_toggled(self, on: bool) -> None:
        """
        Switch marking the steps between the notes on or off, save it
        and say so.

        Parameters
        ----------
        on : bool
            Whether the steps are asked for.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ScaleConstructionSettings()
        >>> panel = KeySignatureSettingsPanel(
        ...     cfg, prefix="doctestScales"
        ... )
        >>> panel._steps_toggled(True)
        >>> cfg.steps
        True
        >>> store().remove("doctestScales")
        """
        if isinstance(self.cfg, settings.ScaleConstructionSettings):
            self.cfg.steps = on
            self._save_and_emit()

    def _keys_edited(self) -> None:
        """
        Take the checked key signatures into the settings, save them and
        say so.

        Examples
        --------
        >>> cfg = settings.KeySignatureSettings()
        >>> panel = KeySignatureSettingsPanel(cfg)
        >>> panel.key_list.boxes[2].setChecked(False)
        >>> 2 in cfg.keys
        False
        """
        self.cfg.keys = self.key_list.selected()
        if isinstance(
            self.cfg,
            (
                settings.ScaleConstructionSettings,
                settings.ScaleIdentificationSettings,
            ),
        ):
            self.cfg.minor_keys = self.scale_keys.minor_keys.selected()
        self._refresh_summaries()
        self._save_and_emit()
