"""Navigation, search, and tool controls above the workspace."""

from PySide6.QtCore import QSize, Qt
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

from alto.ui import icons, zoom
from alto.ui.icons import set_svg_icon
from alto.ui.widgets import SegmentedControl, SidebarToggle
from alto.ui.zoom import px


class TopBar(QGridLayout):
    """Arrange the window controls around the current activity title."""

    def __init__(
        self,
        *,
        title: str,
        menu_button: QToolButton,
        mode_control: SegmentedControl,
        resume_button: QPushButton,
        category_filter: QToolButton,
        search_width: int,
        has_profile: bool,
    ) -> None:
        """Lay out the shared browser controls and window actions."""
        super().__init__()
        # Navigation on the left, data tools on the right, with the
        # activity title centered.
        self.title_label = QLabel(title)
        self.title_label.setObjectName("activityTitle")
        buttons = QHBoxLayout()
        buttons.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        # noinspection DuplicatedCode
        buttons.addWidget(menu_button)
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
        if not has_profile:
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
        if not has_profile:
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
