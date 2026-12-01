"""
Shared test setup: one Qt application for the whole run, and settings
and data kept away from the real ones.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterator,
    )
    from pathlib import Path

    from PySide6.QtCore import QCoreApplication


import atexit
import os
import random
import shutil
import tempfile
import time

# Alto saves its settings (QSettings) and its database under the XDG
# folders. Point them at a throwaway folder before
# anything reads them, so no test can read or change the real ones.
_HOME = tempfile.mkdtemp(prefix="alto-tests-")
os.environ["XDG_CONFIG_HOME"] = f"{_HOME}/config"
os.environ["XDG_DATA_HOME"] = f"{_HOME}/data"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
atexit.register(lambda: shutil.rmtree(_HOME, ignore_errors=True))

# Git tells a hook which repository it runs for. A push from a worktree
# sets GIT_DIR, and the tests that make throwaway
# repositories would then run their git commands on Alto's own. Tests
# never run inside a git command, so drop these.
for _name in (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
):
    os.environ.pop(_name, None)

import pytest  # noqa: E402
from PySide6.QtCore import (  # noqa: E402
    QEvent,
    QSettings,
    Qt,
)
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QWidget,
)

from alto import settings  # noqa: E402
from alto.audio import sounds  # noqa: E402
from alto.exercises import REGISTRY  # noqa: E402
from alto.exercises.base import ChoiceExercise  # noqa: E402
from alto.learning import (  # noqa: E402
    Database,
    Learner,
)
from alto.ui import motion  # noqa: E402
from alto.ui.appearance import zoom  # noqa: E402
from alto.ui.diagrams import keyboard_styles  # noqa: E402
from alto.ui.notation import style as notation_style  # noqa: E402


@pytest.fixture(scope="session")
def app() -> QCoreApplication:
    """
    Provide the one Qt application for the whole run.

    Returns
    -------
    QCoreApplication
        The shared application, created on first use.
    """
    pytest.importorskip("PySide6")

    return QApplication.instance() or QApplication([])


def _let_go_of_the_mouse() -> None:
    """
    Release any mouse button that Qt still thinks is held when a test
    ends.

    `QTest.mouseDClick` leaves the button held, and while one is, Qt
    sends no hover events, so a later test that points at a
    button sees it never light up. A button is released over a spare
    window, which is closed again.
    """
    held = QApplication.mouseButtons()
    if held == Qt.MouseButton.NoButton:
        return
    spare = QWidget()
    spare.show()
    for button in (
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.RightButton,
        Qt.MouseButton.MiddleButton,
    ):
        if held & button:
            QTest.mouseRelease(spare, button)
    spare.close()
    spare.deleteLater()


def _close_every_window() -> None:
    """
    Close and delete every window a test left open, so none is torn down
    by Qt after the application is gone.
    """
    if QApplication.instance() is None:
        return
    for widget in QApplication.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def _zoom_at_100() -> Iterator[None]:
    """
    Every test starts at a zoom of 100%, whatever an earlier test chose,
    and leaves the application font as it found it.

    Yields
    ------
    None
        Control, while the test runs.
    """
    app = QApplication.instance()
    font = app.font() if isinstance(app, QApplication) else None
    zoom._percent, zoom._base_font = zoom.DEFAULT, None
    yield
    zoom._percent, zoom._base_font = zoom.DEFAULT, None
    if isinstance(app, QApplication) and font is not None:
        app.setFont(font)


# seconds a test may take, unless it is marked slow; about three times
# the slowest ordinary test on CI
TEST_TIME_LIMIT = 8.0


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Iterator[None]:
    """
    Fail a test that takes longer than `TEST_TIME_LIMIT`, unless it is
    marked `slow` or `perf`, so the suite stays fast.

    Parameters
    ----------
    item : pytest.Item
        The test being run.

    Yields
    ------
    None
        Control, while the test runs.
    """
    start = time.perf_counter()
    result = yield
    took = time.perf_counter() - start
    exempt = any(item.iter_markers(name=name) for name in ("slow", "perf"))
    if took > TEST_TIME_LIMIT and not exempt:
        pytest.fail(
            "The test took "
            f"{took:.1f}"
            " s, over the limit of "
            f"{TEST_TIME_LIMIT:.0f}"
            " s. Let animations finish with "
            "motion.settle() instead of waiting, test less at once, or mark"
            " it @pytest.mark.slow if it must be thorough.",
        )
    return result


@pytest.fixture(autouse=True)
def _instant_motion(request: pytest.FixtureRequest) -> Iterator[None]:
    """
    Run animations and feedback delays instantly, so a test checks what
    the interface does, not how long it takes.

    A test marked `motion` keeps the real durations: it is about the
    animation or the timing itself.

    Parameters
    ----------
    request : pytest.FixtureRequest
        The running test, whose markers say whether it is about motion.

    Yields
    ------
    None
        Control, while the test runs.
    """
    motion.set_instant("motion" not in request.keywords)
    yield
    motion.set_instant(False)


SHARED_SETTINGS = (
    "note_names",
    "intervals",
    "interval_construction",
    "keyboard",
    "keyboard_intervals",
    "construction",
    "arpeggio",
    "chord_construction",
    "chord_identification",
    "keyboard_chords",
    "keyboard_chord_construction",
    "key_signatures",
    "key_construction",
    "order_of_keys",
    "scale_construction",
    "scale_identification",
    "clef_basics",
    "notation",
    "circle",
)


def _default_settings() -> None:
    """
    Put every shared settings object back to its defaults, forget plugin
    exercises' options, and clear the saved settings.

    Each object is reset in place, because screens and panels keep
    references to it.
    """
    for name in SHARED_SETTINGS:
        chosen = getattr(settings, name)
        chosen.__dict__.clear()
        chosen.__dict__.update(type(chosen)().__dict__)
    settings.beat_rhythm_component = "Time signature"
    for prefix, default in settings.DEFAULT_BEAT_NOTE_TYPES.items():
        settings.beat_tuplets[prefix] = False
        settings.beat_note_types[prefix] = default.copy()
    settings.pack_exercises.clear()
    saved = QSettings("alto", "alto")
    saved.clear()
    saved.sync()
    ChoiceExercise.button_settings.cache_clear()


@pytest.fixture(autouse=True)
def _isolated_state() -> Iterator[None]:
    """
    Every test starts with the default exercise settings and no saved
    settings, and sound off.

    The settings are reset before the test as well as after it, so a
    doctest or anything else that ran earlier in the session
    and changed them cannot make a test depend on the order it runs in.
    After the test, the keyboard style, the notation font,
    the baritone clef and the theme go back to how they were too, since
    tests that run in several processes meet each other's
    leftovers in an order no one chose.

    Yields
    ------
    None
        Control, while the test runs with fresh settings.
    """
    _default_settings()
    muted = sounds.enabled
    sounds.enabled = False
    app = QApplication.instance()
    look = (
        (app.styleSheet(), QPalette(app.palette()))
        if isinstance(app, QApplication)
        else None
    )
    yield
    _close_every_window()
    if isinstance(app, QApplication):
        _let_go_of_the_mouse()
    sounds.enabled = muted
    if (
        isinstance(app, QApplication)
        and look is not None
        and app.styleSheet() != look[0]
    ):
        app.setStyleSheet(
            look[0],
        )  # a test that applied a theme leaves the next one the look it found
        app.setPalette(look[1])

    # noinspection PyProtectedMember
    notation_style._current = notation_style.BY_KEY[notation_style.DEFAULT]
    # noinspection PyProtectedMember
    notation_style._baritone = notation_style.DEFAULT_BARITONE

    keyboard_styles._current = keyboard_styles.BY_KEY[keyboard_styles.DEFAULT]
    # noinspection PyProtectedMember
    keyboard_styles._custom.clear()
    # noinspection PyProtectedMember
    keyboard_styles._custom.update(keyboard_styles.DEFAULT_CUSTOM)
    _default_settings()


@pytest.fixture
def practiced_learner() -> Callable[..., Learner]:
    """
    Provide a function that makes a profile with answers spread over the
    last `days` days, some wrong first and some slow.

    Returns
    -------
    Callable[..., Learner]
        A function that builds a learner with a history of answers.
    """

    def make(
        days: int = 120,
        *,
        name: str = "Ada",
        db: Database | None = None,
    ) -> Learner:
        """
        Build a learner with a history of answers spread over the past
        days.

        Parameters
        ----------
        days : int
            How many days back the history starts.
        name : str
            The profile's name.
        db : Database or None
            The database to use; a new in-memory one if None.

        Returns
        -------
        Learner
            The learner, with answers recorded every third day.
        """
        db = db or Database()
        learner = Learner(db, profile=db.add_profile(name))
        rng, now = random.Random(3), time.time()
        for day in range(days, -1, -3):
            for _ in range(rng.randint(2, 6)):
                ex = rng.choice(REGISTRY)()
                q = ex.generate(rng)
                at = now - day * 86400.0 - rng.randint(0, 3000)
                if rng.random() < 0.4:
                    learner.record(
                        ex,
                        question=q,
                        answer="wrong",
                        correct=False,
                        attempt_no=1,
                        seconds=rng.uniform(1, 9),
                        now=at,
                    )
                    learner.record(
                        ex,
                        question=q,
                        answer=q.answer,
                        correct=True,
                        attempt_no=2,
                        seconds=2.0,
                        now=at + 5,
                    )
                else:
                    learner.record(
                        ex,
                        question=q,
                        answer=q.answer,
                        correct=True,
                        attempt_no=1,
                        seconds=rng.uniform(0.5, 12),
                        now=at,
                    )
        return learner

    return make


@pytest.fixture(autouse=True)
def _close_databases(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """
    Close every database a test opened, so none is left for the garbage
    collector to report as unclosed.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Replaces settings, functions or attributes for the length of the
        test.

    Yields
    ------
    None
        Control, while the test runs; every database opened meanwhile is
        closed afterwards.
    """
    opened = []
    original = Database.__init__

    def tracking(
        self: Database,
        *args: str | Path,
        **kwargs: str | Path,
    ) -> None:
        """
        Open a database as usual, and remember it so it can be closed
        after the test.

        Parameters
        ----------
        self : Database
            The database being opened.
        args : str or Path
            The positional arguments of `Database`.
        kwargs : str or Path
            The keyword arguments of `Database`.
        """
        # noinspection PyTypeChecker
        original(self, *args, **kwargs)
        opened.append(self)

    monkeypatch.setattr(Database, "__init__", tracking)
    yield
    for db in opened:
        db.close()  # closing twice is harmless
