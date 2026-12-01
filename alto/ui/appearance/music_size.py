"""
Music size: how large the music of a question is drawn.

The size is a percentage of the size a staff is built at, 140 by
default, and applies on top of the zoom. It scales the staves of a
question: the space between the staff lines, and with it the clefs,
notes and signs, and the room around them. The choice is saved, and
every question on screen follows a change at once.

Examples
--------
>>> percent()
140
>>> factor()
1.4
"""

from __future__ import annotations

from PySide6.QtCore import (
    QObject,
    Signal,
)

from alto.ui.store import (
    int_value,
    store,
)

SETTING = "ui/musicSize"
DEFAULT = 140
MINIMUM = 50
MAXIMUM = 200
STEP = 10


class _Signals(QObject):
    """
    Tell the questions on screen that the music size changed.

    Attributes
    ----------
    changed : Signal
        Emitted with the new percentage after it changes.

    Examples
    --------
    >>> signals.changed.emit(120)
    True
    """

    changed = Signal(int)


signals = _Signals()


def percent() -> int:
    """
    Give the saved size of a question's music.

    Returns
    -------
    int
        The percentage, from `MINIMUM` to `MAXIMUM`.

    Examples
    --------
    >>> percent()
    140
    """
    saved = int_value(store(), key=SETTING, default=DEFAULT)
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
    >>> factor()
    1.4
    """
    return percent() / 100


def set_percent(value: int) -> bool:
    """
    Save a new size for a question's music and tell the questions.

    Parameters
    ----------
    value : int
        The percentage; it is kept from `MINIMUM` to `MAXIMUM`.

    Returns
    -------
    bool
        True if the size changed, False if it was already that size.

    Examples
    --------
    >>> set_percent(150)
    True
    >>> percent(), factor()
    (150, 1.5)
    >>> set_percent(999), percent()
    (True, 200)
    >>> set_percent(DEFAULT)
    True
    >>> set_percent(DEFAULT)
    False
    """
    chosen = min(max(value, MINIMUM), MAXIMUM)
    if chosen == percent():
        return False
    store().setValue(SETTING, chosen)
    signals.changed.emit(chosen)
    return True
