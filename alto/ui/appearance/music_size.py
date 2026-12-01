"""
Music size: how large the music of a question is drawn.

The size is a percentage of the size a staff is built at, and applies
on top of the zoom. It scales the staves of a question: the space
between the staff lines, and with it the clefs, notes and signs, and
the room around them.

By default it is automatic: the main window reports its height, and
the music is drawn as large as fits it, so that every exercise, with
its answer and self-grading buttons, shows without scrolling. A size
chosen in Settings is saved and used instead. Every question on screen
follows a change at once.

Examples
--------
>>> automatic()
True
>>> fitted_percent(960), fitted_percent(820), fitted_percent(500)
(140, 100, 80)
"""

from __future__ import annotations

import math

from PySide6.QtCore import (
    QObject,
    Signal,
)

from alto.ui.appearance import zoom
from alto.ui.store import (
    int_value,
    store,
)

SETTING = "ui/musicSize"
# the saved value for an automatic size; no saved value means the same
AUTOMATIC = 0
MINIMUM = 50
MAXIMUM = 200
STEP = 10
# the automatic size: at a zoom of 100%, the tallest exercise needs a
# window this many pixels tall, plus FIT_PER_PERCENT for each percent
# of music size (measured with self-grading buttons showing)
FIT_FIXED, FIT_PER_PERCENT = 490, 3.2
# the automatic size stays within these, so the music is never too
# small to read; below FIT_MINIMUM the page scrolls instead
FIT_MINIMUM, FIT_MAXIMUM = 80, 140


def fitted_percent(height: int) -> int:
    """
    Give the largest music size that fits a window of this height.

    Parameters
    ----------
    height : int
        The window's height in pixels.

    Returns
    -------
    int
        A step of `STEP`, from `FIT_MINIMUM` to `FIT_MAXIMUM`.

    Examples
    --------
    >>> fitted_percent(938), fitted_percent(937)
    (140, 130)
    >>> fitted_percent(5000), fitted_percent(0)
    (140, 80)
    """
    room = (height / zoom.factor() - FIT_FIXED) / FIT_PER_PERCENT
    fitted = math.floor(room / STEP) * STEP
    return min(max(fitted, FIT_MINIMUM), FIT_MAXIMUM)


class _Signals(QObject):
    """
    Tell the questions on screen that the music size changed, and keep
    the size that fits the main window.

    Attributes
    ----------
    changed : Signal
        Emitted with the new percentage after it changes.
    fitted : int
        The automatic size for the main window's height; `FIT_MAXIMUM`
        until a window reports it.

    Examples
    --------
    >>> signals.changed.emit(120)
    True
    """

    changed = Signal(int)

    def __init__(self) -> None:
        """
        Start with the largest automatic size.

        Examples
        --------
        >>> _Signals().fitted == FIT_MAXIMUM
        True
        """
        super().__init__()
        self.fitted = FIT_MAXIMUM


signals = _Signals()


def automatic() -> bool:
    """
    Tell whether the music size follows the window.

    Returns
    -------
    bool
        True unless a size was chosen in Settings.

    Examples
    --------
    >>> _ = set_percent(120)
    >>> automatic()
    False
    >>> _ = set_automatic()
    >>> automatic()
    True
    """
    return int_value(store(), key=SETTING, default=AUTOMATIC) == AUTOMATIC


def percent() -> int:
    """
    Give the size of a question's music.

    Returns
    -------
    int
        The size that fits the window when automatic, otherwise the
        chosen one, from `MINIMUM` to `MAXIMUM`.

    Examples
    --------
    >>> _ = set_percent(120)
    >>> percent()
    120
    >>> _ = set_automatic()
    >>> percent() == signals.fitted
    True
    """
    if automatic():
        return signals.fitted
    saved = int_value(store(), key=SETTING, default=AUTOMATIC)
    return min(max(saved, MINIMUM), MAXIMUM)


def factor() -> float:
    """
    Give the music size as a multiplier.

    Returns
    -------
    float
        1.0 at 100%.

    Examples
    --------
    >>> factor() == percent() / 100
    True
    """
    return percent() / 100


def _changed(before: int) -> bool:
    """
    Tell the questions if the size is no longer `before`.

    Parameters
    ----------
    before : int
        The percentage before the change.

    Returns
    -------
    bool
        True if the size changed.

    Examples
    --------
    >>> _changed(percent())
    False
    """
    now = percent()
    if now == before:
        return False
    signals.changed.emit(now)
    return True


def set_percent(value: int) -> bool:
    """
    Choose a fixed size for a question's music and tell the questions.

    Parameters
    ----------
    value : int
        The percentage; it is kept from `MINIMUM` to `MAXIMUM`.

    Returns
    -------
    bool
        True if the choice changed, False if that size was already
        chosen.

    Examples
    --------
    >>> set_percent(150)
    True
    >>> percent(), factor()
    (150, 1.5)
    >>> set_percent(999), percent()
    (True, 200)
    >>> set_percent(200)
    False
    >>> set_automatic()
    True
    """
    chosen = min(max(value, MINIMUM), MAXIMUM)
    if not automatic() and chosen == percent():
        return False
    before = percent()
    store().setValue(SETTING, chosen)
    _changed(before)
    return True


def set_automatic() -> bool:
    """
    Let the music size follow the window again.

    Returns
    -------
    bool
        True if a fixed size had been chosen.

    Examples
    --------
    >>> _ = set_percent(120)
    >>> set_automatic(), set_automatic()
    (True, False)
    """
    if automatic():
        return False
    before = percent()
    store().remove(SETTING)
    _changed(before)
    return True


def fit_window(height: int) -> bool:
    """
    Fit the automatic size to the main window's height.

    Parameters
    ----------
    height : int
        The window's height in pixels.

    Returns
    -------
    bool
        True if the music on screen changed size.

    Examples
    --------
    >>> fit_window(820)
    True
    >>> percent()
    100
    >>> fit_window(830)
    False
    >>> fit_window(960)
    True
    """
    before = percent()
    signals.fitted = fitted_percent(height)
    return _changed(before)
