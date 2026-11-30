"""
The settings panel for Clef Basics: the kind of question and the
clefs asked about.

`settings_panel_for` in `settings_panel` builds it for the exercise.

Examples
--------
>>> from alto import settings
>>> panel = ClefBasicsSettingsPanel(settings.clef_basics)
>>> panel.stack.count() > 1
True
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from alto import settings
from alto.ui.practice.settings.exercise_settings import save_clef_basics
from alto.ui.practice.settings.settings_menu import (
    ClefsPanel,
    MenuRow,
)


class ClefBasicsSettingsPanel(ClefsPanel):
    """
    The settings of the clef basics exercise: a menu with two pages,
    Question Type and Clefs.

    Question Type chooses between Clef Construction (put a named clef on
    a blank staff) and Clef Identification (name the clef on
    a staff). Clefs lists the clefs in the same groups as the other
    exercises, with the French violin and subbass clefs, which
    only this exercise has, at the bottom. Edits are live: each changes
    the settings, saves them and emits `changed`.

    Attributes
    ----------
    cfg : ClefBasicsSettings
        The settings being edited.
    stack : SlideStack
        The menu and its two pages.
    types : dict of str to QRadioButton
        The choice of question, by key of `CLEF_QUESTION_TYPES`.
    boxes : dict of str to QCheckBox
        The checkbox of each clef.

    Examples
    --------
    >>> panel = ClefBasicsSettingsPanel(
    ...     settings.ClefBasicsSettings()
    ... )
    >>> panel.stack.count()  # the menu and two pages
    3
    """

    cfg: settings.ClefBasicsSettings

    def __init__(
        self,
        cfg: settings.ClefBasicsSettings,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the panel for a set of settings.

        Parameters
        ----------
        cfg : ClefBasicsSettings
            The settings to edit.
        parent : QWidget or None, default None
            The widget that owns the panel. Keyword-only.

        Examples
        --------
        >>> panel = ClefBasicsSettingsPanel(
        ...     settings.ClefBasicsSettings(
        ...         clefs={"subbass"}
        ...     )
        ... )
        >>> (
        ...     panel.boxes["subbass"].isChecked(),
        ...     list(panel.boxes)[-2:],
        ... )
        (True, ['french', 'subbass'])
        """
        super().__init__(parent)
        self.cfg = cfg
        menu, mlay = self._build_menu()
        self.type_row = MenuRow("Question Type")
        self.type_row.clicked.connect(lambda _=False: self._go(1))
        mlay.addWidget(self.type_row)
        self._add_clefs_row(page=2)
        mlay.addWidget(self.clefs_row)
        mlay.addStretch()
        self.types: dict[str, QRadioButton] = {}
        type_body = QWidget()
        type_lay = QVBoxLayout(type_body)
        type_lay.setContentsMargins(0, 0, 0, 0)
        type_group = QButtonGroup(self)
        for key, label in settings.CLEF_QUESTION_TYPES.items():
            radio = QRadioButton(label)
            radio.setChecked(key == cfg.active_type())
            radio.toggled.connect(
                lambda on, chosen=key: self._type_chosen(chosen, on=on),
            )
            type_group.addButton(radio)
            type_lay.addWidget(radio)
            self.types[key] = radio
        type_page = self._menu_page("Question Type", body=type_body)
        clefs_page = self._clefs_page(settings.CLEF_BASICS_CLEFS)
        self._add_pages(menu, type_page, clefs_page)
        self._refresh_summaries()

    def _refresh_summaries(self) -> None:
        """
        Show the kind of question and the clefs that are asked for in
        the menu's rows.

        Examples
        --------
        >>> panel = ClefBasicsSettingsPanel(
        ...     settings.ClefBasicsSettings(
        ...         clefs={"alto"}
        ...     )
        ... )
        >>> (
        ...     panel.clef_pictures.clefs,
        ...     panel.type_row.value.text(),
        ... )
        (['alto'], 'Construction')
        """
        self.clef_pictures.set_clefs(self.cfg.active_clefs())
        self.type_row.value.setText(
            settings.CLEF_QUESTION_TYPES[self.cfg.active_type()].removeprefix(
                "Clef ",
            ),
        )

    def _type_chosen(self, key: str, *, on: bool) -> None:
        """
        Take the kind of question chosen into the settings, save it and
        say so.

        Parameters
        ----------
        key : str
            A key of `CLEF_QUESTION_TYPES`.
        on : bool
            Whether its button was just switched on; the one switched
            off is ignored.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> cfg = settings.ClefBasicsSettings()
        >>> panel = ClefBasicsSettingsPanel(cfg)
        >>> panel.types["identification"].setChecked(
        ...     True
        ... )
        >>> (
        ...     cfg.question_type,
        ...     str(store().value("clefBasics/type")),
        ... )
        ('identification', 'identification')
        >>> store().remove("clefBasics")
        """
        if not on:
            return
        self.cfg.question_type = key
        self._save_and_emit()

    def _persist(self) -> None:
        """
        Save the clef basics settings.

        Examples
        --------
        >>> from alto.ui.store import store
        >>> panel = ClefBasicsSettingsPanel(
        ...     settings.ClefBasicsSettings(
        ...         clefs={"alto"}
        ...     )
        ... )
        >>> panel._persist()
        >>> str(store().value("clefBasics/clefs"))
        'alto'
        >>> store().remove("clefBasics")
        """
        save_clef_basics(self.cfg)
