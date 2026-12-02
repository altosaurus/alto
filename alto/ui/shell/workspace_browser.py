"""The tile catalog, navigation lists, and scrollable activity stack."""

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QStackedWidget,
    QWidget,
)

from alto.exercises import REGISTRY
from alto.exercises.base import Exercise
from alto.learning import Learner
from alto.ui.appearance import icons
from alto.ui.appearance.zoom import px
from alto.ui.lessons.lesson_nav import (
    STEP_ROLE,
    LessonNav,
    section_item,
)
from alto.ui.shell.home import HomePage
from alto.ui.shell.sidebar import SidebarSplitter
from alto.ui.widgets import CurrentPageStack


class WorkspaceBrowser(QObject):
    """Own the catalog, navigation lists, and activity stack."""

    exercise_chosen = Signal(object)
    page_changed = Signal()
    sidebar_changed = Signal()

    def __init__(self, learner: Learner | None, *, palette: QPalette) -> None:
        """Build the tile, list, and page views for a window layout."""
        super().__init__()
        self.nav = QListWidget()
        self.nav.setObjectName("nav")  # styled in style.py
        self.nav.setIconSize(
            QSize(px(icons.ACTIVITY_ICON_SIZE), px(icons.ACTIVITY_ICON_SIZE)),
        )
        self.nav.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        # the lesson list, which takes the exercise list's place in
        # lesson mode
        self.lesson_nav = LessonNav()
        self.nav_stack = QStackedWidget()
        self.nav_stack.addWidget(self.nav)
        self.nav_stack.addWidget(self.lesson_nav)
        # sized by the page showing, so a tall exercise kept for later
        # does not stretch the tiles
        self.stack = CurrentPageStack()
        workspace = QWidget()
        workspace_layout = QHBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)
        activity_scroll = QScrollArea()
        activity_scroll.setFrameShape(QFrame.Shape.NoFrame)
        activity_scroll.setWidgetResizable(True)
        activity_scroll.setWidget(self.stack)
        self.stack.setAutoFillBackground(False)
        activity_scroll.viewport().setAutoFillBackground(False)
        workspace_layout.addWidget(activity_scroll, 1)
        self.home = HomePage(
            REGISTRY,
            learner=learner,
            filter_layout=workspace_layout,
        )
        self.stack.addWidget(self.home)
        self.empty_page = QLabel()
        self.empty_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_page.setWordWrap(True)
        self.empty_page.setAccessibleName("Select an activity")
        self.stack.addWidget(self.empty_page)
        self.update_empty_page()

        self.exercise_rows: dict[type[Exercise], QListWidgetItem] = {}
        seen: set[str] = set()
        drawings = []
        for card in self.home.cards:
            cls = card.exercise_class
            if cls.category not in seen:
                seen.add(cls.category)
                self.nav.addItem(
                    section_item(cls.category, palette=palette),
                )
            item = QListWidgetItem(cls.name)
            item.setData(Qt.ItemDataRole.UserRole, cls)
            item.setToolTip(cls.description)
            item.setSizeHint(QSize(0, px(38)))
            self.nav.addItem(item)
            self.exercise_rows[cls] = item
            drawings.append((card.icon_svg, item.setIcon))
        icons.set_item_icons(self.nav, drawings)
        widest_navigation = max(
            self.nav.sizeHintForColumn(0),
            self.lesson_nav.sizeHintForColumn(0),
        )
        self.default_width = max(
            px(SidebarSplitter.MIN_WIDTH),
            widest_navigation + 28,
        )
        self.splitter = SidebarSplitter(
            self.nav_stack,
            workspace=workspace,
            default_width=self.default_width,
        )
        self.setParent(self.splitter)
        self.home.exercise_chosen.connect(self.exercise_chosen)
        self.nav.itemClicked.connect(
            lambda row: self.exercise_chosen.emit(
                row.data(Qt.ItemDataRole.UserRole),
            ),
        )
        self.splitter.layout_changed.connect(self.sidebar_changed)
        # the lists follow the catalog's filters and the page showing
        self.home.filters_changed.connect(self.filter_navigation)
        self.stack.currentChanged.connect(self.show_nav)
        self.stack.currentChanged.connect(self.home.page_changed)
        self.stack.currentChanged.connect(self.page_changed)

    def update_empty_page(self) -> None:
        """Match the empty prompt to the selected section."""
        noun = "a lesson" if self.home.mode == "lessons" else "an exercise"
        self.empty_page.setText(f"Select {noun} to begin.")

    def show_nav(self) -> None:
        """Show the selected list and apply the current filters."""
        lesson = self.home.mode == "lessons"
        nav = self.lesson_nav if lesson else self.nav
        self.nav_stack.setCurrentWidget(nav)
        self.filter_navigation()

    def filter_navigation(self) -> None:
        """Hide unmatched rows and their empty category headings."""
        for nav, cards, section in (
            (self.nav, self.home.cards, "exercises"),
            (self.lesson_nav, self.home.lesson_cards, "lessons"),
        ):
            matching = [
                card
                for card in cards
                if self.home.matches_filter(card, section=section)
            ]
            titles = {card.title for card in matching}
            headings = {card.category.upper() for card in matching}
            visible = False
            for index in range(nav.count()):
                item = nav.item(index)
                if not item.flags() & Qt.ItemFlag.ItemIsSelectable:
                    visible = item.text() in headings
                elif item.data(STEP_ROLE) is None:
                    visible = item.text() in titles
                item.setHidden(not visible)
