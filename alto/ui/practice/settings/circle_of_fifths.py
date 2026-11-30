"""
The settings panel for the Circle of Fifths: the questions asked and
the color scheme.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = CircleSettingsPanel(settings.circle)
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
from alto.circle_schemes import (
    DEFAULT_SCHEME,
    CustomRecord,
)
from alto.ui.practice.settings.circle_colors import (
    SchemeEditor,
    SchemePage,
)
from alto.ui.practice.settings.exercise_settings import save_circle
from alto.ui.practice.settings.settings_menu import (
    ChoiceChecklist,
    ExerciseSettingsPanel,
    MenuRow,
    scrolling,
    subpage,
)


class CircleSettingsPanel(ExerciseSettingsPanel):
    """
    The settings of the circle of fifths exercise: which kinds of
    question to ask, and the colors of the circle.

    The menu has two rows. Questions opens a page of switches. Colors
    opens a page of color schemes to choose from, with a
    button to make one of your own, which opens an editor. Edits are
    live: each changes the settings and saves them. A new kind
    of question emits `changed`, and a new color scheme emits
    `restyled`, which keeps the question.

    Attributes
    ----------
    cfg : CircleSettings
        The settings being edited.
    stack : SlideStack
        The menu and its pages: the menu, the questions, the color
        schemes and the editor of a scheme.
    questions_row : MenuRow
        The menu row for the questions.
    colors_row : MenuRow
        The menu row for the colors; its value is the name of the chosen
        scheme.
    questions : ChoiceChecklist
        The kinds of question: relative major, relative minor and Roman
        numerals.
    schemes : SchemePage
        The color schemes.
    editor : SchemeEditor
        The editor of a scheme of your own.

    Examples
    --------
    >>> panel = CircleSettingsPanel(
    ...     settings.CircleSettings()
    ... )
    >>> (
    ...     panel.questions_row.value.text(),
    ...     panel.colors_row.value.text(),
    ... )
    ('3 of 3', 'Cyan to indigo')
    """

    def __init__(
        self,
        cfg: settings.CircleSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : CircleSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> CircleSettingsPanel(
        ...     settings.CircleSettings()
        ... # the menu, the questions, the colors and the editor
        ... ).stack.count()
        4
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self.questions_row = MenuRow("Questions")
        self.questions_row.clicked.connect(lambda: self._go(1))
        mlay.addWidget(self.questions_row)
        self.colors_row = MenuRow("Colors")
        self.colors_row.clicked.connect(lambda: self._go(2))
        mlay.addWidget(self.colors_row)
        mlay.addStretch()
        self.questions = ChoiceChecklist(
            [("", list(settings.CIRCLE_QUESTIONS.items()))],
            selected=cfg.questions,
        )
        self.questions.changed.connect(self._questions_edited)
        note = QLabel(
            "Relative major: a minor key is shown, and you name its major. "
            "Relative minor: the other way around. Roman "
            "numerals: a key is shown with its six chords lit, and you give"
            " the numeral of one. One of the checked kinds is "
            "asked at random.",
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")
        body = QWidget()
        blay = QVBoxLayout(body)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.addWidget(self.questions)
        blay.addWidget(note)
        self.schemes = SchemePage()
        self.schemes.chosen.connect(self._scheme_chosen)
        self.schemes.new.connect(self._new_scheme)
        self.schemes.edit_asked.connect(self._edit_scheme)
        self.editor = SchemeEditor()
        self.editor.saved.connect(self._scheme_saved)
        self.editor.deleted.connect(self._scheme_deleted)
        self.editor.canceled.connect(lambda: self._go(2))
        pages = (
            menu,
            self._menu_page("Questions", body=body),
            self._scrolling_page("Colors", body=self.schemes),
            subpage(
                "Your colors",
                body=scrolling(self.editor),
                back=lambda: self._go(2),
                fill=True,
            ),
        )
        for page in pages:
            self.stack.addWidget(page)
        self.schemes.load(current=cfg.scheme, customs=cfg.customs)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Update the menu's summaries: how many kinds of question are on,
        and the name of the color scheme.

        Examples
        --------
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings(
        ...         questions={"minor"},
        ...         scheme="midnight",
        ...     )
        ... )
        >>> panel._refresh_summaries()
        >>> (
        ...     panel.questions_row.value.text(),
        ...     panel.colors_row.value.text(),
        ... )
        ('1 of 3', 'Midnight')
        """
        self.questions_row.value.setText(
            f"{len(self.cfg.active_questions())}"
            " of "
            f"{len(settings.CIRCLE_QUESTIONS)}",
        )
        self.colors_row.value.setText(self.cfg.active_scheme().name)

    def _questions_edited(self) -> None:
        """
        Take the checked kinds of question into the settings, save them
        and say so.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel.questions.boxes["numeral"].setChecked(
        ...     False
        ... )
        >>> sorted(cfg.questions)
        ['major', 'minor']
        >>> store().remove("circle")
        """
        self.cfg.questions = self.questions.selected()
        save_circle(self.cfg)
        self.changed.emit()

    def _scheme_chosen(self, key: str) -> None:
        """
        Use a color scheme: take it into the settings, save it and say
        so.

        Parameters
        ----------
        key : str
            The key of the scheme that was clicked.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._scheme_chosen("ember")
        >>> (
        ...     cfg.scheme,
        ...     panel.schemes.thumbs[
        ...         "ember"
        ...     ].isChecked(),
        ...     panel.colors_row.value.text(),
        ... )
        ('ember', True, 'Ember')
        >>> store().remove("circle")
        """
        self.cfg.scheme = key
        save_circle(self.cfg)
        self.schemes.load(current=key, customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()

    def _new_scheme(self) -> None:
        """
        Open the editor on a new scheme of your own.

        Examples
        --------
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings()
        ... )
        >>> panel._new_scheme()
        >>> (
        ...     panel.editor.record()["id"],
        ...     panel.editor.delete_button.isHidden(),
        ... )
        ('custom-1', True)
        """
        self.editor.load(None, taken=self.cfg.customs)
        self._go(3)

    def _edit_scheme(self, key: str) -> None:
        """
        Open the editor on one of your schemes.

        Parameters
        ----------
        key : str
            Its key.

        Examples
        --------
        >>> from alto.circle_schemes import record_of
        >>> mine = record_of(
        ...     "custom-1",
        ...     name="Mine",
        ...     mode="single",
        ...     colors=["#2f6bd0"],
        ... )
        >>> panel = CircleSettingsPanel(
        ...     settings.CircleSettings(customs=[mine])
        ... )
        >>> panel._edit_scheme("custom-1")
        >>> (
        ...     panel.editor.name.text(),
        ...     panel.editor.delete_button.isHidden(),
        ... )
        ('Mine', False)
        """
        for record in self.cfg.customs:
            if record["id"] == key:
                self.editor.load(record, taken=self.cfg.customs)
                self._go(3)
                return

    def _scheme_saved(self, record: CustomRecord) -> None:
        """
        Keep a scheme of your own, use it, save it and go back to the
        list.

        Parameters
        ----------
        record : CustomRecord
            The scheme from the editor: a new one is added, one that has
            the same key is replaced.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.CircleSettings()
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._new_scheme()
        >>> panel._scheme_saved(panel.editor.record())
        >>> (
        ...     cfg.scheme,
        ...     [r["name"] for r in cfg.customs],
        ...     "custom-1" in panel.schemes.thumbs,
        ... )
        ('custom-1', ['My colors'], True)
        >>> store().remove("circle")
        """
        others = [
            existing
            for existing in self.cfg.customs
            if existing["id"] != record["id"]
        ]
        self.cfg.customs = sorted(
            [*others, record],
            key=lambda item: item["id"],
        )
        self.cfg.scheme = record["id"]
        save_circle(self.cfg)
        self.schemes.load(current=record["id"], customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()
        self.stack.setCurrentIndex(3)
        self._go(2)

    def _scheme_deleted(self, key: str) -> None:
        """
        Delete a scheme of your own; if it was the one in use, go back
        to the default.

        Parameters
        ----------
        key : str
            Its key.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> from alto.circle_schemes import record_of
        >>> mine = record_of(
        ...     "custom-1",
        ...     name="Mine",
        ...     mode="single",
        ...     colors=["#2f6bd0"],
        ... )
        >>> cfg = settings.CircleSettings(
        ...     customs=[mine], scheme="custom-1"
        ... )
        >>> panel = CircleSettingsPanel(cfg)
        >>> panel._scheme_deleted("custom-1")
        >>> cfg.customs, cfg.scheme
        ([], 'cyan-indigo')
        >>> store().remove("circle")
        """
        self.cfg.customs = [
            record for record in self.cfg.customs if record["id"] != key
        ]
        if self.cfg.scheme == key:
            self.cfg.scheme = DEFAULT_SCHEME
        save_circle(self.cfg)
        self.schemes.load(current=self.cfg.scheme, customs=self.cfg.customs)
        self._refresh_summaries()
        self.restyled.emit()
        self._go(2)
