"""
The settings panel for Note Construction: clefs, the key
signature drawn on the staff, the kind of question, and the octave.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = NoteConstructionSettingsPanel(settings.construction)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.ui.practice.settings.exercise_settings import save_construction
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ClefsPanel,
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    ScaleKeyPicker,
    ToggleRow,
    guard_last,
    scrolling,
)


class NoteConstructionSettingsPanel(ClefsPanel):
    """
    The settings of the note construction exercise: a menu with a page
    for the staff and one for the keys.

    The menu has Clefs, Staff Key, Question Type, and Octave. Edits are
    live: each changes the settings, saves them and
    emits `changed`.

    Attributes
    ----------
    cfg : ConstructionSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages.
    boxes : dict of str to QCheckBox
        The clef checkboxes, including the grand staff.
    key_tabs : QTabWidget
        The key signature sub-page.

    Examples
    --------
    >>> panel = NoteConstructionSettingsPanel(
    ...     settings.ConstructionSettings()
    ... )
    >>> sorted(panel.boxes)[:3]
    ['alto', 'baritone', 'bass']
    """

    cfg: settings.ConstructionSettings

    def __init__(
        self,
        cfg: settings.ConstructionSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : ConstructionSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... ).stack.count()
        4
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self._add_clefs_row(page=1)
        self.staff_key_row = MenuRow("Staff Key")
        self.staff_key_row.clicked.connect(lambda: self._go(3))
        self.staff_keys_diagram = KeyDiagram()
        self.staff_key_row.attach(self.staff_keys_diagram)
        self.keys_row = MenuRow("Question Type")
        self.keys_row.setToolTip("Choose note name or scale key questions")
        self.keys_row.clicked.connect(lambda: self._go(2))
        self.octave_row = ToggleRow("Octave")
        self.octave_row.setToolTip("Show and require a specific octave")
        self.octave_row.setOn(cfg.octave)
        self.octave_row.switched.connect(self._octave_toggled)
        for row in (
            self.clefs_row,
            self.staff_key_row,
            self.keys_row,
            self.octave_row,
        ):
            mlay.addWidget(row)
        mlay.addStretch()

        # layer 2: clefs
        clefs_page = self._clefs_page(settings.RANGE_KEYS)

        # layer 2: key signatures
        if not cfg.key_signature:
            cfg.key_signature = True
            cfg.keys = {0}
            cfg.minor_keys = {0}
        self.key_tabs = ScaleKeyPicker(
            major_keys=cfg.keys if cfg.major else set(),
            minor_keys=(cfg.minor_keys or cfg.keys) if cfg.minor else set(),
        )
        self.major_keys = self.key_tabs.major_keys
        self.minor_keys = self.key_tabs.minor_keys
        self.minor_keys.changed.connect(self._keys_edited)
        self.major_keys.changed.connect(self._keys_edited)
        question_body = QWidget()
        question_layout = QVBoxLayout(question_body)
        question_layout.setContentsMargins(0, 0, 0, 0)
        notes_only = QRadioButton("Notes Only")
        self.scale_key_choice = QRadioButton("Scale and Degree")
        question_layout.addWidget(notes_only)
        question_layout.addWidget(self.scale_key_choice)
        notes_only.setChecked(cfg.question_type == "notes")
        self.scale_key_choice.setChecked(cfg.question_type == "scale")
        scale_options = QWidget()
        scale_layout = QVBoxLayout(scale_options)
        scale_layout.setContentsMargins(0, 0, 0, 0)
        scale_layout.addWidget(QLabel("Keys"))
        scale_layout.addWidget(self.key_tabs)
        self.degree_choices = ChoiceChecklist(
            [("Degrees", [(degree, f"{degree}̂") for degree in range(1, 8)])],
            selected=cfg.degrees,
        )
        for degree, box in self.degree_choices.boxes.items():
            box.setAccessibleName(f"Degree {degree}")
        self.degree_choices.changed.connect(self._degrees_edited)
        scale_layout.addWidget(self.degree_choices)
        scale_layout.addStretch()
        self.scale_key_scroll = scrolling(scale_options)
        question_layout.addWidget(self.scale_key_scroll, 1)
        self.scale_key_scroll.setVisible(self.scale_key_choice.isChecked())
        question_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scale_key_choice.toggled.connect(self._question_type_changed)
        keys_page = self._menu_page(
            "Question Type",
            body=question_body,
            fill=True,
        )

        self.staff_keys = KeyChecklist(cfg.staff_keys or {0})
        self.staff_keys.changed.connect(self._staff_keys_edited)
        staff_page = self._scrolling_page("Staff Key", body=self.staff_keys)

        self._add_pages(menu, clefs_page, keys_page, staff_page)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's clef and key signature summaries from the
        settings.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings(
        ...         clefs={"bass"}
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> panel.clef_pictures.toolTip()
        'Bass'
        """
        self.clef_pictures.set_clefs(self.cfg.active_clefs())
        self._show_keys()

    def _persist(self) -> None:
        """
        Save the note construction settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings(
        ...         clefs={"alto"}
        ...     )
        ... )
        >>> panel._persist()
        >>> str(store().value("construction/clefs"))
        'alto'
        >>> store().remove("construction")
        """
        save_construction(self.cfg)

    def _degrees_edited(self) -> None:
        """
        Save the scale degrees selected for questions.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... )
        >>> panel._degrees_edited()
        """
        self.cfg.degrees = self.degree_choices.selected()
        self._save_and_emit()

    def _question_type_changed(self, scale_key: bool) -> None:
        """
        Save the question type and show the scale key lists when
        relevant.

        Parameters
        ----------
        scale_key : bool
            Whether to ask for a scale degree.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... )
        >>> panel._question_type_changed(False)
        >>> panel.cfg.question_type
        'notes'
        """
        self.cfg.question_type = "scale" if scale_key else "notes"
        self.scale_key_scroll.setVisible(scale_key)
        self._show_keys()
        self._save_and_emit()

    def _octave_toggled(self, on: bool) -> None:
        """
        Save whether questions require a specific octave.

        Parameters
        ----------
        on : bool
            Whether to require the specified octave.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... )
        >>> panel._octave_toggled(False)
        >>> panel.cfg.octave
        False
        """
        self.cfg.octave = on
        self._save_and_emit()

    def _staff_keys_edited(self) -> None:
        """
        Save the signatures selected for the staff.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... )
        >>> panel._staff_keys_edited()
        """
        self.cfg.staff_keys = self.staff_keys.selected()
        self.staff_keys_diagram.set_keys(self.cfg.staff_keys)
        self._save_and_emit()

    def _show_keys(self) -> None:
        """
        Update the menu's key signature summary.

        Examples
        --------
        >>> panel = NoteConstructionSettingsPanel(
        ...     settings.ConstructionSettings()
        ... )
        >>> panel._show_keys()
        >>> panel.keys_row.value.text()
        'Scale and Degree'
        """
        self.staff_keys_diagram.set_keys(self.cfg.staff_keys or {0})
        guard_last(
            [*self.major_keys.boxes.values(), *self.minor_keys.boxes.values()],
        )
        self.keys_row.value.setText(
            "Notes Only"
            if self.cfg.question_type == "notes"
            else "Scale and Degree",
        )

    def _keys_edited(self) -> None:
        """
        Take the key signature page into the settings, save it and say
        so.

        Examples
        --------
        >>> cfg = settings.ConstructionSettings()
        >>> panel = NoteConstructionSettingsPanel(cfg)
        >>> panel.major_keys.boxes[1].setChecked(True)
        >>> cfg.key_signature
        True
        """
        major_keys = self.major_keys.selected()
        minor_keys = self.minor_keys.selected()
        self.cfg.major = bool(major_keys)
        self.cfg.minor = bool(minor_keys)
        if major_keys:
            self.cfg.keys = major_keys
        if minor_keys:
            self.cfg.minor_keys = minor_keys
        self._show_keys()
        self._save_and_emit()
