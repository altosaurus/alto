"""Widget-independent workspace state for window rebuilds."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer

from alto.exercises.base import Exercise
from alto.ui.glossary import GlossaryPage
from alto.ui.lessons.lesson import LessonsPage
from alto.ui.practice.exercise_page import ExercisePage
from alto.ui.records.database_page import DatabasePage
from alto.ui.records.stats_dialog import StatsPage

if TYPE_CHECKING:
    from alto.ui.shell.workspace_navigation import WorkspaceNavigation


@dataclass(kw_only=True)
class WorkspaceSnapshot:
    """
    Remember the activity, browsing section and layout across a theme
    rebuild.

    Attributes
    ----------
    exercise : type of Exercise or None
        The retained exercise's class.
    exercise_settings : tuple of (bool, int, int) or None
        Whether exercise settings are open, the selected settings page,
        and its scroll position.
    lesson : tuple of (str, int) or None
        The retained lesson's key and step.
    active : str
        "exercise", "lesson" or "empty" for the workspace behind the
        tiles.
    lesson_parent : str
        "exercise", "empty" or "home", the page to return to when
        leaving a lesson.
    overlay : str or None
        "stats", "database", or "glossary" for a utility page on top.
    glossary : tuple or None
        Search, selected term, activity, example, and scroll position.
    mode : str
        "exercises" or "lessons", independently of the active activity.
    pane : bool
        Whether the workspace rather than tiles is selected.
    sidebar : bool
        Whether the sidebar is expanded in the workspace.
    search : str
        The search text shared by the tiles and navigation lists.
    tile_filters : dict
        Checked tile titles for each filtered section.
    filters_open : bool
        Whether the tile grid's filter sidebar is open.
    shuffle : bool
        Whether to change exercise categories after each answer.
    grid_return_sidebar : bool or None
        Sidebar visibility to restore when leaving the tile grid.
    practice_return : bool
        Whether the exercise offers a return to the retained lesson.

    Examples
    --------
    >>> WorkspaceSnapshot().mode
    'exercises'
    """

    exercise: type[Exercise] | None = None
    exercise_settings: tuple[bool, int, int] | None = None
    lesson: tuple[str, int] | None = None
    active: str = "empty"
    lesson_parent: str = "home"
    overlay: str | None = None
    glossary: tuple[str, str, int, int, int] | None = None
    mode: str = "exercises"
    pane: bool = False
    sidebar: bool = True
    search: str = ""
    tile_filters: dict[str, frozenset[str]] = field(default_factory=dict)
    filters_open: bool = False
    shuffle: bool = False
    grid_return_sidebar: bool | None = None
    practice_return: bool = False

    @classmethod
    def capture(cls, nav: WorkspaceNavigation) -> WorkspaceSnapshot:
        """
        Read the activity, browser options, and return paths.

        Returns
        -------
        WorkspaceSnapshot
            Navigation state independent of the current widgets.
        """
        parent = nav.lesson_return[0] if nav.lesson_return else nav.home
        return cls(
            exercise=type(nav.exercise_page.controller.exercise)
            if nav.exercise_page is not None
            else None,
            exercise_settings=nav.exercise_page.settings_state()
            if nav.exercise_page is not None
            else None,
            lesson=(
                nav.lesson_page.view.lesson.key,
                nav.lesson_page.view.current,
            )
            if nav.lesson_page is not None
            else None,
            active="lesson"
            if isinstance(nav.active_page, LessonsPage)
            else "exercise"
            if nav.active_page
            else "empty",
            lesson_parent="exercise"
            if isinstance(parent, ExercisePage)
            else "empty"
            if parent is nav.browser.empty_page
            else "home",
            overlay="stats"
            if isinstance(nav.overlay, StatsPage)
            else "database"
            if isinstance(nav.overlay, DatabasePage)
            else "glossary"
            if isinstance(nav.overlay, GlossaryPage)
            else None,
            glossary=(
                nav.overlay.search.text(),
                nav.overlay.terms.currentItem().text()
                if nav.overlay.terms.currentItem()
                else "",
                nav.overlay.activity_switch.current(),
                nav.overlay.example_index,
                nav.overlay.definition.verticalScrollBar().value(),
            )
            if isinstance(nav.overlay, GlossaryPage)
            else None,
            grid_return_sidebar=nav.grid_return_sidebar,
            practice_return=nav.exercise_page is not None
            and not nav.exercise_page.toolbar.lesson_back_button.isHidden(),
            mode=nav.home.mode,
            pane=nav.pane_view,
            sidebar=nav.browser.splitter.preferred_open,
            search=nav.bar.search_field.text(),
            tile_filters=nav.home.tile_filters.copy(),
            filters_open=nav.home.category_filter.isChecked(),
            shuffle=nav.bar.shuffle_button.isChecked(),
        )

    def restore(self, nav: WorkspaceNavigation) -> None:
        """Reopen activities and restore the browser controls."""
        if self.exercise is not None:
            nav.open_exercise(self.exercise)
            if (
                nav.exercise_page is not None
                and self.exercise_settings is not None
            ):
                nav.exercise_page.restore_settings_state(
                    self.exercise_settings,
                )
        if self.lesson is not None:
            nav.open_lessons(self.lesson[0])
            if nav.lesson_page is not None:
                nav.lesson_page.view.go(to=self.lesson[1])
            if self.lesson_parent != "exercise":
                parent = (
                    nav.browser.empty_page
                    if self.lesson_parent == "empty"
                    else nav.home
                )
                nav.lesson_return = (parent, nav.title)
        nav.active_page = (
            nav.lesson_page
            if self.active == "lesson"
            else nav.exercise_page
            if self.active == "exercise"
            else None
        )
        if nav.home.mode != self.mode:
            nav.home.set_mode(self.mode, animate=False)
        nav.bar.search_field.setText(self.search)
        nav.home.restore_tile_filters(
            self.tile_filters,
            expanded=self.filters_open,
        )
        nav.bar.shuffle_button.setChecked(self.shuffle)
        nav.browser.splitter.preferred_open = self.sidebar
        nav.grid_return_sidebar = self.grid_return_sidebar
        if nav.exercise_page is not None:
            nav.exercise_page.toolbar.lesson_back_button.setVisible(
                self.practice_return,
            )
        if self.pane:
            nav.show_workspace()
        else:
            nav.show_tiles()
        if self.overlay == "stats":
            nav.open_stats()
        elif self.overlay == "database":
            nav.open_database()
        elif self.overlay == "glossary":
            nav.open_glossary()
            if (
                isinstance(nav.overlay, GlossaryPage)
                and self.glossary is not None
            ):
                page = nav.overlay
                search, term, mode, example, scroll = self.glossary
                page.search.setText(search)
                for row in range(page.terms.count()):
                    if page.terms.item(row).text() == term:
                        page.terms.setCurrentRow(row)
                        break
                page.restore_view(mode=mode, example=example)
                QTimer.singleShot(
                    0,
                    page,
                    lambda: page.definition.verticalScrollBar().setValue(
                        scroll,
                    ),
                )
