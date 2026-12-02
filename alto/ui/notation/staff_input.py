"""
The staffs you click to place notes or a clef.

One note for the note construction exercise, a row of them for scale
construction, and a clef for the clef exercise.

Examples
--------
>>> staff = StaffInput()
>>> staff.accidental is None and not staff.locked
True
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from PySide6.QtCore import (
    QEvent,
    QPointF,
    QRectF,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from alto.exercises.base import Question
from alto.settings import (
    CLEF_SYMBOL_NAMES,
    RANGE_LIMITS,
)
from alto.theory.key_signatures import written_signature
from alto.theory.pitch import (
    Note,
    key_accidental,
)
from alto.ui import motion
from alto.ui.appearance.colors import blend
from alto.ui.notation import current as current_style
from alto.ui.notation import engraving
from alto.ui.notation.staff import (
    BOTTOM_LINE,
    KEY_OFFSET,
    KEY_STEP,
    MAX_STEP,
    MIDDLE_C,
    SYMBOL_CLEF,
    StaffWidget,
    draw_signature_sign,
)

WHEEL_NOTCH = 120  # the angle delta of one notch of a mouse wheel
MAX_ACCIDENTALS = 7  # a key signature has at most seven sharps or flats
PREVIEW = QColor(
    53,
    132,
    228,
    170,
)  # the note that follows the pointer
SELECTED = QColor(
    53,
    132,
    228,
)  # the note of a chord that the signs change
FLASH = QColor(
    255,
    149,
    0,
)  # a note whose sign just changed, fading back to `SELECTED`
FLASH_MS = 400
REMOVE_HOVER = QColor(
    214,
    57,
    57,
)  # the × beside the selected note, under the pointer


class StaffInput(StaffWidget):
    """
    A single staff you click to place a note, or place a note on with
    the keyboard.

    The note snaps to the nearest line or space and follows the pointer
    until you click. Without the mouse, a caret marks
    the note that would be placed: `move_cursor` and `jump_to_letter`
    move it, and `place_caret` places it.

    Attributes
    ----------
    placed : Signal
        Emitted with the `Note` when you click, using the current
        `accidental`.
    accidental_cycled : Signal
        Emitted on a right click: the owner steps through natural, sharp
        and flat.
    caret_moved : Signal
        Emitted when the caret moves.
    accidental : int or None
        The sign you chose (-1 flat, 0 natural, 1 sharp); None follows
        the key signature.
    locked : bool
        Ignore the mouse (while feedback is showing).
    caret : int or None
        The staff step of the note that the keyboard would place, as
        `Note.diatonic` counts them; None until the keyboard
        or a click has put it somewhere. Once it has a place the note is
        shown in the preview color while the pointer is
        away.

    Examples
    --------
    >>> staff = StaffInput()
    >>> staff.reset("treble", key=0)
    >>> staff.resize(400, 300)
    >>> str(
    ...     staff.note_at(
    ...         staff.staff_bottoms()["treble"]
    ...     )
    ... )  # the bottom line of the treble staff
    'E4'
    """

    placed = Signal(object)
    accidental_cycled = (
        Signal()
    )  # right click: the owner steps through natural, sharp and flat
    caret_moved = Signal()  # the keyboard moved the note that would be placed

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Create the staff.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the staff.

        Examples
        --------
        >>> StaffInput().hasMouseTracking()
        True
        """
        super().__init__(parent, max_step=MAX_STEP)
        self.placement: Question | None = None
        self.accidental: int | None = (
            # the sign you chose (-1 flat, 0 natural, +1 sharp); None
            # follows the key signature
            None
        )
        self.locked = False  # ignore the mouse (while feedback is showing)
        self.caret: int | None = (
            None  # the staff step of the note that the keyboard would place
        )
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def reset(
        self,
        clef: str,
        *,
        key: int = 0,
        caption: str = "",
        placement: Question | None = None,
    ) -> None:
        """
        Clear the staff for a new question, drawing a key signature.

        Parameters
        ----------
        clef : str
            The clef to draw.
        key : int, default 0
            The key signature: that many sharps if positive, flats if
            negative. Keyword-only.
        caption : str, default ""
            Text to write under the staff. Keyword-only.
        placement : Question or None
            Written placement question with an optional fixed starting
            note.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.accidental, staff.locked = 1, True
        >>> staff.reset("bass", key=-2)
        >>> (
        ...     staff.accidental is None,
        ...     staff.locked,
        ...     staff.key,
        ... )
        (True, False, -2)
        """
        self.accidental, self.locked, self.caret = None, False, None
        self.placement = placement
        columns = placement.placement_columns(None) if placement else []
        self.given_note = columns[0][0] if columns else None
        self.interval_voices = self.given_note is not None
        self.column_colors.clear()
        self.note_colors.clear()
        self.show_notes(
            columns,
            clef=clef,
            key=key,
            caption=caption,
            value=placement.value if placement else "whole",
        )

    def note_at(self, y: float) -> Note:
        """
        Return the note on the line or space nearest to a height on the
        staff.

        The note is kept within five ledger lines of the staff. On a
        grand staff, a click in the upper half is on the treble
        staff and the lower half on the bass staff.

        Parameters
        ----------
        y : float
            The height in the widget, in pixels from the top.

        Returns
        -------
        Note
            The note, with the chosen accidental or, if none is chosen,
            the one the key signature gives it.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset(
        ...     "treble", key=1
        ... )  # G major: F is sharp
        >>> staff.resize(400, 300)
        >>> bottom = staff.staff_bottoms()["treble"]
        >>> str(
        ...     staff.note_at(
        ...         bottom - 3 * staff.GAP / 2
        ...     )
        ... )  # three steps above E4
        'A4'
        >>> str(
        ...     staff.note_at(bottom - staff.GAP / 2)
        ... )  # one step above E4: F, sharp in this key
        'F♯4'
        """
        gap, bottoms = self.GAP, self.staff_bottoms()
        if self.clef == "grand":
            # halfway between middle C as written on the treble staff
            # and the B below it on the bass staff
            top_bottom, bass_bottom = bottoms["treble"], bottoms["bass"]
            c4 = top_bottom - (MIDDLE_C - BOTTOM_LINE["treble"]) * gap / 2
            b3 = bass_bottom - (MIDDLE_C - 1 - BOTTOM_LINE["bass"]) * gap / 2
            if y <= (c4 + b3) / 2:
                diatonic = max(
                    BOTTOM_LINE["treble"]
                    + round((top_bottom - y) / (gap / 2)),
                    MIDDLE_C,
                )
            else:
                diatonic = min(
                    BOTTOM_LINE["bass"] + round((bass_bottom - y) / (gap / 2)),
                    MIDDLE_C - 1,
                )
        else:
            diatonic = BOTTOM_LINE[self.clef] + round(
                (bottoms[self.clef] - y) / (gap / 2),
            )
        return self.note_for(diatonic)

    def note_for(self, diatonic: int) -> Note:
        """
        Return the note on a staff step, with the chosen sign or the one
        the key signature gives it.

        The step is kept within five ledger lines of the staff, as
        clicking is.

        Parameters
        ----------
        diatonic : int
            The staff step, as `Note.diatonic` counts them.

        Returns
        -------
        Note
            The note.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset(
        ...     "treble", key=1
        ... )  # G major: F is sharp
        >>> str(
        ...     staff.note_for(
        ...         Note.parse("F4").diatonic
        ...     )
        ... )
        'F♯4'
        >>> staff.accidental = 0
        >>> str(
        ...     staff.note_for(
        ...         Note.parse("F4").diatonic
        ...     )
        ... )
        'F4'
        """
        low, high = RANGE_LIMITS[self.clef]
        diatonic = min(max(diatonic, low), high)
        accidental = (
            self.accidental
            if self.accidental is not None
            else key_accidental(diatonic % 7, count=self.key)
        )
        return Note.from_diatonic(diatonic, accidental=accidental)

    def caret_start(self) -> int:
        """
        Return the staff step the caret starts from, when the keyboard
        first moves it.

        Returns
        -------
        int
            The middle line of the staff, or middle C on a grand staff.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> str(Note.from_diatonic(staff.caret_start()))
        'B4'
        >>> staff.reset("grand")
        >>> str(Note.from_diatonic(staff.caret_start()))
        'C4'
        """
        return MIDDLE_C if self.clef == "grand" else BOTTOM_LINE[self.clef] + 4

    def caret_note(self) -> Note | None:
        """
        Return the note that the keyboard would place.

        Returns
        -------
        Note or None
            The note at the caret, with the chosen sign; None if the
            caret has not been put anywhere.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("bass")
        >>> staff.caret_note() is None
        True
        >>> staff.move_cursor(0)
        >>> str(staff.caret_note())
        'D3'
        """
        return None if self.caret is None else self.note_for(self.caret)

    def move_cursor(self, steps: int) -> None:
        """
        Move the caret up (positive) or down (negative) by staff steps,
        and show the note there.

        The first move starts from `caret_start`. The caret stays within
        the furthest ledger lines.

        Parameters
        ----------
        steps : int
            How many lines and spaces to move; 7 is an octave.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> staff.move_cursor(1)
        >>> str(staff.caret_note())
        'C5'
        >>> staff.move_cursor(-7)
        >>> str(staff.caret_note())
        'C4'
        >>> staff.move_cursor(
        ...     -500
        ... )  # no further than the ledger lines go
        >>> staff.caret == RANGE_LIMITS["treble"][0]
        True
        """
        low, high = RANGE_LIMITS[self.clef]
        here = self.caret if self.caret is not None else self.caret_start()
        self.caret = min(max(here + steps, low), high)
        self.show_note(self.caret_note(), color=PREVIEW)
        self.caret_moved.emit()

    def jump_to_letter(self, letter: int) -> None:
        """
        Move the caret to the nearest note with a letter name, above or
        below where it is.

        Parameters
        ----------
        letter : int
            The letter, counting from C as 0: D is 1, E is 2, F is 3, G
            is 4, A is 5 and B is 6.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> staff.move_cursor(0)  # B4, the middle line
        >>> staff.jump_to_letter(0)
        >>> str(
        ...     staff.caret_note()
        ... )  # the nearest C is the one just above
        'C5'
        >>> staff.jump_to_letter(4)
        >>> str(
        ...     staff.caret_note()
        ... )  # and the nearest G is the one just below
        'G4'
        """
        low, high = RANGE_LIMITS[self.clef]
        here = self.caret if self.caret is not None else self.caret_start()
        reachable = [d for d in range(low, high + 1) if d % 7 == letter]
        self.caret = min(
            reachable,
            key=lambda d: (abs(d - here), -d),
        )  # a tie goes to the higher note
        self.show_note(self.caret_note(), color=PREVIEW)
        self.caret_moved.emit()

    def place_caret(self) -> None:
        """
        Place the note at the caret, as a click would.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> placed = []
        >>> _ = staff.placed.connect(placed.append)
        >>> # the first press places the note at the start
        >>> staff.place_caret()
        >>> [str(n) for n in placed]
        ['B4']
        """
        if self.locked:
            return
        caret = self.caret_start() if self.caret is None else self.caret
        self.caret = caret
        note = self.note_for(caret)
        self.show_note(note)  # solid black: the note you placed
        self.placed.emit(note)

    def show_note(
        self,
        note: Note | None,
        *,
        color: QColor | None = None,
    ) -> None:
        """
        Draw a single note on the staff, or clear it.

        Parameters
        ----------
        note : Note or None
            The note to draw; None clears the staff.
        color : QColor or None, default None
            The color to draw it in; the notation's own ink if None.
            Keyword-only.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.show_note(Note.parse("C4"))
        >>> len(staff.columns)
        1
        >>> staff.show_note(None)
        >>> staff.columns
        []
        """
        self.columns = (
            self.placement.placement_columns(note)
            if self.placement
            else [[note]]
            if note
            else []
        )
        self.note_color = QColor(color) if color else None
        self.update()

    def refresh_preview(self) -> None:
        """
        Redraw the note that would be placed, for example after the
        accidental changes.

        It is the pointer's note while the pointer is over the staff,
        and otherwise the note at the caret, once the keyboard
        has put the caret somewhere.

        Examples
        --------
        >>> staff = StaffInput()
        >>> # the pointer is not over the staff, and there is no caret:
        >>> # nothing to redraw
        >>> staff.refresh_preview()
        >>> staff.columns
        []
        >>> staff.reset("treble")
        >>> staff.move_cursor(0)
        >>> len(staff.columns)  # the note at the caret
        1
        """
        if self.locked:
            return
        if self.underMouse():
            self.show_note(
                self.note_at(self.mapFromGlobal(self.cursor().pos()).y()),
                color=PREVIEW,
            )
        elif self.caret is not None:
            self.show_note(self.caret_note(), color=PREVIEW)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Show the note under the pointer, in a lighter color.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> staff.resize(400, 300)
        >>> from PySide6.QtCore import QPointF
        >>> point = QPointF(
        ...     50, staff.staff_bottoms()["treble"]
        ... )
        >>> staff.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> str(staff.columns[0][0])
        'E4'
        """
        if not self.locked:
            self.show_note(self.note_at(event.position().y()), color=PREVIEW)

    def leaveEvent(self, event: QEvent) -> None:
        """
        Remove the pointer's note when the pointer leaves the staff,
        showing the note at the caret instead if there is one.

        Parameters
        ----------
        event : QEvent
            The leave event.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.show_note(Note.parse("C4"))
        >>> staff.leaveEvent(QEvent(QEvent.Type.Leave))
        >>> staff.columns
        []
        """
        if not self.locked:
            self.show_note(self.caret_note(), color=PREVIEW)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Place the note on a left click, or step through the accidentals
        on a right click.

        Parameters
        ----------
        event : QMouseEvent
            The mouse press. Nothing happens while the staff is locked.

        Examples
        --------
        >>> staff = StaffInput()
        >>> staff.reset("treble")
        >>> staff.resize(400, 300)
        >>> placed = []
        >>> _ = staff.placed.connect(placed.append)
        >>> from PySide6.QtCore import QPointF
        >>> point = QPointF(
        ...     50, staff.staff_bottoms()["treble"]
        ... )
        >>> staff.mousePressEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseButtonPress,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.LeftButton,
        ...         Qt.MouseButton.LeftButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> [str(n) for n in placed]
        ['E4']
        """
        if event.button() == Qt.MouseButton.RightButton and not self.locked:
            self.accidental_cycled.emit()
        elif event.button() == Qt.MouseButton.LeftButton and not self.locked:
            note = self.note_at(event.position().y())
            # a click leaves nothing behind: the keyboard starts afresh
            self.caret = None
            self.show_note(note)  # solid black: the note you placed
            self.placed.emit(note)


class ScaleInput(StaffInput):
    """
    A staff you click to place the notes of a scale one after another,
    left to right, and then, if asked, its steps.

    A stacked staff places the notes of a chord instead: every note goes
    in the same column, in any order. Its lowest notes may be given,
    without their signs. The note the pointer would place is previewed
    on an empty line or space, and a right click or the wheel there
    steps its sign before a click places it. A click on a note selects
    it, a click on the selected note lets go of it, and a right click or
    the wheel on a note selects it and steps its sign. The sign buttons
    and keys change the selected note's sign, or the next note's when
    none is selected. A selected note that was placed has a × beside
    it, which removes it. The caret selects a note it moves onto.

    The next note follows the pointer, snapped to a line or space, in
    the place it will take. Each click puts it there and
    moves on to the next place. The places are all drawn from the start,
    so the notes do not move as more are placed.

    When steps are asked for, once all the notes are placed two lines
    rise from each pair of neighboring notes to a point
    above them (a wedge). The step to be marked next is shown there, in
    the preview color, as "W" (whole) or "H" (half).
    The mouse wheel or a right click changes it, and a left click marks
    it and moves on to the next pair.

    Attributes
    ----------
    notes_changed : Signal
        Emitted when a note or a step is placed or taken back.
    step_selected : Signal
        Emitted with "W" or "H" when the step to be marked next changes.
    accidental_stepped : Signal
        Emitted with 1 or -1 for each notch of the mouse wheel while
        notes are placed: the owner moves on to the next sign
        (1) or back to the one before (-1).
    target_changed : Signal
        Emitted when another note of a chord is selected, or none:
        `accidental` is then that note's sign.
    sign_changed : Signal
        Emitted with a chord's note after its sign changes, to be heard.
    notes : list of Note
        The notes placed so far, left to right.
    steps : list of str
        The steps marked so far, each "W" or "H".
    slots : int
        How many notes the scale has.
    with_steps : bool
        Whether the steps are asked for too.
    stacked : bool
        Whether the notes form a chord in one column.
    given : list of Note
        Notes of the chord already on the staff, drawn in the staff's
        ink; the learner places the others and may change their signs.
    focus : Note or None
        The selected note of a chord, which the signs change, drawn in
        `SELECTED`; None when no note is selected.
    pending_step : str
        The step that a left click would mark next, "W" or "H".

    Examples
    --------
    >>> from PySide6.QtCore import QPointF
    >>> staff = ScaleInput()
    >>> staff.reset_scale("treble", slots=8)
    >>> staff.resize(600, 300)
    >>> point = QPointF(
    ...     50, staff.staff_bottoms()["treble"]
    ... )
    >>> staff.mousePressEvent(
    ...     QMouseEvent(
    ...         QEvent.Type.MouseButtonPress,
    ...         point,
    ...         point,
    ...         Qt.MouseButton.LeftButton,
    ...         Qt.MouseButton.LeftButton,
    ...         Qt.KeyboardModifier.NoModifier,
    ...     )
    ... )
    >>> (
    ...     [str(n) for n in staff.notes],
    ...     len(staff.columns),
    ... )
    (['E4'], 8)
    """

    notes_changed = Signal()
    step_selected = Signal(str)
    accidental_stepped = Signal(int)
    target_changed = Signal()
    sign_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Create the staff.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the staff.

        Examples
        --------
        >>> ScaleInput().notes
        []
        """
        super().__init__(parent)
        self.notes: list[Note] = []
        self.steps: list[str] = []
        self.slots = 8
        self.with_steps = False
        self.stacked = False
        self.given: list[Note] = []
        self.focus: Note | None = None
        # a chord's given and placed notes before each change, for Undo
        self._history: list[tuple[list[Note], list[Note]]] = []
        self._hover: Note | None = None  # the pointer's or caret's note
        self._next: int | None = None  # the next note's sign, if any
        self._over_remove = False  # the pointer is on the ×
        self.pending_step = "W"
        self._wheel = 0  # the part of a wheel notch not yet used
        # a selected note whose sign changes flashes, then settles
        self._flash = QVariantAnimation(self)
        self._flash.setDuration(FLASH_MS)
        self._flash.setStartValue(0.0)
        self._flash.setEndValue(1.0)
        self._flash.valueChanged.connect(lambda _: self._redraw(self._hover))
        self.caret_moved.connect(self._select_at_caret)

    def reset_scale(
        self,
        clef: str,
        *,
        slots: int,
        caption: str = "",
        with_steps: bool = False,
        key: int = 0,
        stacked: bool = False,
        given: Sequence[Note] = (),
        subcaption: str = "",
    ) -> None:
        """
        Clear the staff for a new scale: a staff with room for its
        notes, and the key signature it is to have.

        Parameters
        ----------
        clef : str
            The clef to draw.
        slots : int
            How many notes the scale has. Keyword-only.
        caption : str, default ""
            The name of the scale, written under the staff.
            Keyword-only.
        with_steps : bool, default False
            Also ask for the steps between the notes. Keyword-only.
        key : int, default 0
            The key signature drawn on the staff: that many sharps if
            positive, flats if negative. It is the staff's, not
            the scale's: a note placed without a sign takes the sign the
            signature gives its letter. Keyword-only.
        stacked : bool, default False
            Place the notes as a chord, all in one column. Keyword-only.
        given : sequence of Note, default ()
            Notes of a stacked chord that are already on the staff, on
            top of the `slots` the learner fills. Keyword-only.
        subcaption : str, default ""
            A smaller line under the caption, such as which of a
            chord's tones are given. Keyword-only.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.notes, staff.slots = (
        ...     [Note.parse("C4")],
        ...     3,
        ... )
        >>> staff.reset_scale(
        ...     "bass", slots=8, caption="D Major"
        ... )
        >>> (
        ...     staff.notes,
        ...     staff.slots,
        ...     staff.caption,
        ...     staff.key,
        ... )
        ([], 8, 'D Major', 0)
        >>> staff.reset_scale("bass", slots=8, key=-2)
        >>> staff.key
        -2
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=0,
        ...     stacked=True,
        ...     given=[Note.parse("A4")],
        ...     subcaption="Given: 5th",
        ... )
        >>> [str(n) for n in staff.entered], staff.done
        (['A4'], True)
        >>> staff.subcaption
        'Given: 5th'
        """
        (
            self.notes,
            self.steps,
            self.slots,
            self.with_steps,
            self.pending_step,
        ) = [], [], slots, with_steps, "W"
        self.stacked = stacked
        self.given = list(given) if stacked else []
        self.focus, self._history, self._hover = None, [], None
        self._next = None
        self._over_remove = False
        self._flash.stop()
        # the staff keeps its width whatever signature it is given
        self.key_room = MAX_ACCIDENTALS
        self.reset(clef, key=key, caption=caption)
        self.subcaption = subcaption
        # given notes keep the staff's ink whatever color the answer
        # turns the others
        self.inked_notes = self.given
        self.set_note_color(None)
        self._redraw(None)

    @property
    def complete(self) -> bool:
        """
        Report whether every note of the scale has been placed.

        Returns
        -------
        bool
            True when there are as many notes as places.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1)
        >>> staff.complete
        False
        >>> staff.notes.append(Note.parse("C4"))
        >>> staff.complete
        True
        """
        return len(self.notes) >= self.slots

    @property
    def placing_steps(self) -> bool:
        """
        Report whether it is the turn of the steps: they are asked for,
        every note is placed and some step is still to mark.

        Returns
        -------
        bool
            True while the next click marks a step.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=2, with_steps=True
        ... )
        >>> staff.notes.extend(
        ...     [Note.parse("C4"), Note.parse("D4")]
        ... )
        >>> staff.placing_steps
        True
        >>> staff.steps.append("W")
        >>> staff.placing_steps
        False
        """
        return (
            self.with_steps
            and self.complete
            and len(self.steps) < self.slots - 1
        )

    @property
    def done(self) -> bool:
        """
        Report whether everything asked for is placed: every note and,
        if they are asked for, every step.

        Returns
        -------
        bool
            True when the scale can be handed in.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=2, with_steps=True
        ... )
        >>> staff.notes.extend(
        ...     [Note.parse("C4"), Note.parse("D4")]
        ... )
        >>> staff.done
        False
        >>> staff.steps.append("W")
        >>> staff.done
        True
        """
        return self.complete and (
            not self.with_steps or len(self.steps) >= self.slots - 1
        )

    def _redraw(self, preview: Note | None) -> None:
        """
        Draw the placed notes, the pointer's note in the next place, the
        steps, and empty places for the rest.

        Parameters
        ----------
        preview : Note or None
            The note under the pointer, or None for none.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=4)
        >>> staff.notes.append(Note.parse("C4"))
        >>> staff._redraw(Note.parse("D4"))
        >>> (
        ...     [
        ...         len(column)
        ...         for column in staff.columns
        ...     ],
        ...     sorted(staff.column_colors),
        ... )
        ([1, 1, 0, 0], [1])

        A chord's notes share one column, with the pointer's note in the
        preview color and the selected note in `SELECTED`:

        >>> staff.reset_scale("treble", slots=3, stacked=True)
        >>> staff.place_next(Note.parse("C4"))
        >>> staff._select(staff.notes[0])
        >>> staff._redraw(Note.parse("E4"))
        >>> [len(column) for column in staff.columns], [
        ...     (str(note), color.alpha())
        ...     for (_, note), color in staff.note_colors.items()
        ... ]
        ([2], [('C4', 255), ('E4', 170)])

        The pointer on a note only tints it; it stays unselected:

        >>> staff.focus = None
        >>> staff._redraw(Note.parse("C4"))
        >>> [str(n) for n in staff.columns[0]], staff.focus
        (['C4'], None)
        """
        self.note_colors = {}
        if self.stacked:
            self.column_colors = {}
            chord = [*self.given, *self.notes]
            self._hover = preview
            chosen = None if self.locked else self.focus
            if chosen is not None:
                self.note_colors[0, chosen] = self._selected_color()
            on = (
                None
                if preview is None or self.locked
                else self.note_on(preview.diatonic)
            )
            if on is None:
                if preview is not None and not self.locked:
                    if not self.complete:
                        ghost = self._next_note(preview.diatonic)
                        self.note_colors[0, ghost] = PREVIEW
                        chord.append(ghost)
            elif chosen is None or on.diatonic != chosen.diatonic:
                self.note_colors[0, on] = PREVIEW
            self.columns = [chord]
            self.wedges, self.wedge_colors = [], {}
            self.fit_width()
            self.update()
            return
        columns = [[n] for n in self.notes]
        self.column_colors = {}
        if preview is not None and not self.complete:
            self.column_colors[len(columns)] = PREVIEW
            columns.append([preview])
        self.columns = columns + [[] for _ in range(self.slots - len(columns))]
        self.wedges = [*self.steps]
        self.wedge_colors = {}
        if (
            self.placing_steps
        ):  # the step a click would mark, in the next place
            self.wedge_colors[len(self.steps)] = PREVIEW
            self.wedges.append(self.pending_step)
        self.wedges += [""] * (self.slots - 1 - len(self.wedges))
        self.fit_width()
        self.update()

    def show_note(
        self,
        note: Note | None,
        *,
        color: QColor | None = None,
    ) -> None:
        """
        Show the pointer's note in the next place, or take it away.

        Parameters
        ----------
        note : Note or None
            The note to show; None shows none.
        color : QColor or None, default None
            Unused: the note under the pointer is always drawn in the
            preview color. Keyword-only.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=4)
        >>> staff.show_note(Note.parse("G4"))
        >>> staff.columns[0], staff.notes
        ([Note(octave=4, letter=4, accidental=0)], [])
        """
        self._redraw(note)

    def set_pending_step(self, step: str) -> None:
        """
        Choose the step that the next click marks.

        Parameters
        ----------
        step : str
            "W" for a whole step or "H" for a half step.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=3, with_steps=True
        ... )
        >>> chosen = []
        >>> _ = staff.step_selected.connect(
        ...     chosen.append
        ... )
        >>> staff.set_pending_step("H")
        >>> staff.pending_step, chosen
        ('H', ['H'])
        """
        if step != self.pending_step:
            self.pending_step = step
            self._redraw(None)
            self.step_selected.emit(step)

    def toggle_step(self) -> None:
        """
        Switch the step that the next click marks between whole and
        half.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=3, with_steps=True
        ... )
        >>> staff.toggle_step()
        >>> staff.pending_step
        'H'
        >>> staff.toggle_step()
        >>> staff.pending_step
        'W'
        """
        self.set_pending_step("H" if self.pending_step == "W" else "W")

    def undo(self) -> None:
        """
        Take back the last thing placed: the last step if there is one,
        otherwise the last note.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=4)
        >>> staff.notes.append(Note.parse("C4"))
        >>> staff.undo()
        >>> staff.notes
        []
        """
        if self.locked or not self.can_undo:
            return
        if self.stacked:  # the chord as it was before the last change
            self.given, self.notes = self._history.pop()
            self.inked_notes = self.given
            # the selected note stays selected, with its sign as it was
            self._select(
                None
                if self.focus is None
                else self.note_on(self.focus.diatonic),
            )
            self._redraw(self._hover)
        else:
            if self.steps:
                self.steps.pop()
            else:
                self.notes.pop()
            self._redraw(None)
        self.notes_changed.emit()

    @property
    def entered(self) -> list[Note]:
        """
        Return the notes to hand in: a chord's given notes, with the
        signs chosen for them, and the placed ones.

        Returns
        -------
        list of Note
            The given notes, then the placed ones in the order placed.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=1,
        ...     stacked=True,
        ...     given=[Note.parse("E4")],
        ... )
        >>> staff.place_next(Note.parse("G4"))
        >>> [str(n) for n in staff.entered]
        ['E4', 'G4']
        """
        return [*self.given, *self.notes]

    @property
    def can_undo(self) -> bool:
        """
        Report whether there is anything for Undo to take back.

        Returns
        -------
        bool
            True once a note or a step is placed or, on a chord, any
            change is made.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=3, stacked=True)
        >>> staff.can_undo
        False
        >>> staff.place_next(Note.parse("C4"))
        >>> staff.can_undo
        True
        """
        if self.stacked:
            return bool(self._history)
        return bool(self.steps or self.notes)

    def note_on(self, diatonic: int) -> Note | None:
        """
        Return the note of a chord on a line or space, if there is one.

        Parameters
        ----------
        diatonic : int
            The line or space, as a staff step.

        Returns
        -------
        Note or None
            The given or placed note there, or None.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=2,
        ...     stacked=True,
        ...     given=[Note.parse("E4")],
        ... )
        >>> str(staff.note_on(Note.parse("E4").diatonic))
        'E4'
        >>> staff.note_on(Note.parse("F4").diatonic) is None
        True
        """
        return next(
            (n for n in self.entered if n.diatonic == diatonic),
            None,
        )

    def _select(self, note: Note | None) -> None:
        """
        Select a note of a chord, or none, for the signs to change.

        Parameters
        ----------
        note : Note or None
            A given or placed note, or None to let go.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=2,
        ...     stacked=True,
        ...     given=[Note.parse("F#4")],
        ... )
        >>> staff._select(staff.given[0])
        >>> str(staff.focus), staff.accidental
        ('F♯4', 1)
        >>> staff._select(None)  # the signs are the next note's again
        >>> staff.focus, staff.accidental
        (None, None)
        """
        before = self.focus
        self.focus = note
        self.accidental = (note.accidental or None) if note else self._next
        if note != before:
            self.target_changed.emit()

    def _step_next(self, direction: int) -> None:
        """
        Step the sign of the note a chord would get next: no sign, ♯ and
        ♭ (and ♮ under a key signature), then around again.

        Parameters
        ----------
        direction : int
            1 for the next sign, -1 for the one before.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff._step_next(1)
        >>> staff.accidental
        1
        >>> staff._step_next(-1)
        >>> staff._step_next(-1)
        >>> staff.accidental
        -1
        """
        order: list[int | None] = (
            [None, 1, -1, 0] if self.key else [None, 1, -1]
        )
        current = self._next if self._next in order else None
        self._next = order[(order.index(current) + direction) % len(order)]
        if self.focus is None:  # the signs show the next note's
            self.accidental = self._next
            self.target_changed.emit()
        self._redraw(self._hover)

    def _select_at_caret(self) -> None:
        """
        Select the note of a chord that the caret has moved onto.

        Moving the caret is deliberate, unlike drifting the pointer, so
        the note it lands on is selected; an empty line or space keeps
        the selection.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=1,
        ...     stacked=True,
        ...     given=[Note.parse("B4")],
        ... )
        >>> staff.move_cursor(0)  # onto the given B
        >>> str(staff.focus)
        'B4'
        >>> staff.move_cursor(1)  # an empty space: B stays selected
        >>> str(staff.focus)
        'B4'
        """
        if not self.stacked or self.locked or self.caret is None:
            return
        on = self.note_on(self.caret)
        if on is not None:
            self._select(on)
            self._redraw(self.caret_note())

    def _next_note(self, diatonic: int) -> Note:
        """
        Return the note a chord gets on a line or space when it is
        placed: with the sign chosen for it, or the one the key
        signature gives it.

        Parameters
        ----------
        diatonic : int
            The line or space, as a staff step.

        Returns
        -------
        Note
            The note, whatever sign the selected note has.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff.accidental = 1  # a selected note's sign
        >>> str(staff._next_note(Note.parse("F4").diatonic))
        'F4'
        >>> staff._step_next(-1)
        >>> str(staff._next_note(Note.parse("F4").diatonic))
        'F♭4'
        """
        low, high = RANGE_LIMITS[self.clef]
        diatonic = min(max(diatonic, low), high)
        return Note.from_diatonic(
            diatonic,
            accidental=(
                self._next
                if self._next is not None
                else key_accidental(diatonic % 7, count=self.key)
            ),
        )

    def _selected_color(self) -> QColor:
        """
        Give the color of the selected note: `SELECTED`, or on its way
        there from `FLASH` just after its sign changed.

        Returns
        -------
        QColor
            The color to draw the selected note in.

        Examples
        --------
        >>> ScaleInput()._selected_color() == SELECTED
        True
        """
        if self._flash.state() == QVariantAnimation.State.Stopped:
            return SELECTED
        return blend(FLASH, b=SELECTED, t=float(self._flash.currentValue()))

    def _change(
        self,
        *,
        given: list[Note],
        notes: list[Note],
    ) -> None:
        """
        Change a chord's notes, remembering them as they were for Undo.

        Parameters
        ----------
        given : list of Note
            The given notes, with their signs. Keyword-only.
        notes : list of Note
            The placed notes. Keyword-only.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=3, stacked=True)
        >>> staff._change(given=[], notes=[Note.parse("C4")])
        >>> staff.notes, staff.can_undo
        ([Note(octave=4, letter=0, accidental=0)], True)
        """
        self._history.append((self.given, self.notes))
        self.given, self.notes = given, notes
        self.inked_notes = given

    def refresh_preview(self) -> None:
        """
        Redraw the note that would be placed after the sign changes or,
        on a chord, give the selected note the sign (with none selected,
        it is the next note's).

        The note flashes and is announced with `sign_changed`, to be
        heard.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=2,
        ...     stacked=True,
        ...     given=[Note.parse("C4")],
        ... )
        >>> heard = []
        >>> _ = staff.sign_changed.connect(heard.append)
        >>> staff.move_cursor(0)  # onto the given C, selecting it
        >>> staff.accidental = 1
        >>> staff.refresh_preview()
        >>> [str(n) for n in staff.given], str(staff.focus), heard
        (['C♯4'], 'C♯4', [Note(octave=4, letter=0, accidental=1)])
        """
        if not self.stacked:
            super().refresh_preview()
            return
        on = self.focus
        if on is None:  # the sign is the next note's
            self._next = self.accidental
        elif not self.locked:
            if on.accidental != (self.accidental or 0):
                signed = replace(on, accidental=self.accidental or 0)
                self._change(
                    given=[signed if n == on else n for n in self.given],
                    notes=[signed if n == on else n for n in self.notes],
                )
                self.focus = signed
                motion.play(self._flash)
                self.notes_changed.emit()
                self.sign_changed.emit(signed)
        self._redraw(self._hover)

    def remove_selected(self) -> None:
        """
        Remove the selected note of a chord, if it is a placed one.

        Given notes stay.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=2, stacked=True)
        >>> staff.move_cursor(0)
        >>> staff.place_caret()
        >>> staff.move_cursor(0)  # the caret selects the note it is on
        >>> staff.remove_selected()
        >>> staff.notes, staff.focus, staff.can_undo
        ([], None, True)
        """
        on = self.focus
        if self.stacked and on is not None and not self.locked:
            if self._remove(on.diatonic):
                self._select(None)
                self._redraw(self._hover)

    def _remove(self, diatonic: int) -> bool:
        """
        Take a placed note of a chord off a line or space.

        Parameters
        ----------
        diatonic : int
            The line or space, as a staff step.

        Returns
        -------
        bool
            True if a placed note was there and is gone.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=1,
        ...     stacked=True,
        ...     given=[Note.parse("C4")],
        ... )
        >>> staff._remove(Note.parse("C4").diatonic)  # given: it stays
        False
        """
        kept = [n for n in self.notes if n.diatonic != diatonic]
        if len(kept) == len(self.notes):
            return False
        self._change(given=self.given, notes=kept)
        self.notes_changed.emit()
        return True

    def wheelEvent(self, event: QWheelEvent) -> None:
        """
        Use the mouse wheel for what comes next: the sign of the note to
        place, or the step to mark.

        While notes are placed each notch asks the owner to move on to
        the next sign (up) or back to the one before (down). On a chord
        the wheel works where the pointer is: on a note it selects that
        note and steps its sign, and on an empty line or space it steps
        the sign of the note a click would place there. While steps are
        marked each notch switches between whole and half. Once a scale
        is placed it does nothing.

        Parameters
        ----------
        event : QWheelEvent
            The wheel turn.

        Examples
        --------
        >>> from PySide6.QtCore import QPoint, QPointF
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=2, with_steps=True
        ... )
        >>> signs = []
        >>> _ = staff.accidental_stepped.connect(
        ...     signs.append
        ... )
        >>> here = QPointF(50, 50)
        >>> turn = QWheelEvent(
        ...     here,
        ...     here,
        ...     QPoint(0, 0),
        ...     QPoint(0, 120),
        ...     Qt.MouseButton.NoButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ...     Qt.ScrollPhase.NoScrollPhase,
        ...     False,
        ... )
        >>> staff.wheelEvent(turn)
        >>> signs, staff.pending_step
        ([1], 'W')
        >>> staff.notes.extend(
        ...     [Note.parse("C4"), Note.parse("D4")]
        ... )
        >>> staff.wheelEvent(turn)
        >>> signs, staff.pending_step
        ([1], 'H')
        """
        on = (
            self.note_on(self.note_at(event.position().y()).diatonic)
            if self.stacked
            else None
        )
        if self.locked or (self.done and on is None):
            event.ignore()
            return
        notches = self._wheel_notches(event)
        if self.stacked:
            if on is not None and notches:
                self._select(on)
            for _ in range(abs(notches)):
                if on is None:
                    self._step_next(1 if notches > 0 else -1)
                else:
                    self.accidental_stepped.emit(1 if notches > 0 else -1)
        elif self.placing_steps:
            if abs(notches) % 2:  # two notches are back where they started
                self.toggle_step()
        else:
            for _ in range(abs(notches)):
                self.accidental_stepped.emit(1 if notches > 0 else -1)

    def _wheel_notches(self, event: QWheelEvent) -> int:
        """
        Accumulate partial scrolls into whole accidental changes.

        Parameters
        ----------
        event : QWheelEvent
            Qt input event delivered to the editor.

        Returns
        -------
        int
            Signed number of complete wheel notches.

        Examples
        --------
        Two half-notches in one direction make one change.
        """
        event.accept()
        self._wheel += event.angleDelta().y()
        notches = int(self._wheel / WHEEL_NOTCH)  # whole notches, toward zero
        self._wheel -= notches * WHEEL_NOTCH
        return notches

    def caret_start(self) -> int:
        """
        Return the staff step the caret starts from: that of the last
        note placed, or the middle line.

        Returns
        -------
        int
            Where the keyboard's first move begins.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=8)
        >>> str(
        ...     Note.from_diatonic(staff.caret_start())
        ... )  # the middle line
        'B4'
        >>> staff.notes.append(Note.parse("D4"))
        >>> str(
        ...     Note.from_diatonic(staff.caret_start())
        ... )  # the note before
        'D4'
        >>> staff.reset_scale(
        ...     "treble",
        ...     slots=2,
        ...     stacked=True,
        ...     given=[Note.parse("E4")],
        ... )
        >>> str(
        ...     Note.from_diatonic(staff.caret_start())
        ... )  # the given note
        'E4'
        >>> staff.place_next(Note.parse("G4"))
        >>> [str(n) for n in staff.columns[0]], staff.inked_notes
        (['E4', 'G4'], [Note(octave=4, letter=2, accidental=0)])
        """
        if self.notes:
            return self.notes[-1].diatonic
        if self.given:  # a chord carries on from its highest given note
            return self.given[-1].diatonic
        return super().caret_start()

    def place_next(self, note: Note | None = None) -> None:
        """
        Place the next note, or mark the next step once the notes are
        placed.

        Parameters
        ----------
        note : Note or None, default None
            The note to place; the note at the caret if None. Ignored
            while steps are marked.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale(
        ...     "treble", slots=2, with_steps=True
        ... )
        >>> staff.place_next(Note.parse("C4"))
        >>> staff.place_next(Note.parse("D4"))
        >>> # the notes are placed: this marks the first step
        >>> staff.place_next()
        >>> [str(n) for n in staff.notes], staff.steps
        (['C4', 'D4'], ['W'])
        """
        if self.locked:
            return
        if not self.complete:
            if note is None:
                caret = (
                    self.caret_start() if self.caret is None else self.caret
                )
                self.caret = caret
                note = (
                    self._next_note(caret)
                    if self.stacked
                    else self.note_for(caret)
                )
            if self.stacked:
                if self.note_on(note.diatonic) is not None:
                    return  # a line or space holds one note of a chord
                self._change(given=self.given, notes=[*self.notes, note])
                self._next = None  # the sign is used up
                if self.focus is None:
                    self.accidental = None
                    self.target_changed.emit()
            else:
                self.notes.append(note)
        elif self.placing_steps:
            self.steps.append(self.pending_step)
            self.pending_step = (
                "W"  # the step is used up, like a sign: most steps are whole
            )
            self.step_selected.emit("W")
        else:
            return
        self._redraw(None)
        if (
            self.caret is not None
        ):  # the keyboard's next note shows where it would go
            self._redraw(self.caret_note())
        self.notes_changed.emit()

    def place_caret(self) -> None:
        """
        Place the next note at the caret, or mark the next step, as a
        click would.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=2)
        >>> staff.move_cursor(2)
        >>> staff.place_caret()
        >>> [str(n) for n in staff.notes]
        ['D5']
        """
        self.place_next()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Place the next note or mark the next step on a left click;
        change the sign or the step on a right click.

        On a chord a left click places a note on an empty line or space,
        selects another note, or lets go of the selected one, and a
        click on the × beside a selected placed note removes it; with
        every note placed, a click on an empty line or space lets go of
        the selection. A right click on a note selects it and steps its
        sign; on an empty line or space it steps the sign of the note a
        click would place there.

        Parameters
        ----------
        event : QMouseEvent
            The mouse press. Nothing happens while the staff is locked
            or when everything is placed.

        Examples
        --------
        >>> from PySide6.QtCore import QPointF
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1)
        >>> staff.resize(600, 300)
        >>> point = QPointF(
        ...     50, staff.staff_bottoms()["treble"]
        ... )
        >>> press = QMouseEvent(
        ...     QEvent.Type.MouseButtonPress,
        ...     point,
        ...     point,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ... )
        >>> staff.mousePressEvent(press)
        >>> staff.mousePressEvent(
        ...     press
        ... )  # every place is taken
        >>> [str(n) for n in staff.notes]
        ['E4']
        """
        if self.locked:
            return
        if self.stacked:
            self._press_chord(event)
            return
        if event.button() == Qt.MouseButton.RightButton:
            if self.placing_steps:
                self.toggle_step()
            else:
                self.accidental_cycled.emit()
        elif event.button() == Qt.MouseButton.LeftButton:
            # a click leaves nothing behind: the keyboard carries on
            # from the last note
            self.caret = None
            self.place_next(
                None if self.complete else self.note_at(event.position().y()),
            )

    def remove_rect(self) -> QRectF | None:
        """
        Return where the × that removes the selected note of a chord is:
        beside its head, if it is a placed note.

        The area is at least 24 pixels square at 100%, larger than the
        × drawn in it, so it is easy to hit.

        Returns
        -------
        QRectF or None
            The area a click on removes the note in, or None when no
            placed note is selected or the staff is not painted yet.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff.resize(600, 300)
        >>> staff.place_next(Note.parse("E4"))
        >>> staff._select(staff.notes[0])
        >>> _ = staff.grab()  # painting finds where the note is
        >>> cross = staff.remove_rect()
        >>> cross is not None and cross.width() >= 24
        True
        >>> staff._select(None)
        >>> staff.remove_rect() is None
        True
        """
        on = self.focus
        if (
            not self.stacked
            or self.locked
            or on is None
            or on not in self.notes
        ):
            return None
        head = self.note_points.get((0, on))
        if head is None:
            return None
        side = max(24 * self.size_scale, 1.5 * self.GAP)
        center = QPointF(head.x() + 2.2 * self.GAP, head.y())
        return QRectF(
            center.x() - side / 2,
            center.y() - side / 2,
            side,
            side,
        )

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Paint the staff and, beside a selected placed note of a chord,
        the × that removes it, red under the pointer.

        Parameters
        ----------
        _ : QPaintEvent
            The paint event.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff.resize(600, 300)
        >>> staff.place_next(Note.parse("E4"))
        >>> staff._select(staff.notes[0])
        >>> _ = staff.grab()
        >>> staff.remove_rect() is not None
        True
        """
        super().paintEvent(_)
        if self.stacked:
            self._paint_remove()

    def _paint_remove(self) -> None:
        """
        Draw the × beside the selected placed note of a chord: a white
        cross on a round button, blue or, under the pointer, red.

        Examples
        --------
        >>> ScaleInput()._paint_remove()  # nothing selected: nothing
        """
        cross = self.remove_rect()
        if cross is None:
            return
        radius = max(8 * self.size_scale, 0.55 * self.GAP)
        arm = radius * 0.45
        center = cross.center()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(REMOVE_HOVER if self._over_remove else SELECTED)
            p.drawEllipse(center, radius, radius)
            pen = QPen(QColor("white"), max(1.5, radius * 0.22))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(
                center + QPointF(-arm, -arm),
                center + QPointF(arm, arm),
            )
            p.drawLine(
                center + QPointF(-arm, arm),
                center + QPointF(arm, -arm),
            )

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Show the note under the pointer or, on the × beside a selected
        note, light the × instead.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff.resize(600, 300)
        >>> staff.place_next(Note.parse("E4"))
        >>> staff._select(staff.notes[0])
        >>> _ = staff.grab()
        >>> area = staff.remove_rect()
        >>> assert area is not None
        >>> point = area.center()
        >>> staff.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> staff.over_remove
        True
        """
        cross = self.remove_rect()
        over = cross is not None and cross.contains(event.position())
        if over != self._over_remove:
            self._over_remove = over
            self.update()
        if over:
            self.show_note(None)  # only the × lights
        else:
            super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        """
        Put out the × and the pointer's note when the pointer leaves.

        Parameters
        ----------
        event : QEvent
            The leave event.

        Examples
        --------
        >>> staff = ScaleInput()
        >>> staff.leaveEvent(QEvent(QEvent.Type.Leave))
        >>> staff.over_remove
        False
        """
        self._over_remove = False
        super().leaveEvent(event)

    @property
    def over_remove(self) -> bool:
        """
        Report whether the pointer is on the × beside the selected note.

        Returns
        -------
        bool
            True while a click would remove the selected note.

        Examples
        --------
        >>> ScaleInput().over_remove
        False
        """
        return self._over_remove

    def _press_chord(self, event: QMouseEvent) -> None:
        """
        Act on a click on a chord's staff, as `mousePressEvent` tells.

        Parameters
        ----------
        event : QMouseEvent
            The mouse press, on an unlocked chord.

        Examples
        --------
        >>> from PySide6.QtCore import QPointF
        >>> staff = ScaleInput()
        >>> staff.reset_scale("treble", slots=1, stacked=True)
        >>> staff.resize(600, 300)
        >>> point = QPointF(
        ...     150, staff.staff_bottoms()["treble"]
        ... )
        >>> press = QMouseEvent(
        ...     QEvent.Type.MouseButtonPress,
        ...     point,
        ...     point,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ... )
        >>> staff.mousePressEvent(press)  # places E4
        >>> [str(n) for n in staff.notes], staff.focus
        (['E4'], None)
        >>> staff.mousePressEvent(press)  # selects it
        >>> str(staff.focus)
        'E4'
        >>> staff.mousePressEvent(press)  # the selected note: let go
        >>> [str(n) for n in staff.notes], staff.focus
        (['E4'], None)
        """
        y = event.position().y()
        here = self.note_at(y).diatonic
        self.caret = None
        on = self.note_on(here)
        cross = self.remove_rect()
        if event.button() == Qt.MouseButton.LeftButton:
            if cross is not None and cross.contains(event.position()):
                self.remove_selected()
            elif on is None:
                if self.complete:
                    self._select(None)
                else:
                    self.place_next(self._next_note(here))
            elif self.focus is not None and self.focus.diatonic == here:
                self._select(None)
            else:
                self._select(on)
        elif event.button() == Qt.MouseButton.RightButton:
            if on is not None:
                self._select(on)
                self.accidental_cycled.emit()
            elif not self.complete:
                self._step_next(1)
        self._redraw(self.note_at(y))


class SignatureInput(ScaleInput):
    """
    Place accidentals from left to right and revise placed signs.

    Examples
    --------
    >>> staff = SignatureInput()
    >>> staff.reset_scale(
    ...     "treble", slots=7, caption="D major"
    ... )
    >>> staff.place_next(Note.parse("F#5"))
    >>> staff.notes, staff.columns
    ([Note(octave=5, letter=3, accidental=1)], [])
    """

    preview: Note | None = None

    template: tuple[Note | None, ...] = (None,) * MAX_ACCIDENTALS

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Create the editable signature slots.

        Parameters
        ----------
        parent : QWidget or None
            Widget that owns the signature editor.

        Examples
        --------
        A new staff has no placed signs or edits to undo.
        """
        super().__init__(parent)
        self._placed: dict[int, Note] = {}
        self._edits: list[dict[int, Note]] = []
        self.selected_slot: int | None = None
        self._pointer_position: QPointF | None = None
        self._hovered_slot: int | None = None
        self.unsetCursor()

    def reset(
        self,
        clef: str,
        *,
        key: int = 0,
        caption: str = "",
        placement: Question | None = None,
    ) -> None:
        """
        Clear the selection and edit history for a new staff.

        Parameters
        ----------
        clef : str
            Clef used to read pitches on the staff.
        key : int
            Key signature drawn by the underlying staff.
        caption : str
            Text beneath the staff.
        placement : Question or None
            Question displayed by the underlying staff.

        Examples
        --------
        Changing the question clears the previous slot selection.
        """
        self._placed.clear()
        self._edits.clear()
        self.notes.clear()
        self.focus = self.preview = None
        self.selected_slot = None
        self._pointer_position = None
        self.refresh_hover()
        self.template = (None,) * MAX_ACCIDENTALS
        super().reset(clef, key=key, caption=caption, placement=placement)

    def reset_signature(
        self,
        clef: str,
        *,
        key: int,
        caption: str,
        starting_slots: list[int],
    ) -> None:
        """
        Set the fixed signs for this question and clear the learner’s
        entries.

        Parameters
        ----------
        clef : str
            Clef used to read the positions.
        key : int
            Target signature.
        caption : str
            Name of the key under the staff.
        starting_slots : list of int
            Positions to fill before the learner begins.

        Examples
        --------
        >>> staff = SignatureInput()
        >>> staff.reset_signature(
        ...     "treble",
        ...     key=2,
        ...     caption="D major",
        ...     starting_slots=[1],
        ... )
        >>> len(staff.template), staff.template[1]
        (7, Note(octave=5, letter=0, accidental=1))
        """
        slots: list[Note | None] = [None] * MAX_ACCIDENTALS
        if starting_slots:
            for i, note in enumerate(written_signature(clef, key=key)):
                if i in starting_slots:
                    slots[i] = note
        self.reset_scale(clef, slots=slots.count(None), caption=caption)
        self.template = tuple(slots)

    def entered_signature(self) -> list[Note | None]:
        """
        Combine the fixed signs and the learner's entries in staff
        order.

        Returns
        -------
        list of Note or None
            One pitch per occupied slot, with None in each remaining
            gap.

        Examples
        --------
        >>> staff = SignatureInput()
        >>> staff.reset_signature(
        ...     "treble",
        ...     key=2,
        ...     caption="D major",
        ...     starting_slots=[1],
        ... )
        >>> staff.place_next(Note.parse("F#5"))
        >>> [
        ...     str(n)
        ...     for n in staff.entered_signature()
        ...     if n is not None
        ... ]
        ['F♯5', 'C♯5']
        """
        return [
            fixed or self._placed.get(i)
            for i, fixed in enumerate(self.template)
        ]

    @property
    def can_undo(self) -> bool:
        """
        Check the edit history.

        Returns
        -------
        bool
            Whether the most recent edit can be reversed.

        Examples
        --------
        Removing the last sign still leaves an edit to undo.
        """
        return bool(self._edits)

    def _next_slot(self) -> int | None:
        """
        Find the next position for a new sign.

        Returns
        -------
        int or None
            First empty slot, or None when all seven are filled.

        Examples
        --------
        Removing the first sign makes its slot the next one to fill.
        """
        return next(
            (
                i
                for i, note in enumerate(self.entered_signature())
                if note is None
            ),
            None,
        )

    def slot_left(self, slot: int) -> float:
        """
        Locate a signature slot on the displayed staff.

        Parameters
        ----------
        slot : int
            Zero-based signature position.

        Returns
        -------
        float
            Left edge in widget coordinates.

        Examples
        --------
        Slot zero starts immediately after the clef.
        """
        return self.side + (KEY_OFFSET + slot * KEY_STEP) * self.size_scale

    def _slot_at(self, x: float) -> int | None:
        """
        Map a staff coordinate to its written position.

        Parameters
        ----------
        x : float
            Horizontal widget coordinate in pixels.

        Returns
        -------
        int or None
            Slot index, or None outside the seven positions.

        Examples
        --------
        A click to the left of the signature misses every slot.
        """
        index = int((x - self.slot_left(0)) // (KEY_STEP * self.size_scale))
        return index if 0 <= index < MAX_ACCIDENTALS else None

    def _select_slot(self, slot: int | None) -> None:
        """
        Match the caret and sign buttons to the selected slot.

        Parameters
        ----------
        slot : int or None
            Zero-based signature position.

        Examples
        --------
        Selecting a placed flat lights the flat button.
        """
        self.selected_slot = slot
        self.focus = self._placed.get(slot) if slot is not None else None
        if self.focus is not None:
            self.caret = self.focus.diatonic
            self.accidental = self.focus.accidental
        self.preview = None
        self.refresh_hover()
        self.target_changed.emit()

    def move_slot(self, direction: int) -> None:
        """
        Move the keyboard target one editable slot left or right.

        Parameters
        ----------
        direction : int
            One for right, minus one for left.

        Examples
        --------
        Moving right skips any printed starting signs.
        """
        next_slot = self._next_slot()
        slot = (
            self.selected_slot if self.selected_slot is not None else next_slot
        )
        if slot is None:
            slot = -1 if direction > 0 else MAX_ACCIDENTALS
        for index in range(
            slot + direction,
            MAX_ACCIDENTALS if direction > 0 else -1,
            direction,
        ):
            if index in self._placed or index == next_slot:
                self._select_slot(index)
                self.move_cursor(0)
                return

    def _write(self, slot: int, *, note: Note | None) -> None:
        """
        Replace one editable slot and remember its previous state.

        Parameters
        ----------
        slot : int
            Zero-based signature position.
        note : Note or None
            Written pitch and accidental.

        Examples
        --------
        Removing the first flat leaves the second flat in its own slot.
        """
        if (
            self.locked
            or self.template[slot] is not None
            or self._placed.get(slot) == note
        ):
            return
        self._edits.append(self._placed.copy())
        if note is None:
            del self._placed[slot]
        else:
            self._placed[slot] = note
        self.notes = list(self._placed.values())
        self._select_slot(
            slot if self.selected_slot == slot and note is not None else None,
        )
        self.notes_changed.emit()

    def undo(self) -> None:
        """
        Restore the slots as they were before the last edit.

        Examples
        --------
        Undoing a revision restores the original sign in place.
        """
        if self.can_undo and not self.locked:
            self._placed = self._edits.pop()
            self.notes = list(self._placed.values())
            self._select_slot(None)
            self.notes_changed.emit()

    def place_next(self, note: Note | None = None) -> None:
        """
        Place at the keyboard target or the first empty slot.

        Parameters
        ----------
        note : Note or None
            Written pitch and accidental.

        Examples
        --------
        Pressing P places the caret pitch in the selected slot.
        """
        if self.locked:
            return
        slot = (
            self.selected_slot
            if self.selected_slot is not None
            else self._next_slot()
        )
        if slot is not None:
            self._write(
                slot,
                note=note
                or self.caret_note()
                or self.note_for(self.caret_start()),
            )
            self._select_slot(None)

    def remove_selected(self) -> None:
        """
        Remove the selected learner-entered sign.

        Examples
        --------
        Delete clears the selected slot and leaves a gap.
        """
        if self.selected_slot is not None:
            self._write(self.selected_slot, note=None)

    def refresh_preview(self) -> None:
        """
        Apply a new accidental to the selection or preview.

        Examples
        --------
        Choosing a flat revises a selected sharp on the same line.
        """
        if (
            self.focus is not None
            and self.selected_slot is not None
            and self.accidental
        ):
            self._write(
                self.selected_slot,
                note=replace(self.focus, accidental=self.accidental),
            )
        else:
            super().refresh_preview()

    def remove_rect(self) -> QRectF | None:
        """
        Locate the remove button above the selected slot.

        Returns
        -------
        QRectF or None
            Clickable area when an editable sign is selected.

        Examples
        --------
        The area stays above the staff so adjacent signs remain
        clickable.
        """
        if self.locked or self.focus is None or self.selected_slot is None:
            return None
        side = max(24 * self.size_scale, 1.5 * self.GAP)
        center = (
            self.slot_left(self.selected_slot) + KEY_STEP * self.size_scale / 2
        )
        bottom = self.staff_bottoms()[self.clef]
        highest = max(8, self.focus.diatonic - BOTTOM_LINE[self.clef])
        return QRectF(
            center - side / 2,
            max(0.0, bottom - highest * self.GAP / 2 - 2 * self.GAP - side),
            side,
            side,
        )

    def _sign_at(self, point: QPointF) -> int | None:
        """
        Find a written sign at the pointer's column and pitch.

        Parameters
        ----------
        point : QPointF
            Pointer position on the staff.

        Returns
        -------
        int or None
            Slot of the printed or entered sign under the pointer.

        Examples
        --------
        Clicking another pitch in that column can add the next sign.
        """
        slot = self._slot_at(point.x())
        if slot is not None:
            sign = self.template[slot] or self._placed.get(slot)
            if (
                sign is not None
                and sign.diatonic == self.note_at(point.y()).diatonic
            ):
                return slot
        return None

    def refresh_hover(self) -> None:
        """
        Match the hover ink and cursor to the current editing target.

        Examples
        --------
        Deleting a sign under a stationary pointer clears its cue.
        """
        point = self._pointer_position
        slot = (
            self._sign_at(point)
            if point is not None and not self.locked
            else None
        )
        if slot is not None:
            self.preview = None
        self._hovered_slot = (
            slot if slot is not None and slot in self._placed else None
        )
        cross = self.remove_rect()
        self._over_remove = (
            point is not None and cross is not None and cross.contains(point)
        )
        if self._hovered_slot is not None or self._over_remove:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        self.update()

    def leaveEvent(self, event: QEvent) -> None:
        """
        Clear the sign highlight when the pointer leaves the staff.

        Parameters
        ----------
        event : QEvent
            Leave event from Qt.

        Examples
        --------
        Moving to the toolbar keeps the selected sign selected.
        """
        self._pointer_position = None
        self.refresh_hover()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Preview the next pitch unless the pointer is on a written sign.

        Parameters
        ----------
        event : QMouseEvent
            Pointer movement on the staff.

        Examples
        --------
        Moving across empty paper keeps the preview in the same slot.
        """
        self._pointer_position = event.position()
        super().mouseMoveEvent(event)
        self.refresh_hover()

    def wheelEvent(self, event: QWheelEvent) -> None:
        """
        Cycle the accidental in the pointed slot.

        Parameters
        ----------
        event : QWheelEvent
            Qt input event delivered to the editor.

        Examples
        --------
        Scrolling over a placed sharp can turn it into a flat.
        """
        slot = self._sign_at(event.position())
        if self.locked or (
            slot is not None and self.template[slot] is not None
        ):
            event.ignore()
            return
        notches = self._wheel_notches(event)
        if notches:
            self._select_slot(slot)
            for _ in range(abs(notches)):
                self.accidental_stepped.emit(1 if notches > 0 else -1)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Place, select, revise, or remove a sign.

        Parameters
        ----------
        event : QMouseEvent
            Qt input event delivered to the editor.

        Examples
        --------
        Select a sign, then click the line or space for its new pitch.
        """
        if self.locked:
            return
        point = event.position()
        self._pointer_position = point
        cross = self.remove_rect()
        if (
            event.button() == Qt.MouseButton.LeftButton
            and cross is not None
            and cross.contains(point)
        ):
            self.remove_selected()
            return
        slot = self._sign_at(point)
        if slot is not None and self.template[slot] is not None:
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._select_slot(slot)
            self.accidental_cycled.emit()
        elif event.button() == Qt.MouseButton.LeftButton:
            if slot is not None:
                self._select_slot(None if self.selected_slot == slot else slot)
            else:
                self.caret = None
                self.place_next(self.note_at(point.y()))

    def _redraw(self, preview: Note | None) -> None:
        """
        Update the next sign without adding any noteheads to the staff.

        Parameters
        ----------
        preview : Note or None
            Pitch under the pointer or keyboard caret.

        Examples
        --------
        >>> staff = SignatureInput()
        >>> staff._redraw(Note.parse("C#5"))
        >>> str(staff.preview)
        'C♯5'
        """
        self.preview = preview
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """
        Draw the blank staff and caption, then the placed signs and the
        next sign under the pointer.

        Parameters
        ----------
        event : QPaintEvent
            The paint request.

        Examples
        --------
        >>> staff = SignatureInput()
        >>> staff.reset_scale("bass", slots=7)
        >>> staff.place_next(Note.parse("Bb2"))
        >>> staff.grab().isNull()
        False
        """
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bottom = self.staff_bottoms()[self.clef]
        font = (self.notation_style or current_style()).font
        signs = self.entered_signature()
        step = KEY_STEP * self.size_scale
        preview_slot = self.selected_slot
        if preview_slot is None:
            preview_slot = self._next_slot()
        glyphs = []
        for i, note in enumerate(signs):
            if note is not None:
                ink = (
                    QColor("black")
                    if self.template[i] is not None
                    else self.note_color or QColor("black")
                )
                if i == self.selected_slot and not self.locked:
                    ink = SELECTED
                elif i == self._hovered_slot and not self.locked:
                    ink = blend(ink, b=SELECTED, t=0.75)
                glyphs.append((i, note, ink))
        if (
            preview_slot is not None
            and self.preview is not None
            and not self.locked
            and self.template[preview_slot] is None
            and signs[preview_slot] != self.preview
        ):
            glyphs.append((preview_slot, self.preview, PREVIEW))
        for i, note, ink in glyphs:
            y = (
                bottom
                - (note.diatonic - BOTTOM_LINE[self.clef]) * self.GAP / 2
            )
            draw_signature_sign(
                painter,
                sign=note.accidental,
                x=self.slot_left(i),
                y=y,
                gap=self.GAP,
                step=step,
                color=ink,
                font=font,
            )
        painter.end()
        self._paint_remove()


class ClefInput(StaffWidget):
    """
    A blank staff on which you put a clef symbol: choose the G, C or F
    clef, then click where it goes.

    The symbol can go on any line or space of the staff and on the three
    ledger lines and spaces above and below it, and
    follows the pointer from place to place, in a lighter color, until
    you click. Without the mouse, `move_caret` moves it,
    `step_symbol` switches the symbol and `place_caret` places it.

    Attributes
    ----------
    placed : Signal
        Emitted with the symbol ("G", "C" or "F") and its place when you
        click: 0 is the bottom line, 1 the space above it, up to
        8 for the top line, with -6 to 14 allowed.
    changed : Signal
        Emitted when the symbol chosen or the place the keyboard would
        use changes.
    options : list of str
        The symbols that can be chosen, in the order the wheel goes
        through them.
    selected : str
        The symbol chosen now.
    locked : bool
        Ignore the mouse and the wheel (while feedback is showing).
    caret : int or None
        The place the keyboard would put the symbol; None until the
        keyboard has moved it.
    placed_symbol : str or None
        The symbol that has been placed and is drawn solid, with
        `placed_step` its place; None until one is.

    Examples
    --------
    >>> staff = ClefInput()
    >>> staff.reset(["G", "F"])
    >>> staff.step_symbol(1)
    >>> staff.selected
    'F'
    """

    placed = Signal(str, int)
    changed = Signal()
    LOWEST, HIGHEST = (
        -6,
        14,
    )  # the third ledger line below the staff and the third above it

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Create the staff.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the staff.

        Examples
        --------
        >>> ClefInput().hasMouseTracking()
        True
        """
        super().__init__(
            parent,
            max_step=MAX_STEP,
            margin=10.0,
        )  # room above and below for the symbol on the ledger lines
        self.options = ["G"]
        self.selected = "G"
        self.locked = False
        self.caret: int | None = None
        self.placed_symbol: str | None = None
        self.placed_step = 0
        self.clef_color: QColor | None = (
            None  # the color of the symbol placed, for feedback; None is black
        )
        self._hover: int | None = None  # the place under the pointer
        self._wheel = 0  # the part of a wheel notch not yet used
        self.clef_hidden = True
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def reset(
        self,
        options: list[str],
        *,
        caption: str = "",
    ) -> None:
        """
        Clear the staff for a new question and offer some symbols to
        choose from.

        Parameters
        ----------
        options : list of str
            The symbols the wheel goes through, any of "G", "C" and "F";
            the first is chosen to begin with.
        caption : str, default ""
            The question, written under the staff. Keyword-only.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(
        ...     ["C", "F"],
        ...     caption="Place the alto clef.",
        ... )
        >>> (
        ...     staff.selected,
        ...     staff.placed_symbol,
        ...     staff.caption,
        ... )
        ('C', None, 'Place the alto clef.')
        """
        self.options = options or ["G"]
        self.selected = self.options[0]
        (
            self.locked,
            self.caret,
            self.placed_symbol,
            self.clef_color,
            self._hover,
        ) = False, None, None, None, None
        self.show_notes([], clef="treble", caption=caption)
        self.setToolTip(f"{CLEF_SYMBOL_NAMES[self.selected]} chosen")
        self.update()

    def select(self, symbol: str) -> None:
        """
        Choose a symbol.

        Parameters
        ----------
        symbol : str
            "G", "C" or "F"; one that is not among the options is
            ignored.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G", "C", "F"])
        >>> staff.select("F")
        >>> staff.selected
        'F'
        """
        if (
            self.locked
            or symbol not in self.options
            or symbol == self.selected
        ):
            return
        self.selected = symbol
        self.setToolTip(
            f"{CLEF_SYMBOL_NAMES[symbol]} chosen",
        )  # for a screen reader and the pointer
        self.update()
        self.changed.emit()

    def step_symbol(self, direction: int) -> None:
        """
        Choose the next symbol of the options, or the one before, going
        around.

        Parameters
        ----------
        direction : int
            1 for the next, -1 for the one before.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G", "C", "F"])
        >>> staff.step_symbol(-1)
        >>> staff.selected
        'F'
        """
        index = (
            self.options.index(self.selected)
            if self.selected in self.options
            else 0
        )
        self.select(self.options[(index + direction) % len(self.options)])

    def step_at(self, y: float) -> int:
        """
        Return the line or space nearest to a height in the widget.

        Parameters
        ----------
        y : float
            The height, in pixels.

        Returns
        -------
        int
            The place, 0 for the bottom line and 1 for the space above
            it, up to 8 for the top line; from the first ledger line
            below the staff (-6) to the third above it (14).

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G"])
        >>> staff.resize(400, 300)
        >>> floor = staff.staff_bottoms()["treble"]
        >>> (
        ...     staff.step_at(floor),
        ...     staff.step_at(floor - 1.4 * staff.GAP),
        ...     staff.step_at(0),
        ...     staff.step_at(10_000),
        ... )
        (0, 3, 14, -6)
        """
        base = self.staff_bottoms()["treble"]
        return max(
            self.LOWEST,
            min(self.HIGHEST, round((base - y) / (self.GAP / 2))),
        )

    def move_caret(self, steps: int) -> None:
        """
        Move the place the keyboard would put the symbol.

        Parameters
        ----------
        steps : int
            How many lines and spaces up (positive) or down, stopping at
            the last ledger lines; the first move starts from the
            middle line.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G"])
        >>> staff.move_caret(1)
        >>> staff.caret
        5
        >>> staff.move_caret(20)
        >>> staff.caret
        14
        """
        if self.locked:
            return
        self.caret = max(
            self.LOWEST,
            min(
                self.HIGHEST,
                (4 if self.caret is None else self.caret) + steps,
            ),
        )
        self.update()
        self.changed.emit()

    def place(self, step: int) -> None:
        """
        Put the chosen symbol in a place, drawn solid, and say so.

        Parameters
        ----------
        step : int
            The place, 0 for the bottom line, 1 for the space above it
            and so on.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["F"])
        >>> got = []
        >>> _ = staff.placed.connect(
        ...     lambda symbol, where: got.append(
        ...         (symbol, where)
        ...     )
        ... )
        >>> staff.place(6)
        >>> got, staff.placed_symbol, staff.placed_step
        ([('F', 6)], 'F', 6)
        """
        if self.locked:
            return
        self.caret = None
        self.placed_symbol, self.placed_step, self.clef_color = (
            self.selected,
            step,
            None,
        )
        self.update()
        self.placed.emit(self.selected, step)

    def place_caret(self) -> None:
        """
        Place the symbol where the keyboard put it, or on the middle
        line if it has not moved.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G"])
        >>> staff.move_caret(-2)
        >>> staff.place_caret()
        >>> staff.placed_step
        2
        """
        self.place(4 if self.caret is None else self.caret)

    def clear_placed(self) -> None:
        """
        Take the placed symbol off the staff, so another can be tried.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.place(1)
        >>> staff.clear_placed()
        >>> staff.placed_symbol is None
        True
        """
        self.placed_symbol, self.clef_color = None, None
        self.update()

    def set_clef_color(self, color: QColor | None) -> None:
        """
        Draw the placed symbol in a color, for feedback, or back in
        black.

        Parameters
        ----------
        color : QColor or None
            The color; None for black.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.set_clef_color(QColor("#2e7d32"))
        >>> staff.clef_color == QColor("#2e7d32")
        True
        """
        self.clef_color = QColor(color) if color is not None else None
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Show the symbol in the place under the pointer, in a lighter
        color.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G"])
        >>> staff.resize(400, 300)
        >>> from PySide6.QtCore import QPointF
        >>> point = QPointF(
        ...     50,
        ...     staff.staff_bottoms()["treble"]
        ...     - 2 * staff.GAP,
        ... )
        >>> staff.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> staff._hover
        4
        """
        if not self.locked:
            self._hover = self.step_at(event.position().y())
            self.update()

    def leaveEvent(self, event: QEvent) -> None:
        """
        Stop following the pointer when it leaves the staff.

        Parameters
        ----------
        event : QEvent
            The leave event.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff._hover = 2
        >>> staff.leaveEvent(QEvent(QEvent.Type.Leave))
        >>> staff._hover is None
        True
        """
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Place the symbol on a left click, or choose the next symbol on a
        right click.

        Parameters
        ----------
        event : QMouseEvent
            The mouse press. Nothing happens while the staff is locked.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G", "F"])
        >>> staff.resize(400, 300)
        >>> from PySide6.QtCore import QPointF
        >>> point = QPointF(
        ...     50, staff.staff_bottoms()["treble"]
        ... )
        >>> staff.mousePressEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseButtonPress,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.RightButton,
        ...         Qt.MouseButton.RightButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> staff.selected
        'F'
        """
        if self.locked:
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.step_symbol(1)
        elif event.button() == Qt.MouseButton.LeftButton:
            self.place(self.step_at(event.position().y()))

    def wheelEvent(self, event: QWheelEvent) -> None:
        """
        Choose the next symbol for each notch of the wheel turned up,
        and the one before for each turned down.

        Parameters
        ----------
        event : QWheelEvent
            The wheel turn.

        Examples
        --------
        >>> from PySide6.QtCore import QPoint, QPointF
        >>> staff = ClefInput()
        >>> staff.reset(["G", "F"])
        >>> here = QPointF(50, 50)
        >>> staff.wheelEvent(
        ...     QWheelEvent(
        ...         here,
        ...         here,
        ...         QPoint(0, 0),
        ...         QPoint(0, 120),
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...         Qt.ScrollPhase.NoScrollPhase,
        ...         False,
        ...     )
        ... )
        >>> staff.selected
        'F'
        """
        if self.locked:
            event.ignore()
            return
        event.accept()
        self._wheel += event.angleDelta().y()
        notches = int(self._wheel / WHEEL_NOTCH)
        self._wheel -= notches * WHEEL_NOTCH
        for _ in range(abs(notches)):
            self.step_symbol(1 if notches > 0 else -1)

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw the staff, then the symbol that was placed or, until one
        is, the one that would be placed.

        A symbol on a ledger line has the ledger lines it needs drawn
        behind it.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request; the whole widget is always redrawn.

        Examples
        --------
        >>> staff = ClefInput()
        >>> staff.reset(["G"])
        >>> staff.place(1)
        >>> staff.grab().isNull()
        False
        """
        super().paintEvent(_)
        if self.placed_symbol is not None:
            symbol, step, color = (
                self.placed_symbol,
                self.placed_step,
                self.clef_color or QColor("black"),
            )
        else:
            step = self._hover if self._hover is not None else self.caret
            if step is None or self.locked:
                return
            symbol, color = self.selected, PREVIEW
        gap = self.GAP
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        look = self.notation_style or current_style()
        base = self.staff_bottoms()["treble"]
        left = self.side + 8
        ink = QColor("black")
        p.setPen(QPen(ink, 1.2))
        for ledger in (
            range(-2, step - 1, -2) if step < 0 else range(10, step + 1, 2)
        ):  # the lines the symbol sits on or beyond
            p.drawLine(
                QPointF(left - 4, base - ledger * gap / 2),
                QPointF(left + 4 * gap, base - ledger * gap / 2),
            )
        clef = SYMBOL_CLEF[symbol]
        reference = (
            2 * engraving.CLEF_SIGNS[clef][1]
        )  # where that clef has its own reference line
        self.draw_clef(
            p,
            clef=clef,
            x=left,
            bottom=base
            - (step - reference)
            * gap
            / 2,  # its reference line goes where the symbol was put
            gap=gap,
            color=color,
            font=look.font,
        )
        p.end()
