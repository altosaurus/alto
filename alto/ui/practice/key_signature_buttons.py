"""Choose a key signature by accidental count."""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QKeyEvent, QWheelEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from alto.theory.scales import format_key_signature
from alto.ui.appearance.zoom import px

MAX_ACCIDENTALS = 7
PICKER_WIDTH = 440


class KeySignatureButtons(QWidget):
    """Choose zero, one to seven sharps, or one to seven flats."""

    changed = Signal(int)
    clicked = Signal()

    def __init__(self, *, scale: float = 1.0) -> None:
        """Arrange both rows around the shared natural button."""
        super().__init__()
        self.value = 0
        self._wheel = 0
        self.buttons: dict[int, QPushButton] = {}
        self._width = px(PICKER_WIDTH * scale)
        self.setMaximumWidth(self._width)
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed,
        )
        self.setAccessibleName("Key signature")
        self.setAccessibleDescription(
            "Choose sharps in the upper row, flats in the lower row, "
            "or the natural sign for no accidentals.",
        )
        self.setStyleSheet(
            "QPushButton { padding: 0; }"
            "QPushButton:checked:disabled { background: palette(highlight);"
            " color: palette(highlighted-text); }",
        )
        grid = QGridLayout(self)
        grid.setContentsMargins(0, px(8 * scale), 0, px(8 * scale))
        grid.setHorizontalSpacing(px(6 * scale))
        grid.setVerticalSpacing(px(10 * scale))
        symbol_font = self.font()
        symbol_font.setPixelSize(px(24 * scale))
        counts = range(1, MAX_ACCIDENTALS + 1)
        for count in (0, *counts, *(-n for n in counts)):
            button = QPushButton(str(abs(count)) if count else "♮")
            button.setAccessibleName(format_key_signature(count))
            button.setAutoDefault(False)
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFixedHeight(px(40 * scale))
            button.setMinimumWidth(px(22 * scale))
            button.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Fixed,
            )
            button.clicked.connect(partial(self._choose, count))
            self.buttons[count] = button
            if count:
                grid.addWidget(button, int(count < 0), abs(count))
            else:
                button.setFont(symbol_font)
                grid.addWidget(button, 0, 0, 2, 1)
        for column in range(MAX_ACCIDENTALS + 1):
            grid.setColumnStretch(column, 1)
        for row, (symbol, label) in enumerate(
            (("♯", "Sharps"), ("♭", "Flats")),
        ):
            sign = QLabel(symbol)
            sign.setFont(symbol_font)
            sign.setAccessibleName(label)
            sign.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(sign, row, MAX_ACCIDENTALS + 1)
        self.buttons[0].setChecked(True)

    def sizeHint(self) -> QSize:
        """
        Return the preferred size of the two rows.

        Returns
        -------
        QSize
            Standard exercise width and the layout's preferred height.
        """
        return QSize(self._width, super().sizeHint().height())

    @property
    def locked(self) -> bool:
        """Whether grading has suspended input."""
        return not self.isEnabled()

    @locked.setter
    def locked(self, locked: bool) -> None:
        self.setEnabled(not locked)

    def _choose(self, value: int) -> None:
        """Show and submit the activated signature."""
        self.set_value(value)
        self.clicked.emit()

    def set_value(self, value: int) -> None:
        """Update the staff when the selected count changes."""
        value = max(-MAX_ACCIDENTALS, min(MAX_ACCIDENTALS, value))
        self.buttons[value].setChecked(True)
        if value != self.value:
            self.value = value
            self.changed.emit(value)

    def reset(self) -> None:
        """Clear feedback and select the natural button."""
        self.buttons[self.value].setStyleSheet("")
        self.locked = False
        self._wheel = 0
        self.set_value(0)

    def move_selection(self, name: str) -> bool:
        """
        Adjust the selection with an arrow key or Home.

        Parameters
        ----------
        name : str
            Lowercase name of the pressed key.

        Returns
        -------
        bool
            Whether the picker handled the key.
        """
        if self.locked:
            return False
        if name in ("up", "right"):
            self.set_value(self.value + 1)
        elif name in ("down", "left"):
            self.set_value(self.value - 1)
        elif name == "home":
            self.set_value(0)
        else:
            return False
        return True

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Handle the same selection keys as the exercise shortcuts."""
        name = Qt.Key(event.key()).name.removeprefix("Key_").lower()
        if not self.move_selection(name):
            super().keyPressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Move one accidental per full wheel notch."""
        event.accept()
        if not self.locked:
            self._wheel += event.angleDelta().y()
            steps = int(self._wheel / 120)
            self._wheel -= steps * 120
            self.set_value(self.value + steps)
