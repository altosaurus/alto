"""
The settings panel for Notation Identification: the kind of
question and the notation terms asked about.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> panel = NotationSettingsPanel()
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.notation_terms import CATALOG
from alto.ui.practice.settings.exercise_settings import saved_notation_terms
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ExerciseSettingsPanel,
    MenuRow,
    ToggleRow,
    scrolling,
    subpage,
)
from alto.ui.store import store
from alto.ui.widgets.dropdown import FieldComboBox


class NotationSettingsPanel(ExerciseSettingsPanel):
    """
    Choose the question type and the notation terms to practice.

    Examples
    --------
    >>> "Trill" in NotationSettingsPanel().terms.boxes
    True
    """

    def __init__(self) -> None:
        """
        Build the settings menu and its Question Type and Terms pages.

        Examples
        --------
        >>> len(
        ...     NotationSettingsPanel().terms.boxes
        ... ) == len(settings.NOTATION_TERMS)
        True
        """
        super().__init__()
        menu, menu_layout = self._build_menu()
        self.type_row = MenuRow("Question Type")
        self.type_row.clicked.connect(lambda: self.stack.slide_to(1))
        menu_layout.addWidget(self.type_row)
        self.terms_row = MenuRow("Terms")
        self.terms_row.clicked.connect(lambda: self.stack.slide_to(2))
        menu_layout.addWidget(self.terms_row)
        menu_layout.addStretch()
        self.stack.addWidget(menu)

        question_types = QWidget()
        type_layout = QVBoxLayout(question_types)
        type_layout.setContentsMargins(0, 0, 0, 0)
        self.types: dict[str, QRadioButton] = {}
        for key, label in settings.NOTATION_QUESTION_TYPES.items():
            radio = QRadioButton(label)
            type_layout.addWidget(radio)
            radio.setChecked(key == settings.notation.question_type)
            radio.toggled.connect(lambda checked: checked and self._save())
            self.types[key] = radio
        self.stack.addWidget(
            subpage(
                "Question Type",
                body=question_types,
                back=lambda: self.stack.slide_to(0),
            ),
        )

        terms_body = QWidget()
        terms_layout = QVBoxLayout(terms_body)
        terms_layout.setContentsMargins(0, 0, 0, 0)
        self.select_none = ToggleRow("Select none")
        self.select_none.switched.connect(
            lambda on: self._set_terms(
                set() if on else saved_notation_terms(),
            ),
        )
        terms_layout.addWidget(self.select_none)
        self.group_picker = FieldComboBox()
        self.group_picker.setAccessibleName("Notation term group")
        self.group_picker.setPlaceholderText("Select a group…")
        self.group_picker.addItems(["All terms", *CATALOG])
        self.group_picker.setCurrentIndex(-1)
        terms_layout.addWidget(self.group_picker)
        self.terms = ChoiceChecklist(
            [
                (group, [(term, term) for term in terms])
                for group, terms in CATALOG.items()
            ],
            selected=settings.notation.terms,
            allow_empty=True,
        )
        terms_layout.addWidget(scrolling(self.terms), 1)
        self.stack.addWidget(
            subpage(
                "Terms",
                body=terms_body,
                back=lambda: self.stack.slide_to(0),
                fill=True,
            ),
        )
        self.terms.changed.connect(self._save)
        self.group_picker.textActivated.connect(self._select_group)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Show the selected question type and term count on the settings
        menu.

        Examples
        --------
        >>> row = NotationSettingsPanel().type_row
        >>> label = settings.NOTATION_QUESTION_TYPES
        >>> row.value.text() == label[settings.notation.question_type]
        True
        """
        self.type_row.value.setText(
            settings.NOTATION_QUESTION_TYPES[settings.notation.question_type],
        )
        count = len(settings.notation.terms)
        self.select_none.setOn(count == 0)
        summary = (
            "All"
            if count == len(settings.NOTATION_TERMS)
            else f"{count} selected"
        )
        self.terms_row.value.setText(summary if count else "None")

    def _select_group(self, group: str) -> None:
        """
        Select all terms or only the terms of one group and apply the
        edit once.

        Parameters
        ----------
        group : str
            The group chosen in the picker.

        Examples
        --------
        >>> "Ornaments" in CATALOG
        True
        """
        selected = (
            settings.NOTATION_TERMS if group == "All terms" else CATALOG[group]
        )
        self.group_picker.setCurrentIndex(-1)
        self._set_terms(set(selected))

    def _set_terms(self, selected: set[str]) -> None:
        """
        Apply a bulk edit and request one new question.

        Parameters
        ----------
        selected : set of str
            The terms to check.

        Examples
        --------
        Select none clears every box in one edit.
        """
        for term, box in self.terms.boxes.items():
            box.blockSignals(True)
            box.setChecked(term in selected)
            box.blockSignals(False)
        self._save()

    def _save(self) -> None:
        """
        Save the question type and checked terms, then request a
        matching question.

        Examples
        --------
        >>> callable(NotationSettingsPanel()._save)
        True
        """
        settings.notation.question_type = next(
            key for key, radio in self.types.items() if radio.isChecked()
        )
        store().setValue(
            "notationIdentification/questionType",
            settings.notation.question_type,
        )
        selected = self.terms.selected()
        if remembered := selected or settings.notation.terms:
            store().setValue(
                "notationIdentification/terms",
                ",".join(sorted(remembered)),
            )
        store().setValue(
            "notationIdentification/selectNone",
            "false" if selected else "true",
        )
        settings.notation.terms = selected
        self._refresh_summaries()
        self.changed.emit()
