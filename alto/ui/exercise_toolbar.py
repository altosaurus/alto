"""The toolbar above the music in an exercise."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QSize,
    QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QToolTip,
    QWidget,
)

from alto.ui import motion
from alto.ui.colors import CORRECT_ANSWER_COLOR
from alto.ui.icons import (
    BOOK,
    CHECKED_BOX,
    COPY_DETAILS,
    SLIDERS,
    SPEAKER_MUTED,
    SPEAKER_ON,
    set_palette_icon,
    set_svg_icon,
    svg_icon,
)
from alto.ui.midi_input import MidiInput
from alto.ui.widgets import HelpButton, PracticeCounts
from alto.ui.zoom import px

if TYPE_CHECKING:
    from alto.learning.practice_session import PracticeSession


class ExerciseToolbar(QWidget):
    """
    Show practice progress and the controls available for an exercise.

    Attributes
    ----------
    book_btn : QToolButton or None
        Toggles the reference pane for exercises that have a reference.
    copy_btn : QToolButton
        Copies the question on screen for a bug report.

    Examples
    --------
    >>> toolbar = ExerciseToolbar(
    ...     lambda: "Identify the note.",
    ...     has_reference=True,
    ...     has_midi=False,
    ... )
    >>> toolbar.gear.toolTip()
    'Exercise settings'
    >>> toolbar.copy_btn.accessibleName()
    'Copy question details'
    """

    def __init__(
        self,
        instructions: Callable[[], str],
        *,
        has_reference: bool,
        has_midi: bool,
    ) -> None:
        """
        Arrange the exercise controls in one horizontal row.

        Parameters
        ----------
        instructions : callable
            Provide the current exercise instructions when help opens.
        has_reference : bool
            Whether to show the reference pane toggle.
        has_midi : bool
            Whether to offer the MIDI input selector.

        Examples
        --------
        The Back to lesson button starts hidden until a lesson opens
        the exercise.
        """
        super().__init__()
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.lesson_back_button = QPushButton("← Back to lesson")
        self.lesson_back_button.hide()
        row.addWidget(self.lesson_back_button)
        row.addStretch()
        self.queue_counts = PracticeCounts()
        self.queue_counts.hide()
        row.addWidget(self.queue_counts)
        self.score = QLabel()
        row.addWidget(self.score)
        self.help_btn = HelpButton(instructions)
        row.addWidget(self.help_btn)
        self.copy_btn = self._tool_button(
            COPY_DETAILS,
            label="Copy question details",
        )
        self.copy_btn.setCheckable(False)
        row.addWidget(self.copy_btn)
        # After a copy, the button draws the green check's stroke from
        # its short downstroke to the tip, then holds it for a moment.
        self._check_draw = QVariantAnimation(self)
        self._check_draw.setDuration(280)
        self._check_draw.setStartValue(1)
        self._check_draw.setEndValue(19)
        self._check_draw.valueChanged.connect(self._draw_check)
        self._check_hold = QTimer(self)
        self._check_hold.setSingleShot(True)
        self._check_hold.timeout.connect(self._restore_copy_icon)
        self.book_btn = (
            self._tool_button(BOOK, label="Reference")
            if has_reference
            else None
        )
        if self.book_btn is not None:
            row.addWidget(self.book_btn)
        self.midi_input = MidiInput() if has_midi else None
        if self.midi_input is not None:
            row.addWidget(self.midi_input)
        self.sound_btn = QToolButton()
        self.sound_btn.setAutoRaise(True)
        self.sound_btn.setIconSize(QSize(px(24), px(24)))
        row.addWidget(self.sound_btn)
        self.gear = self._tool_button(SLIDERS, label="Exercise settings")
        row.addWidget(self.gear)

    @staticmethod
    def _tool_button(icon: str, *, label: str) -> QToolButton:
        """
        Create the toggle for a side pane.

        Parameters
        ----------
        icon : str
            SVG artwork for the button.
        label : str
            Tooltip and accessible name.

        Returns
        -------
        QToolButton
            A checkable button with the toolbar's icon size.

        Examples
        --------
        Both the settings and reference buttons stay checked while open.
        """
        button = QToolButton()
        set_svg_icon(button, icon)
        button.setIconSize(QSize(px(24), px(24)))
        button.setCheckable(True)
        button.setAutoRaise(True)
        button.setToolTip(label)
        button.setAccessibleName(label)
        return button

    def show_score(self, session: PracticeSession) -> None:
        """
        Display the session's first-attempt score and current streak.

        Parameters
        ----------
        session : PracticeSession
            Current progress in this exercise.

        Examples
        --------
        A fresh session displays a dash until the first graded answer.
        """
        correct, total = session.correct, session.total
        percent = f"{100 * correct / total:.0f}%" if total else "–"
        self.score.setText(
            f"{correct}/{total} ({percent})   streak {session.streak}",
        )

    def show_counts(  # noqa: PLR0917 (Qt signal arguments)
        self,
        counts: tuple[int, int, int] | None,
        current: str | None,
    ) -> None:
        """
        Display the calendar queue counts for this exercise.

        Parameters
        ----------
        counts : tuple[int, int, int] or None
            Review, new, and incorrect card counts, or None outside a
            calendar review.
        current : str or None
            Queue containing the current card.

        Examples
        --------
        >>> toolbar = ExerciseToolbar(
        ...     lambda: "",
        ...     has_reference=False,
        ...     has_midi=False,
        ... )
        >>> toolbar.show_counts((3, 2, 1), "new")
        >>> toolbar.queue_counts.isHidden()
        False
        >>> toolbar.show_counts(None, None)
        >>> toolbar.queue_counts.isHidden()
        True
        """
        if counts is None:
            self.queue_counts.hide()
            return
        self.queue_counts.set_counts(
            counts,
            studying=True,
            current=current,
        )
        self.queue_counts.show()

    def show_copied(self) -> None:
        """
        Confirm a copy with a check on the copy button and "Copied!".

        Examples
        --------
        >>> toolbar = ExerciseToolbar(
        ...     lambda: "",
        ...     has_reference=False,
        ...     has_midi=False,
        ... )
        >>> toolbar.show_copied()
        >>> toolbar.copy_btn.accessibleDescription()
        'Copied!'
        """
        self._check_draw.stop()
        self._check_hold.stop()
        self._draw_check(1)
        self.copy_btn.setAccessibleDescription("Copied!")
        QToolTip.showText(
            self.copy_btn.mapToGlobal(self.copy_btn.rect().bottomLeft()),
            "Copied!",
            self.copy_btn,
        )
        motion.play(self._check_draw)
        motion.start_timer(self._check_hold, delay=1500)

    def _draw_check(self, length: int) -> None:
        """
        Draw the copy confirmation's check up to a stroke length.

        Parameters
        ----------
        length : int
            How much of the check's stroke to draw, out of about 19.

        Examples
        --------
        The first frame shows only the green box and the downstroke.
        """
        drawing = f'<g stroke-dasharray="{length} 24">{CHECKED_BOX}</g>'
        set_palette_icon(
            self.copy_btn,
            lambda _palette: svg_icon(
                drawing,
                color=QColor(CORRECT_ANSWER_COLOR),
            ),
        )

    def _restore_copy_icon(self) -> None:
        """
        Return the copy button to its clipboard after the confirmation.

        Examples
        --------
        >>> toolbar = ExerciseToolbar(
        ...     lambda: "",
        ...     has_reference=False,
        ...     has_midi=False,
        ... )
        >>> toolbar.show_copied()
        >>> toolbar._restore_copy_icon()
        >>> toolbar.copy_btn.accessibleDescription()
        ''
        """
        set_svg_icon(self.copy_btn, COPY_DETAILS)
        self.copy_btn.setAccessibleDescription("")

    def set_sound_enabled(self, enabled: bool) -> None:
        """
        Show the current sound state on the speaker button.

        Parameters
        ----------
        enabled : bool
            Whether application sound is on.

        Examples
        --------
        A muted speaker offers to turn sound back on.
        """
        set_svg_icon(self.sound_btn, SPEAKER_ON if enabled else SPEAKER_MUTED)
        self.sound_btn.setToolTip(
            "Sound on (click to mute)"
            if enabled
            else "Muted (click to unmute)",
        )
        self.sound_btn.setAccessibleName(
            "Sound on" if enabled else "Sound muted",
        )
