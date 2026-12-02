"""Navigation, search, and tool controls above the workspace."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
)

from alto.ui.appearance import (
    icons,
    zoom,
)
from alto.ui.appearance.icons import set_svg_icon
from alto.ui.appearance.zoom import px
from alto.ui.glossary import GlossaryPage
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.records.database_page import DatabasePage
from alto.ui.records.stats_dialog import StatsPage
from alto.ui.shell.app_menu import AppMenuButton
from alto.ui.widgets import SegmentedControl, SidebarToggle

if TYPE_CHECKING:
    from alto.ui.main_window import MainWindow
    from alto.ui.shell.workspace_browser import WorkspaceBrowser
    from alto.ui.shell.workspace_navigation import WorkspaceNavigation


class TopBar(QGridLayout):
    """
    Arrange the window controls around the current activity title.

    Attributes
    ----------
    menu_button : AppMenuButton
        The application menu, at the left end of the top row.
    title_label : QLabel
        The current activity's title, centered in the top row.
    search_field : QLineEdit
        Filters tiles and navigation lists without leaving the current
        activity.

    Examples
    --------
    >>> from alto.ui.main_window import MainWindow
    >>> bar = MainWindow().top_bar
    >>> bar.title_label.text()
    'Alto - Music Theory'
    """

    database_requested = Signal()
    stats_requested = Signal()
    glossary_requested = Signal()
    pane_requested = Signal()
    tiles_requested = Signal()
    search_changed = Signal(str)
    shuffle_toggled = Signal(bool)
    shuffle_clicked = Signal()

    def __init__(
        self,
        *,
        window: MainWindow,
        mode_control: SegmentedControl,
        resume_button: QPushButton,
        category_filter: QToolButton,
        search_width: int,
    ) -> None:
        """
        Make the toolbar's own controls and lay them out with the
        controls the catalog owns.

        Parameters
        ----------
        window : MainWindow
            The window that handles menu commands and shortcuts.
            Keyword-only.
        mode_control : SegmentedControl
            The catalog's Exercises and Lessons switch. Keyword-only.
        resume_button : QPushButton
            The catalog's Back button, beside the search field.
            Keyword-only.
        category_filter : QToolButton
            The catalog's category filter, at the right end of the
            search row. Keyword-only.
        search_width : int
            The search row's width, in pixels, which follows the
            sidebar. Keyword-only.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> MainWindow().top_bar.stats_button.isHidden()
        True
        """
        super().__init__()
        # Navigation on the left, data tools on the right, with the
        # activity title centered.
        self.title_label = QLabel(window.APP_TITLE)
        self.title_label.setObjectName("activityTitle")
        buttons = QHBoxLayout()
        buttons.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        self.menu_button = menu = AppMenuButton()
        for action, command in (
            (menu.profile_action, window.open_profile_picker),
            (menu.settings_action, window.open_settings),
            (menu.import_action, window.import_backup),
            (menu.export_action, window.export_backup),
            (menu.plugins_action, window.open_plugins),
            (menu.exporter_action, window.open_anki_exporter),
            (menu.update_action, window.check_for_updates),
            (menu.about, window.show_about),
            (menu.restart, window.restart_app),
        ):
            action.triggered.connect(command)
        profile_name = window.session.profile_name
        menu.set_profile(profile_name)
        window.addActions(
            [menu.settings_action, menu.restart, menu.quit_action],
        )
        # noinspection DuplicatedCode
        buttons.addWidget(self.menu_button)
        self.view_button = QToolButton()
        self.view_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonIconOnly,
        )
        self.view_button.setIconSize(QSize(px(18), px(18)))
        self.view_button.setAutoRaise(True)
        self.pane_button = SidebarToggle(noun="navigation pane")
        self.pane_button.setObjectName("navigationPane")
        self.pane_button.setCheckable(True)
        self.pane_button.setIconSize(QSize(px(18), px(18)))
        self.pane_button.set_open(False)
        set_svg_icon(self.pane_button, icons.NAVIGATION_OPEN)
        self.search_field = QLineEdit()
        self.search_field.setObjectName("navigationSearch")
        self.search_field.setClearButtonEnabled(True)
        self.search_field.setMinimumWidth(0)
        self.search_field.setMinimumHeight(px(32))
        self.search_action = self.search_field.addAction(
            QIcon(),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        set_svg_icon(
            self.search_action,
            icons.SEARCH,
            role=QPalette.ColorRole.Text,
        )
        self.search_action.setText("Search")
        self.search_action.triggered.connect(
            lambda: self.search_field.setFocus(),
        )
        self.view_button.setObjectName("navigationView")
        self.view_button.setMinimumHeight(px(32))
        self.search_row = QFrame()
        self.search_row.setObjectName("navigationSearchGroup")
        self.search_row.setProperty("focusWithin", False)
        self.search_row.setFixedWidth(
            search_width,
        )
        self.navigation_group = QFrame()
        self.navigation_group.setObjectName("navigationGroup")
        mode_control.setStyleSheet("""
            QFrame#segments { background: transparent; border: none; }
            QFrame#segments QPushButton,
            QFrame#segments QPushButton:hover,
            QFrame#segments QPushButton:pressed,
            QFrame#segments QPushButton:checked,
            QFrame#segments QPushButton:focus {
                background: transparent; border: none; outline: none;
            }
            QFrame#segments QPushButton:checked { color: palette(highlight); }
        """)
        for name, button in zip(
            ("navigationExercises", "navigationLessons"),
            mode_control.buttons,
            strict=True,
        ):
            button.setObjectName(name)
            button.setMinimumHeight(px(32))
        section_layout = mode_control.layout()
        assert section_layout is not None
        section_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        section_layout.setSpacing(2)
        navigation_row = QHBoxLayout(self.navigation_group)
        navigation_row.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        navigation_row.setSpacing(10)
        navigation_row.addWidget(mode_control)
        navigation_row.addWidget(self.pane_button)
        self.navigation_divider = QFrame()
        self.navigation_divider.setObjectName("navigationDivider")
        self.navigation_divider.setFixedSize(px(1), px(22))
        navigation_row.addWidget(
            self.navigation_divider,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        navigation_row.addWidget(self.view_button)
        buttons.addWidget(self.navigation_group)
        search_row = QHBoxLayout(self.search_row)
        search_row.setContentsMargins(
            1,
            1,
            1,
            1,
        )
        search_row.setSpacing(0)
        search_row.addWidget(self.search_field, 1)
        tools = QHBoxLayout()
        tools.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        self.zoom_indicator = QLabel(f"{zoom.percent()}%")
        self.zoom_indicator.setAccessibleName("Zoom level")
        tools.addWidget(self.zoom_indicator)
        self.glossary_button = QToolButton()
        self.glossary_button.setIconSize(QSize(px(22), px(22)))
        self.glossary_button.setAutoRaise(True)
        self.glossary_button.setCheckable(True)
        self.glossary_button.setStyleSheet(
            "QToolButton:checked { background: transparent; }",
        )
        self.glossary_button.setToolTip("Glossary")
        self.glossary_button.setAccessibleName("Glossary")
        tools.addWidget(self.glossary_button)
        self.stats_button = (
            QToolButton()
        )  # data tools stay separate from navigation
        set_svg_icon(self.stats_button, icons.CHART)
        self.stats_button.setIconSize(QSize(px(22), px(22)))
        self.stats_button.setAutoRaise(True)
        self.stats_button.setCheckable(True)
        self.stats_button.setStyleSheet(
            "QToolButton:checked { background: transparent; }",
        )
        self.stats_button.setToolTip("Statistics")
        self.stats_button.setAccessibleName("Statistics")
        if profile_name is None:
            self.stats_button.hide()
        tools.addWidget(self.stats_button)
        self.database_button = QToolButton()
        set_svg_icon(self.database_button, icons.DATABASE)
        self.database_button.setIconSize(QSize(px(22), px(22)))
        self.database_button.setAutoRaise(True)
        self.database_button.setCheckable(True)
        self.database_button.setStyleSheet(
            "QToolButton:checked { background: transparent; }",
        )
        self.database_button.setToolTip("Browse the database")
        self.database_button.setAccessibleName("Browse the database")
        if profile_name is None:
            self.database_button.hide()
        tools.addWidget(self.database_button)
        self.addLayout(
            buttons,
            0,
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        self.addWidget(
            self.title_label,
            0,
            1,
            Qt.AlignmentFlag.AlignCenter,
        )
        self.addLayout(
            tools,
            0,
            2,
            Qt.AlignmentFlag.AlignRight,
        )
        browser_row = QHBoxLayout()
        browser_row.addWidget(self.search_row)
        browser_row.addWidget(resume_button)
        browser_row.addStretch(1)
        self.shuffle_button = QToolButton()
        self.shuffle_button.setAutoRaise(True)
        self.shuffle_button.setCheckable(True)
        self.shuffle_button.setIconSize(category_filter.iconSize())
        self.shuffle_button.setMinimumSize(
            category_filter.minimumSize(),
        )
        self.shuffle_button.setAccessibleName("Shuffle exercises")
        browser_row.addWidget(self.shuffle_button)
        browser_row.addWidget(category_filter)
        self.addLayout(
            browser_row,
            1,
            0,
            1,
            3,
        )
        self.setColumnStretch(0, 1)
        self.setColumnStretch(2, 1)
        self.database_button.clicked.connect(self.database_requested)
        self.stats_button.clicked.connect(self.stats_requested)
        self.glossary_button.clicked.connect(self.glossary_requested)
        self.pane_button.clicked.connect(self.pane_requested)
        self.view_button.clicked.connect(self.tiles_requested)
        self.search_field.textChanged.connect(self.search_changed)
        self.shuffle_button.toggled.connect(self.shuffle_toggled)
        self.shuffle_button.clicked.connect(self.shuffle_clicked)
        self.search_field.installEventFilter(self)

    def eventFilter(  # noqa: PLR0917 (Qt supplies both positional arguments)
        self,
        watched: QObject,
        event: QEvent,
    ) -> bool:
        """
        Update the search outline when keyboard focus changes.

        Returns
        -------
        bool
            Whether the base layout consumes the event.
        """
        if watched is self.search_field and event.type() in (
            QEvent.Type.FocusIn,
            QEvent.Type.FocusOut,
        ):
            self.search_row.setProperty(
                "focusWithin",
                event.type() == QEvent.Type.FocusIn,
            )
            self.search_row.style().unpolish(self.search_row)
            self.search_row.style().polish(self.search_row)
            self.search_row.update()
        return super().eventFilter(watched, event)

    def update_sidebar(self, browser: WorkspaceBrowser) -> None:
        """Match the navigation controls to the visible list."""
        is_open = browser.splitter.sizes()[0] > 0
        self.pane_button.setChecked(is_open)
        self.pane_button.set_open(is_open)
        set_svg_icon(
            self.pane_button,
            icons.NAVIGATION_CLOSE if is_open else icons.NAVIGATION_OPEN,
            role=QPalette.ColorRole.Highlight
            if is_open
            else QPalette.ColorRole.WindowText,
        )
        self.search_row.setFixedWidth(browser.splitter.remembered_width)
        for index in range(browser.stack.count()):
            button = getattr(
                browser.stack.widget(index),
                "sidebar_button",
                None,
            )
            if isinstance(button, SidebarToggle):
                button.noun = (
                    "lesson list"
                    if browser.home.mode == "lessons"
                    else "exercise list"
                )
                button.set_open(is_open)

    def update_navigation(self, navigation: WorkspaceNavigation) -> None:
        """Show the current browser section, page, and return path."""
        home = navigation.home
        home.mode_control.set_compact(True)
        home.mode_control.set_current(
            1 if home.mode == "lessons" else 0,
        )
        for index, (button, icon) in enumerate(
            zip(
                home.mode_control.buttons,
                (icons.EXERCISES, icons.LESSONS),
                strict=True,
            ),
        ):
            color = (
                QPalette.ColorRole.Highlight
                if index == home.mode_control.current()
                else QPalette.ColorRole.WindowText
            )
            set_svg_icon(button, icon, role=color, size=18)
        section = "lessons" if home.mode == "lessons" else "exercises"
        self.search_field.setPlaceholderText(f"Search {section}…")
        self.search_field.setAccessibleName(f"Search {section}")
        self.view_button.setText("")
        self.view_button.setAccessibleName("Tiles")
        self.view_button.setToolTip("Return to tiles")
        set_svg_icon(
            self.view_button,
            icons.TILES,
            role=QPalette.ColorRole.Highlight
            if not navigation.pane_view
            else QPalette.ColorRole.WindowText,
        )
        for button, icon, page_type in (
            (self.stats_button, icons.CHART, StatsPage),
            (self.glossary_button, icons.GLOSSARY, GlossaryPage),
            (self.database_button, icons.DATABASE, DatabasePage),
        ):
            active = isinstance(navigation.overlay, page_type)
            button.setChecked(active)
            set_svg_icon(
                button,
                icon,
                role=QPalette.ColorRole.Highlight
                if active
                else QPalette.ColorRole.WindowText,
            )
        current = navigation.stack.currentWidget()
        home.set_filter_available(
            current in (home, navigation.browser.empty_page)
            or isinstance(current, ExercisePage),
        )
        show_back = (
            current is home and navigation.active_page is not None
        ) or isinstance(
            navigation.overlay,
            (StatsPage, DatabasePage, GlossaryPage),
        )
        home.resume_button.setVisible(show_back)
        if show_back:
            home.resume_button.setText("←  Back")
            home.resume_button.setAccessibleName("Back")
            home.resume_button.setToolTip("Back to the previous page")
