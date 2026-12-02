"""Exercise shuffle selection and its workspace controls."""

from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject
from PySide6.QtGui import QColor

from alto.learning.calendar import CALENDAR_SCHEDULERS, DEFAULT_SCHEDULER
from alto.ui.appearance import icons
from alto.ui.appearance.icons import (
    set_svg_icon,
    svg_icon,
)
from alto.ui.appearance.theme import STUDIO
from alto.ui.practice.exercise_page import ExercisePage

if TYPE_CHECKING:
    from alto.exercises.base import Exercise
    from alto.learning import Learner
    from alto.ui.shell.workspace_navigation import WorkspaceNavigation


def next_exercise(
    choices: list[type[Exercise]],
    *,
    current: type[Exercise] | None,
    learner: Learner | None,
) -> type[Exercise] | None:
    """
    Choose a matching exercise, preferring another ready category.

    Returns
    -------
    type of Exercise or None
        The next exercise, or None when the filter has no matches.
    """
    groups: dict[str, list[type[Exercise]]] = {}
    for cls in choices:
        if cls is not current:
            groups.setdefault(cls.category, []).append(cls)
    categories = list(groups)
    random.shuffle(categories)
    if current is not None and current.category in groups:
        categories.remove(current.category)
        categories.append(current.category)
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
            return exercise
    if current in choices:
        return current
    # Opening a matching exercise shows the scheduler's caught-up page.
    return groups[categories[0]][0] if categories else None


class ExerciseShuffle(QObject):
    """Keep shuffle in sync with the workspace and filters."""

    def __init__(self, navigation: WorkspaceNavigation) -> None:
        """Listen for shuffle clicks and requests from practice."""
        super().__init__(navigation)
        self.navigation = navigation
        self.button = navigation.bar.shuffle_button
        navigation.bar.shuffle_toggled.connect(self.refresh)
        navigation.bar.shuffle_clicked.connect(self._clicked)
        navigation.shuffle_requested.connect(self.advance)
        navigation.home.filters_changed.connect(self.refresh)

    def _clicked(self) -> None:
        """Start practice when shuffle is enabled from the catalog."""
        if (
            self.button.isChecked()
            and self.navigation.stack.currentWidget() is self.navigation.home
        ):
            self.advance()

    def choices(self) -> list[type[Exercise]]:
        """
        Collect the exercises included by the current filters.

        Returns
        -------
        list of type of Exercise
            Visible exercise classes in list order.
        """
        return [
            cls
            for cls, item in self.navigation.browser.exercise_rows.items()
            if not item.isHidden()
        ]

    def refresh(self) -> None:
        """Update button state, help text, and answer progression."""
        current = self.navigation.stack.currentWidget()
        on_exercise_grid = (
            current is self.navigation.home
            and self.navigation.home.mode == "exercises"
        )
        self.button.setVisible(
            on_exercise_grid or isinstance(current, ExercisePage),
        )
        active = self.button.isChecked()
        if active:
            icons.set_palette_icon(
                self.button,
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
            set_svg_icon(self.button, icons.SHUFFLE)
        choices = self.choices()
        self.button.setEnabled(active or bool(choices))
        page = self.navigation.exercise_page
        if page is not None:
            page.controller.shuffle_answers = active and choices != [
                type(page.controller.exercise),
            ]
        if active:
            tip = "Turn off exercise shuffle"
        elif choices:
            tip = "Shuffle selected exercises after each answer"
        else:
            tip = "No exercises match your filters"
        self.button.setToolTip(tip)

    def advance(self) -> None:
        """Open the chosen exercise or advance the active one."""
        view = self.navigation.exercise_page
        current = type(view.controller.exercise) if view is not None else None
        selected = next_exercise(
            self.choices(),
            current=current,
            learner=self.navigation.learner,
        )
        if selected is None:
            self.navigation.show_home()
        elif (
            view is not None
            and selected is current
            and self.navigation.stack.currentWidget() is view
        ):
            view.next_question()
        else:
            self.navigation.open_exercise(selected)
