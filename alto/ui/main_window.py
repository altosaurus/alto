"""
The main window: tile browsing or a workspace with an independently
selected exercise or lesson list.

Navigation stays on the left of the top bar, with data tools on the
right. Browsing tiles retains the active activity.

Examples
--------
>>> window = MainWindow()
>>> window.title_label.text()
'Alto - Music Theory'
"""

from __future__ import annotations

import random
import sys
import time
from html import escape
from importlib import metadata
from os.path import samestat
from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QFile,
    QLockFile,
    QObject,
    QProcess,
    QStandardPaths,
    Qt,
)
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QGuiApplication,
    QPalette,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from alto import settings, updates
from alto.audio import sounds
from alto.exercises.base import Exercise
from alto.exercises.packs import (
    InstalledPlugin,
    install_pack,
)
from alto.learning import Learner
from alto.learning.calendar import CALENDAR_SCHEDULERS, DEFAULT_SCHEDULER
from alto.location import database_path
from alto.ui import (
    backup_flow,
    icons,
    update_flow,
    zoom,
)
from alto.ui.anki_exporter import ExporterSession
from alto.ui.app_settings import AppSettingsDialog, load_metronome_click
from alto.ui.database_page import DatabasePage
from alto.ui.exercise_page import ExercisePage
from alto.ui.exercise_settings import load_exercise_settings
from alto.ui.glossary import GlossaryPage
from alto.ui.icons import set_svg_icon, svg_icon
from alto.ui.instrument_picker import load_instrument
from alto.ui.keyboard_styles import load_style as load_keyboard_style
from alto.ui.midi_input import MidiInput
from alto.ui.notation import load_style as load_notation_style
from alto.ui.plugins_dialog import PluginsDialog
from alto.ui.profile_dialog import (
    ProfileDialog,
    remember_profile,
)
from alto.ui.shell.app_menu import AppMenuButton
from alto.ui.shell.sidebar import SidebarSplitter
from alto.ui.shell.top_bar import TopBar
from alto.ui.shell.window_zoom import WindowZoom
from alto.ui.shell.workspace_browser import WorkspaceBrowser
from alto.ui.shell.workspace_navigation import WorkspaceNavigation
from alto.ui.shell.workspace_snapshot import WorkspaceSnapshot
from alto.ui.stats_dialog import StatsPage
from alto.ui.store import (
    import_settings,
    int_value,
    store,
)
from alto.ui.theme import (
    STUDIO,
    apply_theme,
    saved_theme,
)
from alto.ui.widgets import (
    SidebarToggle,
)

DEFAULT_WIDTH, DEFAULT_HEIGHT = (
    1100,
    820,
    # big enough for a lesson step with its circle, and an exercise with
    # its
    # pane
)
# the most of the screen the window opens to, so that it never starts
# bigger than the screen
SCREEN_FRACTION = 0.92


def default_size() -> tuple[int, int]:
    """
    Return the size a new window opens at.

    It is big enough for a lesson step, with its circle, to show without
    scrolling, but never more than most of the screen.

    Returns
    -------
    tuple of (int, int)
        The width and height in pixels.

    Examples
    --------
    >>> width, height = default_size()
    >>> 0 < width <= DEFAULT_WIDTH and 0 < height <= DEFAULT_HEIGHT
    True
    """
    available = QGuiApplication.primaryScreen().availableGeometry()
    return (
        min(DEFAULT_WIDTH, int(available.width() * SCREEN_FRACTION)),
        min(DEFAULT_HEIGHT, int(available.height() * SCREEN_FRACTION)),
    )


class MainWindow(QMainWindow):
    """
    The application window.

    Attributes
    ----------
    SIDEBAR_MIN : int
        The narrowest the exercise list can be before it collapses, in
        pixels.
    SIDEBAR_DEFAULT : int
        The list's width the first time.
    APP_TITLE : str
        The title shown on the start screen.
    learner : Learner or None
        Who is practicing, and their history; None practices without
        recording.
    nav : QListWidget
        The exercise list.
    stack : QStackedWidget
        The pages: the start screen, then exercises and the statistics
        or database while they are open.
    home : HomePage
        The start screen.
    splitter : QSplitter
        Holds the list and the pages, so the list can be dragged
        narrower or wider.
    title_label : QLabel
        The title in the top bar.
    view_button : QToolButton
        Returns to the tiles without discarding the current activity.
    pane_button : SidebarToggle
        Opens or closes the navigation pane beside the current activity.
    empty_page : QLabel
        The selected section's prompt before an activity starts.
    search_field : QLineEdit
        Filters tiles and navigation lists without leaving the current
        activity.

    Examples
    --------
    >>> from alto.exercises.library import NoteNames
    >>> window = MainWindow()
    >>> window.open_exercise(NoteNames)
    >>> window.title_label.text()
    'Note Identification'
    >>> window.show_home()
    """

    SIDEBAR_MIN, SIDEBAR_DEFAULT = SidebarSplitter.MIN_WIDTH, 240
    APP_TITLE = "Alto - Music Theory"

    def __init__(
        self,
        learner: Learner | None = None,
    ) -> None:
        """
        Build the window and load every saved setting.

        Parameters
        ----------
        learner : Learner or None, default None
            Who is practicing. Without one, nothing is recorded and the
            statistics buttons are hidden.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> window_ = MainWindow(
        ...     Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> window_.stats_button.isVisibleTo(window_)
        True
        >>> MainWindow().stats_button.isVisibleTo(
        ...     window_
        ... )  # no profile, no statistics
        False
        """
        super().__init__()
        self._settings: AppSettingsDialog | None = (
            None  # the settings, while they are open
        )
        self._midi_input = (
            MidiInput(self) if sys.platform.startswith("linux") else None
        )
        self._exporter = ExporterSession()
        # who is practicing, and their history; None practices without
        # recording
        self.learner = learner
        zoom.load()
        self.window_zoom = WindowZoom(self)
        self.window_zoom.rebuild_requested.connect(self.rebuild)
        self.setWindowTitle(self.APP_TITLE)
        self.resize(*default_size())
        saved_geometry = store().value("ui/windowGeometry", QByteArray())
        if isinstance(saved_geometry, QByteArray):
            self.restoreGeometry(saved_geometry)
        self._build()

    def closeEvent(self, event: QCloseEvent) -> None:
        """
        Remember the window's size and position when the app closes.

        Parameters
        ----------
        event : QCloseEvent
            The window close event.


        Examples
        --------
        >>> closeEvent()  # doctest: +SKIP
        """
        self._exporter.close()
        if self._midi_input is not None:
            self._midi_input.disconnect_port()
        store().setValue("ui/windowGeometry", self.saveGeometry())
        super().closeEvent(event)

    def _build(self) -> None:
        """
        Make the window's contents: the lists, the pages, the menu and
        the top bar, drawn in the current theme.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.title_label.text()
        'Alto - Music Theory'
        """
        self.browser = WorkspaceBrowser(self.learner, palette=self.palette())
        self.nav = self.browser.nav
        self.lesson_nav = self.browser.lesson_nav
        self.nav_stack = self.browser.nav_stack
        self.home = self.browser.home
        self.stack = self.browser.stack
        self.empty_page = self.browser.empty_page
        self.splitter = self.browser.splitter
        self.SIDEBAR_DEFAULT = self.browser.default_width
        self.menu_button = AppMenuButton()
        self.profile_action = self.menu_button.profile_action
        self.import_action = self.menu_button.import_action
        self.export_action = self.menu_button.export_action
        self.update_action = self.menu_button.update_action
        self.menu_button.profile_action.triggered.connect(self.switch_profile)
        self.menu_button.settings_action.triggered.connect(self.open_settings)
        self.menu_button.import_action.triggered.connect(self.import_backup)
        self.menu_button.export_action.triggered.connect(self.export_backup)
        self.menu_button.plugins_action.triggered.connect(self.open_plugins)
        self.menu_button.exporter_action.triggered.connect(
            self.open_anki_exporter,
        )
        self.menu_button.update_action.triggered.connect(
            self.check_for_updates,
        )
        self.menu_button.about.triggered.connect(self.show_about)
        self.menu_button.restart.triggered.connect(self.restart_app)
        self._show_profile()
        self.addActions(
            [
                self.menu_button.settings_action,
                self.menu_button.restart,
                self.menu_button.quit_action,
            ],
        )
        self.addActions(self.window_zoom.shortcuts)

        load_exercise_settings()
        load_instrument()
        load_metronome_click()
        load_notation_style()
        load_keyboard_style()

        root = QWidget()
        lay = QVBoxLayout(root)
        bar = TopBar(
            title=self.APP_TITLE,
            menu_button=self.menu_button,
            mode_control=self.home.mode_control,
            resume_button=self.home.resume_button,
            category_filter=self.home.category_filter,
            search_width=self.splitter.remembered_width,
            has_profile=self.learner is not None,
        )
        self.title_label = bar.title_label
        self.view_button = bar.view_button
        self.pane_button = bar.pane_button
        self.search_field = bar.search_field
        self.search_action = bar.search_action
        self.search_row = bar.search_row
        self.navigation_group = bar.navigation_group
        self.navigation_divider = bar.navigation_divider
        self.zoom_indicator = bar.zoom_indicator
        self.glossary_button = bar.glossary_button
        self.stats_button = bar.stats_button
        self.database_button = bar.database_button
        self.shuffle_button = bar.shuffle_button
        self.navigation = WorkspaceNavigation(
            self.browser,
            bar=bar,
            title=self.APP_TITLE,
            learner=self.learner,
            midi_input=self._midi_input,
        )
        self.navigation.changed.connect(self._show_mode_control)
        self.navigation.changed.connect(self._update_sidebar_button)
        self.navigation.shuffle_requested.connect(self._shuffle_exercise)
        self.search_field.installEventFilter(self)
        self.search_field.textChanged.connect(self.home.set_search)
        self.splitter.layout_changed.connect(self._update_sidebar_button)
        self.shuffle_button.toggled.connect(self._update_shuffle_button)
        self.shuffle_button.clicked.connect(
            lambda checked: (
                self._shuffle_exercise()
                if checked and self.stack.currentWidget() is self.home
                else None
            ),
        )
        self.home.filters_changed.connect(self.browser.filter_navigation)
        self.home.filters_changed.connect(self._update_shuffle_button)
        self.stack.currentChanged.connect(self._show_mode_control)
        self.stack.currentChanged.connect(self.browser.show_nav)
        self.stack.currentChanged.connect(self.home.page_changed)
        lay.addLayout(bar)
        self._show_mode_control()
        lay.addWidget(self.splitter, 1)
        self.window_zoom.attach(self.splitter, indicator=self.zoom_indicator)
        self.setCentralWidget(root)
        if self.isVisible():
            root.show()
        self._update_sidebar_button()

    def eventFilter(  # noqa: PLR0917 (Qt calls this override with both positional arguments)
        self,
        watched: QObject,
        event: QEvent,
    ) -> bool:
        """
        Highlight the search field's outline while it has keyboard
        focus.

        Parameters
        ----------
        watched : QObject
            The search field.
        event : QEvent
            The event being delivered.

        Returns
        -------
        bool
            Whether the base window consumes the event; focus changes
            are allowed through.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.eventFilter(
        ...     window.search_field,
        ...     QEvent(QEvent.Type.FocusIn),
        ... )
        False
        >>> window.search_row.property("focusWithin")
        True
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

    # exercise list: collapse / resize
    def sidebar_width(self) -> int:
        """
        Return how wide the exercise list is.

        Returns
        -------
        int
            The width in pixels; 0 when the list is collapsed, as it
            always is on the start screen.

        Examples
        --------
        >>> MainWindow().sidebar_width()
        0
        """
        return self.splitter.sizes()[0]

    def _update_sidebar_button(self) -> None:
        """
        Keep the header and lesson toggle buttons in step with the list.

        Examples
        --------
        >>> MainWindow()._update_sidebar_button()
        """
        is_open = self.sidebar_width() > 0
        if hasattr(self, "pane_button"):
            self.pane_button.setChecked(is_open)
            self.pane_button.set_open(is_open)
            icon_color = (
                QPalette.ColorRole.Highlight
                if is_open
                else QPalette.ColorRole.WindowText
            )
            set_svg_icon(
                self.pane_button,
                icons.NAVIGATION_CLOSE if is_open else icons.NAVIGATION_OPEN,
                role=icon_color,
            )
        if hasattr(self, "search_row"):
            self.search_row.setFixedWidth(
                self.splitter.remembered_width,
            )
        for i in range(self.stack.count()):
            button = getattr(self.stack.widget(i), "sidebar_button", None)
            if isinstance(button, SidebarToggle):
                button.noun = (
                    "lesson list"
                    if self.home.mode == "lessons"
                    else "exercise list"
                )
                button.set_open(is_open)

    def toggle_sidebar(self) -> None:
        """
        Slide the list closed, or back open, for the user's button. The
        choice is remembered for next time.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.toggle_sidebar()
        >>> window.splitter.preferred_open
        True
        """
        self.splitter.toggle()

    def _shuffle_choices(self) -> list[type[Exercise]]:
        """
        Find all exercises included in the filtered navigation list.

        Returns
        -------
        list of type of Exercise
            Exercises eligible for the next shuffle.

        Examples
        --------
        >>> bool(MainWindow()._shuffle_choices())
        True
        """
        return [
            cls
            for cls, item in self.browser.exercise_rows.items()
            if not item.isHidden()
        ]

    def _update_shuffle_button(self) -> None:
        """
        Show shuffle during exercise practice and explain when the
        filters leave no choices.

        Examples
        --------
        >>> window = MainWindow()
        >>> window._update_shuffle_button()
        """
        current = self.stack.currentWidget()
        on_exercise_grid = (
            current is self.home and self.home.mode == "exercises"
        )
        self.shuffle_button.setVisible(
            on_exercise_grid or isinstance(current, ExercisePage),
        )
        active = self.shuffle_button.isChecked()
        if active:
            icons.set_palette_icon(
                self.shuffle_button,
                lambda palette: svg_icon(
                    icons.SHUFFLE,
                    color=QColor(
                        STUDIO[1].accent
                        if palette.button().color().lightness() < 128
                        else STUDIO[0].accent,
                    ),
                ),
            )
        else:
            set_svg_icon(self.shuffle_button, icons.SHUFFLE)
        choices = self._shuffle_choices()
        self.shuffle_button.setEnabled(active or bool(choices))
        if self.navigation.exercise_page is not None:
            self.navigation.exercise_page.controller.shuffle_answers = (
                active
                and choices
                != [
                    type(self.navigation.exercise_page.controller.exercise),
                ]
            )
        if active:
            tip = "Turn off exercise shuffle"
        elif choices:
            tip = "Shuffle selected exercises after each answer"
        else:
            tip = "No exercises match your filters"
        self.shuffle_button.setToolTip(tip)

    def _shuffle_exercise(self) -> None:
        """
        Open a random eligible exercise through the same navigation as
        its tile.

        Examples
        --------
        >>> window = MainWindow()
        >>> window._shuffle_exercise()
        >>> isinstance(
        ...     window.stack.currentWidget(),
        ...     ExercisePage,
        ... )
        True
        """
        choices = self._shuffle_choices()
        view = self.navigation.exercise_page
        current = type(view.controller.exercise) if view is not None else None
        groups: dict[str, list[type[Exercise]]] = {}
        for cls in choices:
            if cls is not current:
                groups.setdefault(cls.category, []).append(cls)
        categories = list(groups)
        random.shuffle(categories)
        if current is not None and current.category in groups:
            categories.remove(current.category)
            categories.append(current.category)
        learner = self.learner
        mode = learner.mode if learner else DEFAULT_SCHEDULER
        now = time.time()
        for category in categories:
            exercises = groups[category]
            random.shuffle(exercises)
            for exercise in exercises:
                if (
                    learner
                    and mode in CALENDAR_SCHEDULERS
                    and not any(
                        learner.calendar.counts(
                            exercise(),
                            profile=learner.profile.id,
                            mode=mode,
                            now=now,
                        ),
                    )
                ):
                    continue
                self.open_exercise(exercise)
                return
        if view is not None and current in choices:
            if self.stack.currentWidget() is view:
                view.next_question()
            else:
                self.open_exercise(current)
        elif categories:
            self.open_exercise(
                groups[categories[0]][0],
            )  # Show the scheduler's caught-up message.
        else:
            self.show_home()

    def open_exercise(self, cls: type[Exercise] | None) -> None:
        """
        Show an exercise.

        Parameters
        ----------
        cls : type of Exercise or None
            The exercise class; None (a category heading in the list,
            which has no class) does nothing.

        Examples
        --------
        >>> from alto.exercises.library import (
        ...     KeySignatures,
        ... )
        >>> window = MainWindow()
        >>> window.open_exercise(KeySignatures)
        >>> window.title_label.text()
        'Key Signature Identification'
        """
        self.navigation.open_exercise(cls)

    def show_about(self) -> None:
        """
        Show the installed version, development status, and purpose of
        Alto.

        Examples
        --------
        >>> window.show_about()  # doctest: +SKIP
        """
        try:
            classifiers = metadata.metadata("alto").get_all("Classifier") or []
        except metadata.PackageNotFoundError:
            classifiers = []
        status = next(
            (
                item.rsplit(" - ", 1)[-1]
                for item in classifiers
                if item.startswith("Development Status :: ")
            ),
            "Unknown",
        )
        QMessageBox.about(
            self,
            "About Alto",
            f"<h3>Alto {updates.installed_version()}</h3>"
            f"<p>Development status: {status}</p>"
            "<p>Learn and practice music theory with interactive exercises "
            "and lessons.</p>",
        )

    def open_anki_exporter(self) -> None:
        """
        Open the modeless exporter with a private copy of the current
        exercise settings.

        Examples
        --------
        Choose Anki Exporter from Tools to prepare a deck while keeping
        the exercise open.
        """
        selected = (
            type(self.navigation.exercise_page.controller.exercise).__name__
            if self.navigation.exercise_page is not None
            else ""
        )
        try:
            self._exporter.open(self.learner, selected=selected)
        except OSError as error:
            QMessageBox.warning(
                self,
                "Anki Exporter",
                f"Could not open the exporter. {error}",
            )

    def open_settings(self) -> None:
        """
        Open the application settings without blocking the window, or
        bring them forward if they are already open.

        If the theme was changed, the window is rebuilt in it once the
        settings are closed.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.open_settings()
        >>> # noinspection PyUnresolvedReferences
        >>> (
        ...     window._settings is not None
        ...     and not window._settings.isModal()
        ... )
        True
        >>> # noinspection PyUnresolvedReferences
        >>> window._settings.close()
        True
        """
        if self._settings is not None:
            self._settings.raise_()
            self._settings.activateWindow()
            return
        dialog = AppSettingsDialog(
            self,
            learner=self.learner,
            midi_input=self._midi_input,
        )
        dialog.theme_selected.connect(self._exporter.sync_theme)
        dialog.scheduler_changed.connect(self.home.refresh_counts)
        dialog.scheduler_changed.connect(self._scheduler_changed)
        dialog.defaults_requested.connect(self._restore_defaults)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._settings_closed)
        self._settings = dialog
        dialog.show()

    def _scheduler_changed(self) -> None:
        """
        Apply the scheduler to an open exercise and refresh due dates in
        the database browser.

        Examples
        --------
        >>> MainWindow()._scheduler_changed()
        """
        if self.navigation.exercise_page is not None:
            self.navigation.exercise_page.controller.scheduling_changed()
        if isinstance(self.navigation.overlay, DatabasePage):
            for tab in ("answers", "questions"):
                if self.navigation.overlay.tabs[tab].isChecked():
                    self.navigation.overlay.show_table(tab, keep_sort=True)
                    break

    def _restore_defaults(self) -> None:
        """
        Restore all preferences while retaining profiles and recorded
        practice.

        Examples
        --------
        >>> _restore_defaults()  # doctest: +SKIP
        """
        if self.learner:
            self.learner.set_mode(DEFAULT_SCHEDULER)
            self.learner.set_self_grading(False)
            self.learner.set_speed_thresholds(easy=15, hard=15)
            self.learner.calendar.reset_limits(self.learner.profile.id)
        saved = store()
        retained = {
            key: saved.value(key)
            for key in saved.allKeys()
            if key.startswith(("profile/", "lessons/"))
        }
        import_settings(retained)
        if self._midi_input is not None:
            self._midi_input.restore()
        for name in (
            "note_names",
            "intervals",
            "interval_construction",
            "keyboard",
            "keyboard_intervals",
            "construction",
            "arpeggio",
            "chord_construction",
            "key_signatures",
            "key_construction",
            "order_of_keys",
            "scale_identification",
            "scale_construction",
            "clef_basics",
            "notation",
            "circle",
        ):
            cfg = getattr(settings, name)
            cfg.__dict__.clear()
            cfg.__dict__.update(type(cfg)().__dict__)
        sounds.stop_all()
        sounds.enabled = True
        apply_theme("system")
        self._exporter.sync_theme("system")
        self.splitter.stop_slide()
        for action in self.actions():
            self.removeAction(action)
        old = self.takeCentralWidget()
        self._build()
        self.resize(*default_size())
        if old is not None:
            old.deleteLater()

    def _settings_closed(self) -> None:
        """
        Pick up what the settings changed once they are closed: a new
        theme needs the window to be rebuilt.

        Examples
        --------
        >>> window = MainWindow()
        >>> window._settings_closed()  # nothing was open
        """
        dialog, self._settings = self._settings, None
        if dialog is not None and dialog.theme_changed:
            self.rebuild()

    def rebuild(self) -> None:
        """
        Make the window's contents again in the same window, so every
        icon and color is drawn in the new theme.

        The window itself stays, so it does not vanish and reappear. The
        page that was open is shown again, with the list
        already open or closed as it was, not sliding.

        Examples
        --------
        >>> window = MainWindow()
        >>> old_root = window.centralWidget()
        >>> window.rebuild()
        >>> window.centralWidget() is old_root
        False
        """
        state = WorkspaceSnapshot.capture(self.navigation)
        self.splitter.stop_slide()
        for action in self.actions():
            self.removeAction(action)
        if self.window_zoom.layout_percent != zoom.percent():
            old = self.centralWidget()
            if old is not None:
                old.deleteLater()
                QApplication.sendPostedEvents(old, QEvent.Type.DeferredDelete)
                old = None
            apply_theme(saved_theme())
        else:
            old = self.takeCentralWidget()
        self._build()
        state.restore(self.navigation)
        self.splitter.finish_slide()
        if old is not None:
            old.deleteLater()

    def _show_profile(self) -> None:
        """
        Show the profile's name in the menu, or hide that entry when
        there is no profile.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> window = MainWindow(
        ...     Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> window.profile_action.text()
        'Profile: Ada…'
        """
        for action in (
            self.profile_action,
            self.export_action,
            self.import_action,
        ):
            action.setVisible(
                self.learner is not None,
                # there is nothing to back up or to restore into without
                # a
                # profile
            )
        if self.learner:
            self.profile_action.setText(
                f"Profile: {self.learner.profile.name}…",
            )

    def open_glossary(self) -> None:
        """
        Toggle the glossary from its toolbar button.

        Examples
        --------
        >>> open_glossary()  # doctest: +SKIP
        """
        self.navigation.open_glossary()

    def open_stats(self) -> None:
        """
        Show the statistics in place of the current page. Nothing
        happens without a profile.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> window = MainWindow(
        ...     Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> window.open_stats()
        >>> window.title_label.text()
        'Statistics'
        >>> window.close_overlay()
        """
        self.navigation.open_stats()

    def _show_mode_control(self) -> None:
        """
        Keep navigation icon-only in both views and name the view button
        for its destination.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.view_button.accessibleName()
        'Tiles'
        """
        self.home.mode_control.set_compact(True)
        self.home.mode_control.set_current(
            1 if self.home.mode == "lessons" else 0,
        )
        for index, (button, icon) in enumerate(
            zip(
                self.home.mode_control.buttons,
                (icons.EXERCISES, icons.LESSONS),
                strict=True,
            ),
        ):
            color = (
                QPalette.ColorRole.Highlight
                if index == self.home.mode_control.current()
                else QPalette.ColorRole.WindowText
            )
            set_svg_icon(button, icon, role=color, size=18)
        section = "lessons" if self.home.mode == "lessons" else "exercises"
        self.search_field.setPlaceholderText(f"Search {section}…")
        self.search_field.setAccessibleName(f"Search {section}")
        self.view_button.setText("")
        self.view_button.setAccessibleName("Tiles")
        self.view_button.setToolTip("Return to tiles")
        set_svg_icon(
            self.view_button,
            icons.TILES,
            role=QPalette.ColorRole.Highlight
            if not self.navigation.pane_view
            else QPalette.ColorRole.WindowText,
        )
        stats_active = isinstance(self.navigation.overlay, StatsPage)
        glossary_active = isinstance(self.navigation.overlay, GlossaryPage)
        self.glossary_button.setChecked(glossary_active)
        set_svg_icon(
            self.glossary_button,
            icons.GLOSSARY,
            role=QPalette.ColorRole.Highlight
            if glossary_active
            else QPalette.ColorRole.WindowText,
        )
        database_active = isinstance(self.navigation.overlay, DatabasePage)
        self.stats_button.setChecked(stats_active)
        self.database_button.setChecked(database_active)
        set_svg_icon(
            self.stats_button,
            icons.CHART,
            role=QPalette.ColorRole.Highlight
            if stats_active
            else QPalette.ColorRole.WindowText,
        )
        set_svg_icon(
            self.database_button,
            icons.DATABASE,
            role=QPalette.ColorRole.Highlight
            if database_active
            else QPalette.ColorRole.WindowText,
        )
        activity = self.navigation.active_page
        activity_section = (
            "exercises"
            if isinstance(activity, ExercisePage)
            else "lessons"
            if activity
            else None
        )
        current = self.stack.currentWidget()
        self.home.set_filter_available(
            current in (self.home, self.empty_page)
            or isinstance(current, ExercisePage),
        )
        self._update_shuffle_button()
        show_back = (
            current is self.home and activity_section is not None
        ) or isinstance(
            self.navigation.overlay,
            (StatsPage, DatabasePage, GlossaryPage),
        )
        self.home.resume_button.setVisible(show_back)
        if show_back:
            self.home.resume_button.setText("←  Back")
            self.home.resume_button.setAccessibleName("Back")
            self.home.resume_button.setToolTip("Back to the previous page")

    def toggle_navigation(self) -> None:
        """
        Open the workspace from tiles, or toggle its navigation pane
        without leaving the activity.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.toggle_navigation()
        >>> (
        ...     window.stack.currentWidget()
        ...     is window.empty_page,
        ...     window.view_button.accessibleName(),
        ... )
        (True, 'Tiles')
        """
        self.navigation.toggle_navigation()

    def show_lessons(self) -> None:
        """
        Go to the start screen showing the lessons.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.show_lessons()
        >>> window.home.mode
        'lessons'
        >>> window.home.set_mode("exercises")
        """
        self.navigation.show_lessons()

    def open_lessons(self, lesson: str) -> None:
        """
        Open a lesson in place of the current page, at the step it was
        left at, with the lesson list on the left.

        Parameters
        ----------
        lesson : str
            The key of the lesson.

        Examples
        --------
        >>> window = MainWindow()
        >>> window.open_lessons("circle-of-fifths")
        >>> (
        ...     window.title_label.text(),
        ...     window.nav_stack.currentWidget()
        ...     is window.lesson_nav,
        ... )
        ('The Circle of Fifths', True)
        >>> window.close_overlay()
        """
        self.navigation.open_lessons(lesson)

    def open_database(self) -> None:
        """
        Show the database browser in place of the current page. Nothing
        happens without a profile.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> window = MainWindow(
        ...     Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> window.open_database()
        >>> window.title_label.text()
        'Database'
        >>> window.close_overlay()
        """
        self.navigation.open_database()

    def close_overlay(self) -> None:
        """
        Leave the statistics or database page and show the page that was
        open before it.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> window = MainWindow(
        ...     Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> window.open_stats()
        >>> window.close_overlay()
        >>> window.title_label.text()
        'Alto - Music Theory'
        """
        self.navigation.close_overlay()

    def switch_profile(self) -> None:
        """
        Choose or add a profile.

        Their history and questions are kept apart; the next question
        comes from theirs.

        Examples
        --------
        >>> window = MainWindow()
        >>> # without a profile there is nothing to switch
        >>> window.switch_profile()
        """
        if not self.learner:
            return
        dialog = ProfileDialog(
            self.learner.db,
            current=self.learner.profile,
            parent=self,
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen = dialog.chosen
        if accepted and chosen is not None and chosen != self.learner.profile:
            if self._settings is not None:
                self._settings.close()
            self._exporter.close()
            self.learner.set_profile(chosen)
            self.home.refresh_counts()
            # noinspection PyTypeChecker
            remember_profile(chosen)
            self._show_profile()
            self.navigation.clear_activities()

    def export_backup(self) -> None:
        """
        Save a backup of everything: ask where, then write profiles,
        history and settings to one file.

        Examples
        --------
        >>> # does nothing without a profile
        >>> MainWindow().export_backup()
        """
        if self.learner:
            backup_flow.export_backup(self, db=self.learner.db)

    def check_for_updates(self) -> None:
        """
        Ask whether a newer Alto is available; if so and the person
        agrees, install it and restart.

        Examples
        --------
        >>> MainWindow().check_for_updates()  # doctest: +SKIP
        """
        update_flow.check_for_updates(self, restart=self.restart_app)

    def import_backup(self) -> None:
        """
        Replace everything with a backup: ask for the file, check it,
        ask again, and reload the whole window from it.

        Examples
        --------
        >>> # does nothing without a profile
        >>> MainWindow().import_backup()
        """
        if self.learner and backup_flow.import_backup(
            self,
            db=self.learner.db,
        ):
            self._restored()

    def _restored(self) -> None:
        """
        Pick up an imported backup: the profile that was in use, the
        theme and every setting, then open a fresh window.

        Examples
        --------
        >>> MainWindow()._restored()  # doctest: +SKIP
        """
        if not self.learner:
            return
        self._exporter.close()
        db = self.learner.db
        profiles = db.profiles()
        self.learner.set_profile(
            db.profile(int_value(store(), key="profile/last", default=-1))
            or profiles[0],
        )
        if self._midi_input is not None:
            self._midi_input.restore()
        apply_theme(saved_theme())
        # a new window loads every setting, and draws every icon and
        # color in the theme again
        self.rebuild()

    def show_home(self) -> None:
        """
        Go back to the start screen, closing the statistics or database
        and hiding the exercise list.

        Examples
        --------
        >>> from alto.exercises.library import NoteNames
        >>> window = MainWindow()
        >>> window.open_exercise(NoteNames)
        >>> window.show_home()
        >>> window.title_label.text()
        'Alto - Music Theory'
        """
        self.navigation.show_home()

    def open_plugins(self) -> None:
        """
        Manage installed plugins, install by code or ZIP, and update
        from registered releases.

        Examples
        --------
        Choose Plugins in Tools to see the installed viola pack.
        """
        dialog = PluginsDialog(database_path().parent / "plugins", parent=self)
        dialog.restart_requested.connect(self.restart_app)
        dialog.install_requested.connect(
            lambda: self.install_plugin(parent=dialog),
        )
        dialog.uninstall_requested.connect(
            lambda plugin: self.uninstall_plugin(plugin, parent=dialog),
        )
        dialog.finished.connect(dialog.deleteLater)
        dialog.exec()

    def install_plugin(self, *, parent: QWidget | None = None) -> None:
        """
        Install a downloaded instrument pack and offer to restart Alto.

        Parameters
        ----------
        parent : QWidget or None, default None
            The window that owns the file chooser and messages. Defaults
            to this window. Keyword-only.

        Examples
        --------
        Press Install plugin from file in the Plugins dialog and open
        viola.zip.
        """
        parent = parent or self
        title = "Install plugin from file"
        name, _ = QFileDialog.getOpenFileName(
            parent,
            title,
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DownloadLocation,
            ),
            "Alto instrument packs (*.zip *.ZIP)",
        )
        if not name:
            return
        source = Path(name)
        try:
            pack_name = install_pack(
                source,
                folder=database_path().parent / "plugins",
            )
        except (ValueError, OSError) as error:
            QMessageBox.warning(parent, title, str(error))
            return
        message = (
            "<p>Installed "
            f"{escape(pack_name)}"
            ". Restart Alto now to use its exercises?</p>"
        )
        if (
            QMessageBox.question(parent, "Plugin installed", message)
            == QMessageBox.StandardButton.Yes
        ):
            self.restart_app()

    def uninstall_plugin(
        self,
        plugin: InstalledPlugin,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Move a plugin to the system trash after confirming, then restart
        Alto.

        Parameters
        ----------
        plugin : InstalledPlugin
            The plugin selected in the Plugins dialog.
        parent : QWidget or None, default None
            The window that owns the confirmation and messages. Defaults
            to this window. Keyword-only.

        Examples
        --------
        Select Viola Instrument Pack in the Plugins dialog and press
        Uninstall plugin.
        """
        parent = parent or self
        title = "Uninstall plugin"
        message = (
            "<p>Move <b>"
            f"{escape(plugin.title)}"
            "</b> ("
            f"{escape(plugin.path.name)}"
            ") to the system trash?</p>"
            "<p>Selecting a folder moves all its contents. Alto will "
            "restart. Your practice history is kept.</p>"
        )
        if (
            QMessageBox.question(parent, title, message)
            != QMessageBox.StandardButton.Yes
        ):
            return
        lock = QLockFile(str(plugin.path.parent / ".install.lock"))
        if not lock.tryLock(0):
            QMessageBox.warning(
                parent,
                title,
                "Another plugin change is in progress. Try again.",
            )
            return
        try:
            if not plugin.manifest.is_file() or not samestat(
                plugin.snapshot,
                plugin.path.lstat(),
            ):
                QMessageBox.warning(
                    parent,
                    title,
                    (
                        "The installation changed. The list has been "
                        "refreshed; choose the plugin again."
                    ),
                )
                return
            pack = QFile(str(plugin.path))
            if not pack.moveToTrash():
                QMessageBox.warning(
                    parent,
                    title,
                    "Could not move "
                    f"{plugin.path.name}"
                    " to the system trash.\n\n"
                    f"{pack.errorString()}",
                )
                return
        except OSError as error:
            QMessageBox.warning(parent, title, str(error))
            return
        finally:
            lock.unlock()
        self.restart_app(quit_on_failure=True)

    def restart_app(self, *, quit_on_failure: bool = False) -> None:
        """
        Launch a fresh copy of the app, then close this one.

        Parameters
        ----------
        quit_on_failure : bool
            Close after a failed relaunch if an uninstalled pack's
            assets are already gone.

        Examples
        --------
        >>> MainWindow().restart_app()  # doctest: +SKIP
        """
        arguments = (
            [] if updates.is_frozen() else ["-m", "alto"]
        )  # a packaged build is Alto itself, not Python
        started, _ = QProcess.startDetached(sys.executable, arguments)
        if not started:
            message = (
                "Open Alto again to finish uninstalling the plugin."
                if quit_on_failure
                else "Please restart Alto manually."
            )
            QMessageBox.warning(self, "Could not restart Alto", message)
        if started or quit_on_failure:
            QApplication.quit()
