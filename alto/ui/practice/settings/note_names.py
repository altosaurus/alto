"""
The settings panel for Note Identification: clefs, range, staff and
scale keys, note values, answer type, accidentals, and octave.

`_note_naming_page` builds the page that chooses how notes are named,
which the keyboard panel shares.
`settings_panel_for` in `settings_panel` builds the panel for the
exercise.

Examples
--------
>>> from alto import settings
>>> panel = NoteNameSettingsPanel(settings.note_names)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QButtonGroup,
    QGroupBox,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.settings import (
    NAMINGS,
    NoteNameSettings,
)
from alto.theory.note_naming import DEGREE_NAMINGS
from alto.ui.appearance.zoom import px
from alto.ui.diagrams.pictures import (
    KeySignaturePicture,
    NamePicture,
    RangePictures,
    ValuePictures,
)
from alto.ui.notation.degree_text import degree_tooltip
from alto.ui.practice.settings.exercise_settings import save_note_names
from alto.ui.practice.settings.settings_menu import (
    ROW_PICTURE_WIDTH,
    KeyChecklist,
    KeyDiagram,
    MenuRow,
    NoteAnswerSettingsPanel,
    ScaleKeyPicker,
    ToggleRow,
    label_with_picture,
    scrolling,
    show_keys,
    subpage,
)


def _note_naming_page(
    cfg: NoteNameSettings | settings.KeyboardSettings,
    *,
    preview: NamePicture,
    changed: Callable[[], None],
    back: Callable[[], None],
) -> tuple[dict[str, QRadioButton], QWidget]:
    """
    Build the answer type or keyboard note naming submenu.

    Parameters
    ----------
    cfg : NoteNameSettings or KeyboardSettings
        Exercise whose naming preference is edited.
    preview : NamePicture
        Menu row illustration to update.
    changed : callable
        Saves the exercise settings and refreshes its question.
    back : callable
        Opens the exercise settings menu.

    Returns
    -------
    tuple
        Naming radio buttons and the submenu containing them.

    Examples
    --------
    Keyboard Note Identification can use letters while the staff uses
    scale degrees.
    """
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    degrees = QGroupBox("Scale degrees")
    degree_layout = QVBoxLayout(degrees)
    group = QButtonGroup(body)
    radios = {}

    def select(checked: bool, *, naming: str) -> None:
        """
        Apply the selected naming to this exercise.

        Parameters
        ----------
        checked : bool
            Whether this radio button is now checked.
        naming : str
            Naming system represented by the button.

        Examples
        --------
        Choosing Caret updates the preview to show numbered degrees.
        """
        if checked:
            if isinstance(cfg, NoteNameSettings):
                cfg.scale_answer = naming == "scale"
            if naming != "scale":
                cfg.naming = naming
                preview.set_naming(naming)
            changed()

    selected = (
        "scale"
        if isinstance(cfg, NoteNameSettings) and cfg.scale_answer
        else cfg.naming
    )
    for naming, label in NAMINGS.items():
        radio = radios[naming] = QRadioButton()
        label_with_picture(
            radio,
            picture=NamePicture(naming, scale=1.6),
            name=label,
        )
        radio.setText(label.split(" (")[0])
        radio.setToolTip(degree_tooltip(label))
        group.addButton(radio)
        radio.setChecked(naming == selected)
        radio.toggled.connect(
            lambda checked, n=naming: select(checked, naming=n),
        )
        target = degree_layout if naming in DEGREE_NAMINGS else layout
        target.addWidget(radio)
    if isinstance(cfg, NoteNameSettings):
        scale = radios["scale"] = QRadioButton("Scale")
        label_with_picture(scale, picture=KeySignaturePicture(2), name="Scale")
        scale.setToolTip(
            "Choose the key from the note and its scale degree",
        )
        group.addButton(scale)
        scale.setChecked(selected == "scale")
        scale.toggled.connect(lambda checked: select(checked, naming="scale"))
        layout.addWidget(scale)

    layout.addWidget(degrees)
    layout.addStretch()
    return radios, subpage(
        "Answer Type" if isinstance(cfg, NoteNameSettings) else "Note names",
        body=scrolling(body),
        back=back,
        fill=True,
    )


class NoteNameSettingsPanel(NoteAnswerSettingsPanel):
    """
    The settings of the note identification exercise: a menu leading to
    a page for each group of settings.

    The menu opens pages for Clefs, Range, Staff Key, Scale Key,
    Note values and Answer Type. Accidentals and Octave are switches.
    Each edit saves the settings and emits `changed`.

    Attributes
    ----------
    cfg : NoteNameSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages.
    boxes : dict of str to QCheckBox
        The clef checkboxes.
    key_boxes : dict of int to QCheckBox
        The key signature checkboxes.
    value_boxes : dict of str to QCheckBox
        The note value checkboxes.
    naming_radios : dict of str to QRadioButton
        The letters and solfège choices, plus caret and function
        notation in the Scale degrees group.
    octave_row : ToggleRow
        Whether the answer must include the written octave.
    range_editors : dict of str to RangeEditor
        The range editor of each clef in use, built when the Range page
        opens.

    Examples
    --------
    >>> panel = NoteNameSettingsPanel(
    ...     NoteNameSettings()
    ... )
    >>> panel.cfg.active_clefs()
    ['treble', 'bass']
    """

    def __init__(
        self,
        cfg: NoteNameSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : NoteNameSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = NoteNameSettingsPanel(
        ...     NoteNameSettings()
        ... )
        >>> panel.stack.count()  # the menu and six pages
        7
        """
        super().__init__(parent)
        self.cfg: NoteNameSettings = cfg
        menu, mlay = self._build_menu()
        self._add_clefs_row()
        self.range_row = MenuRow("Range", tall=True)
        self.keys_row, self.values_row, self.names_row = (
            MenuRow("Scale Key"),
            MenuRow("Note values"),
            MenuRow("Answer Type"),
        )
        self.staff_key_row = MenuRow("Staff Key")
        self.staff_key_row.setToolTip(
            "Signatures drawn at the start of the staff",
        )
        self.keys_row.setToolTip(
            "Keys used to choose notes and identify scale degrees",
        )
        self.staff_keys_diagram = KeyDiagram()
        self.staff_key_row.attach(self.staff_keys_diagram)
        self.range_pictures = RangePictures(max_width=px(ROW_PICTURE_WIDTH))
        self.range_row.attach(self.range_pictures)
        self.value_pictures = ValuePictures()
        self.values_row.attach(self.value_pictures)
        self.name_picture = NamePicture()
        self.names_row.attach(self.name_picture)
        for index, row in enumerate(
            (
                self.clefs_row,
                self.range_row,
                self.staff_key_row,
                self.keys_row,
                self.values_row,
                self.names_row,
            ),
            1,
        ):
            row.clicked.connect(lambda _=False, i=index: self._go(i))
            mlay.addWidget(row)
        self.accidentals_row = ToggleRow("Accidentals")
        self.accidentals_row.setToolTip(
            "Also ask notes with sharps, flats and naturals",
        )
        self.accidentals_row.setOn(cfg.accidentals)
        self.accidentals_row.switched.connect(self._accidentals_toggled)
        mlay.addWidget(self.accidentals_row)
        self.octave_row = ToggleRow("Octave")
        self.octave_row.setToolTip("Also ask which octave the note is in")
        self.octave_row.setOn(cfg.require_octave)
        self.octave_row.switched.connect(self._octave_toggled)
        mlay.addWidget(self.octave_row)
        mlay.addStretch()

        # layer 2: clefs
        clefs_page = self._clefs_page(settings.RANGE_KEYS)

        # layer 2: range
        range_page = self._range_page()

        # layer 2: key signatures, each drawn as it would be written
        # (flats on the left, sharps on the right)
        self.staff_keys = KeyChecklist(cfg.staff_keys or {0})
        self.staff_keys.changed.connect(self._staff_keys_edited)
        staff_page = self._scrolling_page("Staff Key", body=self.staff_keys)
        major, minor = cfg.key_selections()
        self.scale_keys = ScaleKeyPicker(major_keys=major, minor_keys=minor)
        self.scale_keys.major_keys.changed.connect(self._keys_edited)
        self.scale_keys.minor_keys.changed.connect(self._keys_edited)
        self.key_boxes = self.scale_keys.major_keys.boxes
        keys_page = self._scrolling_page("Scale Key", body=self.scale_keys)

        values_page = self._values_page("Note values")

        self.naming_radios, names_page = _note_naming_page(
            cfg,
            preview=self.name_picture,
            changed=self._answer_type_changed,
            back=lambda: self._go(0),
        )

        self._add_pages(
            menu,
            clefs_page,
            range_page,
            staff_page,
            keys_page,
            values_page,
            names_page,
        )
        self._refresh_summaries()

    def _answer_type_changed(self) -> None:
        """
        Show the controls and key selection for the new answer type.

        Examples
        --------
        Scale answers use their own key selection.
        """
        major, minor = self.cfg.key_selections()
        for checklist, selected in (
            (self.scale_keys.major_keys, major),
            (self.scale_keys.minor_keys, minor),
        ):
            for key, box in checklist.boxes.items():
                with QSignalBlocker(box):
                    box.setChecked(key in selected)
        self.scale_keys.setCurrentIndex(0 if major else 1)
        self._refresh_summaries()
        self._save_and_emit()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries (the clef, range, key, value and
        naming pictures) from the settings.

        Examples
        --------
        >>> panel = NoteNameSettingsPanel(
        ...     NoteNameSettings(
        ...         clefs={"bass", "tenor"}
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> panel.clef_pictures.toolTip()
        'Bass, Tenor'
        """
        super()._refresh_summaries()
        show_keys(
            self.staff_key_row,
            diagram=self.staff_keys_diagram,
            enabled=True,
            keys=self.cfg.staff_keys,
        )
        self.scale_keys.update_summary(self.keys_row)
        self.name_picture.set_naming(self.cfg.naming)
        self.name_picture.setVisible(not self.cfg.scale_answer)
        self.names_row.value.setText("Scale" if self.cfg.scale_answer else "")
        self.accidentals_row.setVisible(not self.cfg.scale_answer)
        self.octave_row.setVisible(not self.cfg.scale_answer)

    # key signatures / note values / note names pages

    def _persist(self) -> None:
        """
        Save the note identification settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = NoteNameSettingsPanel(
        ...     settings.note_names
        ... )
        >>> panel._persist()
        >>> store().contains("noteNames/clefs")
        True
        """
        save_note_names()

    def _staff_keys_edited(self) -> None:
        """
        Save the signatures that can appear beside the clef.

        Examples
        --------
        Checking two sharps adds that signature to the staff selection.
        """
        self.cfg.staff_keys = self.staff_keys.selected()
        self._save_and_emit()

    def _keys_edited(self) -> None:
        """
        Take the checked key signatures into the settings, save them and
        say so.

        Examples
        --------
        >>> panel = NoteNameSettingsPanel(
        ...     NoteNameSettings()
        ... )
        >>> panel.key_boxes[2].setChecked(True)
        >>> 2 in panel.cfg.key_signatures
        True
        """
        major = self.scale_keys.major_keys.selected()
        minor = self.scale_keys.minor_keys.selected()
        if self.cfg.scale_answer:
            self.cfg.scale_keys, self.cfg.scale_minor_keys = major, minor
        else:
            self.cfg.key_signatures, self.cfg.minor_keys = major, minor
        self.scale_keys.update_summary(self.keys_row)
        self._save_and_emit()
