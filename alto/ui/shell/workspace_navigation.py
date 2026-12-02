"""Activity navigation and return paths for workspace pages."""

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPropertyAnimation,
    Qt,
    Signal,
)
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from alto.exercises import REGISTRY
from alto.exercises.base import Exercise
from alto.learning import Learner
from alto.midi import MidiInput
from alto.ui import motion
from alto.ui.glossary import GlossaryPage
from alto.ui.lessons.lesson import LessonsPage
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.records.database_page import DatabasePage
from alto.ui.records.stats_dialog import StatsPage
from alto.ui.shell.exercise_shuffle import ExerciseShuffle
from alto.ui.shell.top_bar import TopBar
from alto.ui.shell.transitions import saved_transition
from alto.ui.shell.workspace_browser import WorkspaceBrowser


class WorkspaceNavigation(QObject):
    """Route workspace commands and retain pages for Back and Resume."""

    changed = Signal()
    shuffle_requested = Signal()

    def __init__(
        self,
        browser: WorkspaceBrowser,
        *,
        bar: TopBar,
        title: str,
        learner: Learner | None,
        midi_input: MidiInput | None,
    ) -> None:
        """Connect the catalog, lists, and toolbar for this layout."""
        super().__init__(browser.splitter)
        self.browser = browser
        self.bar = bar
        self.title = title
        self.learner = learner
        self._midi_input = midi_input
        self.home = browser.home
        self.stack = browser.stack
        self.overlay: (
            StatsPage | DatabasePage | GlossaryPage | LessonsPage | None
        ) = None
        self._overlay_return: tuple[QWidget | None, str] | None = None
        self.lesson_return: tuple[QWidget | None, str] | None = None
        self.exercise_page: ExercisePage | None = None
        self.lesson_page: LessonsPage | None = None
        self.active_page: ExercisePage | LessonsPage | None = None
        self.pane_view = False
        self.grid_return_sidebar: bool | None = None
        browser.lesson_nav.lesson_chosen.connect(self._lesson_picked)
        browser.lesson_nav.step_chosen.connect(self._step_picked)
        browser.exercise_chosen.connect(self.open_exercise)
        self.home.lesson_chosen.connect(self.open_lessons)
        self.home.resume_requested.connect(self._back_from_topbar)
        bar.database_requested.connect(self.open_database)
        bar.stats_requested.connect(self.open_stats)
        bar.glossary_requested.connect(self.open_glossary)
        bar.pane_requested.connect(self.toggle_navigation)
        bar.tiles_requested.connect(self._toggle_tiles_workspace)
        bar.search_changed.connect(self.home.set_search)
        self.home.mode_chosen.connect(self._mode_chosen)
        self.shuffle = ExerciseShuffle(self)
        self.changed.connect(self.refresh)
        browser.page_changed.connect(self._refresh_controls)
        browser.sidebar_changed.connect(self._update_sidebar)

    def refresh(self) -> None:
        """Sync the toolbar and sidebar with the installed workspace."""
        self._refresh_controls()
        self._update_sidebar()

    def _refresh_controls(self) -> None:
        """Refresh navigation and shuffle for the current page."""
        self.bar.update_navigation(self)
        self.shuffle.refresh()

    def _update_sidebar(self) -> None:
        """Match the sidebar buttons to the current splitter layout."""
        self.bar.update_sidebar(self.browser)

    def open_exercise(self, cls: type[Exercise] | None) -> None:
        """Select an exercise and reuse its page when possible."""
        if cls is None:
            return
        self.close_overlay()
        old = self.exercise_page
        view = (
            old
            if old is not None and type(old.controller.exercise) is cls
            else ExercisePage(
                cls(),
                learner=self.learner,
                midi_input=self._midi_input,
            )
        )
        if view is not old:
            view.shuffle_requested.connect(self.shuffle_requested)
            view.lesson_requested.connect(self.open_lessons)
            view.lesson_back_requested.connect(self._back_to_practice_lesson)
            self.stack.addWidget(view)
        if self.lesson_return is not None and self.lesson_return[0] is old:
            self.lesson_return = (view, cls.name)
        view.toolbar.lesson_back_button.hide()
        self.exercise_page = view
        self.active_page = view
        self.home.set_mode("exercises", animate=False)
        self.browser.nav.setCurrentItem(self.browser.exercise_rows[cls])
        self.show_workspace()
        self._drop(old)
        view.setFocus()

    def show_lessons(self) -> None:
        """Open the lesson catalog."""
        self.home.set_mode("lessons")
        self.show_home()

    def open_lessons(self, lesson: str) -> None:
        """
        Open a lesson in place of the current page, at the step it was
        left at, with the lesson list on the left.
        """
        self.close_overlay()
        if isinstance(self.overlay, LessonsPage):
            self.close_overlay()
        old = self.lesson_page
        page = (
            old
            if old is not None and old.view.lesson.key == lesson
            else LessonsPage(lesson)
        )
        if page is not old:
            page.practice_requested.connect(self._practice)
            page.back.connect(self._leave_lesson)
            page.stepped.connect(self.browser.lesson_nav.select_step)
            self.stack.addWidget(page)
        self.lesson_return = (
            self.stack.currentWidget(),
            self.bar.title_label.text(),
        )
        if self.exercise_page is not None:
            self.exercise_page.toolbar.lesson_back_button.hide()
        self.lesson_page = page
        self.active_page = page
        self.home.set_mode("lessons", animate=False)
        self.browser.lesson_nav.show_lesson(lesson)
        self.browser.lesson_nav.select_step(page.view.current)
        self.show_workspace()
        self._drop(old)

    def _leave_lesson(self) -> None:
        """
        Close the open lesson and show what was open before it, with the
        exercise list or without the list, as that page has.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.open_lessons("circle-of-fifths")
        >>> window.navigation._leave_lesson()
        >>> window.browser.stack.currentWidget() is window.browser.home
        True
        """
        self.close_overlay()
        page = self.stack.currentWidget()
        self.active_page = page if isinstance(page, ExercisePage) else None
        if page is self.home:
            self.show_home()
        elif isinstance(page, ExercisePage):
            self.home.set_mode("exercises", animate=False)
            self.show_workspace()
        else:
            self.show_workspace()

    def _lesson_picked(self, key: str) -> None:
        """
        Open the lesson whose row was clicked in the list, unless it is
        the one that is open.

        Parameters
        ----------
        key : str
            The lesson's key.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.open_lessons("circle-of-fifths")
        >>> window.navigation._lesson_picked(
        ...     "circle-of-fifths"
        ... )  # already open: nothing changes
        >>> window.close_overlay()
        """
        page = self.overlay
        if isinstance(page, LessonsPage) and page.view.lesson.key == key:
            return
        self.open_lessons(key)

    def _step_picked(self, number: int) -> None:
        """
        Go to the step whose row was clicked in the list.

        Parameters
        ----------
        number : int
            The step, from 0.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.open_lessons("circle-of-fifths")
        >>> window.navigation._step_picked(2)
        >>> selected = window.browser.lesson_nav.currentItem()
        >>> selected is window.browser.lesson_nav.step_items[2]
        True
        >>> window.close_overlay()
        """
        page = self.lesson_page
        if page is not None:
            self.active_page = page
            self.show_workspace()
            page.view.go(to=number)

    def _practice(self, name: str) -> None:
        """
        Leave the lessons and open the exercise that a lesson ends with.

        Parameters
        ----------
        name : str
            The exercise's class name.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.navigation._practice("CircleOfFifths")
        >>> window.top_bar.title_label.text()
        'Circle of Fifths'
        """
        from_lesson = isinstance(self.stack.currentWidget(), LessonsPage)
        cls = next(
            (
                candidate
                for candidate in REGISTRY
                if candidate.__name__ == name
            ),
            None,
        )
        if cls is not None:
            self.open_exercise(cls)
            if self.exercise_page is not None:
                self.exercise_page.toolbar.lesson_back_button.setVisible(
                    from_lesson,
                )

    def _back_to_practice_lesson(self) -> None:
        """
        Return from practice to the retained lesson and its current
        step.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.navigation._back_to_practice_lesson()
        >>> window.open_lessons("circle-of-fifths")
        >>> window.navigation._practice("CircleOfFifths")
        >>> window.navigation._back_to_practice_lesson()
        >>> window.top_bar.title_label.text()
        'The Circle of Fifths'
        """
        page = self.lesson_page
        if page is None:
            return
        if self.exercise_page is not None:
            self.exercise_page.toolbar.lesson_back_button.hide()
        self.active_page = page
        self.home.set_mode("lessons", animate=False)
        self.show_workspace()

    def _back_from_topbar(self) -> None:
        """
        Return from a data page or resume the current activity from the
        tiles.

        Examples
        --------
        >>> _back_from_topbar()  # doctest: +SKIP
        """
        if isinstance(self.overlay, (StatsPage, DatabasePage, GlossaryPage)):
            self.close_overlay()
        else:
            self.show_workspace()

    def _mode_chosen(self) -> None:
        """
        Switch the browser's section without replacing the current
        activity.

        Examples
        --------
        >>> from alto.exercises.library import NoteNames
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> browser = window.browser
        >>> window.open_exercise(NoteNames)
        >>> view = browser.stack.currentWidget()
        >>> browser.home.mode_control.buttons[1].click()
        >>> browser.stack.currentWidget() is view
        True
        >>> browser.nav_stack.currentWidget() is browser.lesson_nav
        True
        """
        if isinstance(self.overlay, (StatsPage, DatabasePage, GlossaryPage)):
            self.show_home()
            return
        self.browser.show_nav()
        self.changed.emit()
        self.browser.update_empty_page()
        if self.pane_view:
            self.browser.splitter.set_open(True, user=True)

    def toggle_navigation(self) -> None:
        """
        Open the workspace from tiles, or toggle its navigation pane
        without leaving the activity.
        """
        if self.pane_view:
            self.browser.splitter.toggle()
        else:
            self.show_workspace()
            self.browser.splitter.set_open(True, user=True)

    def show_workspace(self) -> None:
        """
        Show the retained activity, or the empty prompt before an
        activity begins.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> browser = window.browser
        >>> window.navigation.show_workspace()
        >>> browser.stack.currentWidget() is browser.empty_page
        True
        """
        if isinstance(self.overlay, (StatsPage, DatabasePage, GlossaryPage)):
            self.close_overlay()
        self.pane_view = True
        page = self.active_page
        self.overlay = page if isinstance(page, LessonsPage) else None
        self._overlay_return = (
            self.lesson_return if self.overlay is not None else None
        )
        self.browser.update_empty_page()
        self.bar.title_label.setText(
            page.controller.exercise.name
            if isinstance(page, ExercisePage)
            else page.view.lesson.title
            if isinstance(page, LessonsPage)
            else self.title,
        )
        self.stack.setCurrentWidget(
            page if page is not None else self.browser.empty_page,
        )
        self.browser.splitter.show_workspace()
        self.browser.show_nav()
        self.changed.emit()

    def _toggle_tiles_workspace(self) -> None:
        """
        Switch between the tile catalog and the workspace while keeping
        the activity in place.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> browser = window.browser
        >>> window.navigation._toggle_tiles_workspace()
        >>> browser.stack.currentWidget() is browser.empty_page
        True
        >>> window.navigation._toggle_tiles_workspace()
        >>> browser.stack.currentWidget() is browser.home
        True
        """
        if self.stack.currentWidget() is not self.home:
            if self.pane_view:
                self.grid_return_sidebar = (
                    self.browser.splitter.sizes()[0] > 0
                    or self.browser.splitter.preferred_open
                )
            self.show_home()
            return
        if self.grid_return_sidebar is not None:
            self.browser.splitter.preferred_open = self.grid_return_sidebar
            self.grid_return_sidebar = None
        self.show_workspace()

    def show_home(self) -> None:
        """
        Go back to the start screen, closing the statistics or database
        and hiding the exercise list.
        """
        if not isinstance(self.overlay, LessonsPage):
            self.close_overlay()
        current = self.stack.currentWidget()
        if isinstance(current, (ExercisePage, LessonsPage)):
            self.active_page = current
        self.show_tiles()

    def show_tiles(self) -> None:
        """Show the catalog while retaining the selected activity."""
        self.overlay = None
        self._overlay_return = None
        self.pane_view = False
        self.bar.title_label.setText(self.title)
        self.browser.splitter.show_tiles()
        self.stack.setCurrentWidget(self.home)
        self.changed.emit()

    def open_glossary(self) -> None:
        """Toggle the glossary over the current page."""
        if isinstance(self.overlay, GlossaryPage):
            self.close_overlay()
            return
        page = GlossaryPage()
        page.lesson_requested.connect(self.open_lessons)
        page.exercise_requested.connect(self._practice)
        self._open_overlay(page, title="Glossary")

    def open_stats(self) -> None:
        """
        Show the statistics in place of the current page. Nothing
        happens without a profile.
        """
        if self.learner:
            if isinstance(self.overlay, StatsPage):
                self.close_overlay()
                return
            self._open_overlay(StatsPage(self.learner), title="Statistics")

    def open_database(self) -> None:
        """
        Show the database browser in place of the current page. Nothing
        happens without a profile.
        """
        if self.learner:
            if isinstance(self.overlay, DatabasePage):
                self.close_overlay()
                return
            self._open_overlay(DatabasePage(self.learner), title="Database")

    def _open_overlay(
        self,
        page: StatsPage | DatabasePage | GlossaryPage,
        *,
        title: str,
    ) -> None:
        """
        Slide a utility page in from the right and remember the page to
        return to.

        Parameters
        ----------
        page : StatsPage or DatabasePage or GlossaryPage
            The page to show; its Back button returns to the page it
            replaced.
        title : str
            The title to show in the top bar while it is open.
            Keyword-only.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> learner = Learner(
        ...     db, profile=db.add_profile("Ada")
        ... )
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> browser = window.browser
        >>> window.navigation._open_overlay(
        ...     StatsPage(learner), title="Statistics"
        ... )
        >>> browser.stack.currentWidget() is window.navigation.overlay
        True
        >>> window.close_overlay()
        """
        backdrop = (
            self.stack.grab()
            if self.stack.isVisible() and saved_transition() != "none"
            else None
        )
        previous = self.overlay
        if previous is None or isinstance(previous, LessonsPage):
            current = self.stack.currentWidget()
            self.pane_view = current is not self.home
            self._overlay_return = (current, self.bar.title_label.text())
        self.overlay = page
        page.back.connect(self.close_overlay)
        self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)
        self.bar.title_label.setText(title)
        self._drop(previous)
        if backdrop is not None:
            self._slide_overlay(backdrop)

    def _slide_overlay(self, backdrop: QPixmap) -> None:
        """
        Reveal the incoming page over a still image of the page the user
        was viewing.

        Parameters
        ----------
        backdrop : QPixmap
            The stack as it appeared immediately before navigation.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.show()
        >>> window.open_glossary()
        >>> isinstance(
        ...     window.browser.stack.currentWidget(),
        ...     GlossaryPage,
        ... )
        True
        """
        incoming = self.stack.grab()
        background = QLabel(self.stack)
        background.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        background.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
        )
        background.setPixmap(backdrop)
        background.setGeometry(self.stack.contentsRect())
        foreground = QLabel(background)
        foreground.setPixmap(incoming)
        foreground.setGeometry(background.rect())

        slide = QPropertyAnimation(foreground, b"pos", background)
        slide.setDuration(220)
        slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        slide.setStartValue(QPoint(self.stack.width(), 0))
        slide.setEndValue(QPoint())
        self.stack.currentChanged.connect(slide.stop)
        self.stack.currentChanged.connect(background.close)
        slide.finished.connect(background.close)
        motion.play(slide)
        background.show()
        background.raise_()

    def close_overlay(self) -> None:
        """
        Leave the statistics or database page and show the page that
        was open before it.
        """
        page, self.overlay = self.overlay, None
        if page is None or self._overlay_return is None:
            return
        previous, title = self._overlay_return
        self._overlay_return = None
        if previous is not None:
            self.stack.setCurrentWidget(previous)
        self.bar.title_label.setText(title)
        if isinstance(previous, LessonsPage):
            self.overlay = previous
            self._overlay_return = self.lesson_return
        self._drop(page)

    def _drop(self, old: QWidget | None) -> None:
        """
        Remove an unused page, keeping the tiles, empty workspace and
        retained activities.

        Parameters
        ----------
        old : QWidget or None
            The page that was showing before; None does nothing.

        Examples
        --------
        >>> from alto.ui.main_window import MainWindow
        >>> window = MainWindow()
        >>> window.navigation._drop(None)
        >>> window.navigation._drop(
        ...     window.browser.home
        ... )  # the start screen is kept
        >>> window.browser.stack.indexOf(window.browser.home)
        0
        """
        if old is None:
            return
        if old in (
            self.home,
            self.browser.empty_page,
            self.exercise_page,
            self.lesson_page,
            self.stack.currentWidget(),
        ):
            return
        # noinspection PyTypeChecker
        self.stack.removeWidget(old)
        # noinspection PyUnresolvedReferences
        old.deleteLater()

    def clear_activities(self) -> None:
        """Release the previous profile's activity pages."""
        self.show_home()
        exercise, lesson = self.exercise_page, self.lesson_page
        self.active_page = self.exercise_page = self.lesson_page = None
        self.lesson_return = None
        self.grid_return_sidebar = None
        self._drop(exercise)
        self._drop(lesson)
        self.changed.emit()
