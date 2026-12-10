"""
The controls guide on the help pane's Controls tab: how to answer an
exercise with the mouse and the keyboard, with illustrated examples.

Examples
--------
>>> from alto.exercises.library import (
...     ChordConstruction,
...     KeySignatureConstruction,
...     NoteNames,
... )
>>> controls_panel_for(NoteNames()) is None
True
>>> panel = controls_panel_for(ChordConstruction())
>>> assert panel is not None
>>> len(panel.pictures), len(panel.keycaps) > 0
(3, True)
>>> fork = controls_panel_for(KeySignatureConstruction())
>>> assert fork is not None
>>> len(fork.pictures)
3
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from alto.exercises.base import Exercise
from alto.exercises.library import (
    ChordConstruction,
    KeyboardIntervals,
    KeySignatureConstruction,
    KeySignatures,
    OrderOfKeys,
)
from alto.theory.pitch import Note
from alto.ui.appearance.icons import (
    MOUSE_CLICK,
    MOUSE_RIGHT_CLICK,
    MOUSE_WHEEL,
    svg_icon,
)
from alto.ui.appearance.zoom import px
from alto.ui.diagrams.keyboard import KeyboardWidget
from alto.ui.notation.staff import StaffWidget
from alto.ui.notation.staff_input import ScaleInput, SignatureInput
from alto.ui.practice.key_fork import KeyFork
from alto.ui.widgets import vertical_scroll_area

CONTROLS_WIDTH = 420  # width of the open help pane with a guide, at 100% zoom
PICTURE_WIDTH = 190  # width of a staff picture at 100% zoom
FORK_SCALE = 0.75  # a picture of the key fork, beside the real one
MOUSE_SIZE = 28  # size of a mouse picture at 100% zoom
# lines and spaces kept above and below a picture's staff, in gaps
PICTURE_MARGIN = 3
KEYCAP_STYLE = (
    "QLabel {"
    " border: 1px solid palette(mid);"
    " border-bottom-width: 2px;"
    " border-radius: 4px;"
    " background: palette(base);"
    " padding: 0 5px;"
    "}"
)


@dataclass(frozen=True)
class MouseStep:
    """
    One thing to do with the mouse, shown on a picture of the staff.

    Attributes
    ----------
    placed : tuple of str
        The chord's notes already on the staff.
    text : str
        What to do and what it does, as simple HTML.
    mouse : tuple of str
        Mouse pictures from `alto.ui.appearance.icons`, one for each
        way to do it.
    description : str
        The picture in words, for a screen reader.
    pointer : str or None, default None
        The note the pointer is over, drawn pale where it would go.
    sign : int or None, default None
        The sign chosen for the next note.
    selected : str or None, default None
        The note selected, drawn in blue.

    Examples
    --------
    >>> MouseStep(
    ...     placed=("C4",),
    ...     text="Click.",
    ...     mouse=(MOUSE_CLICK,),
    ...     description="A staff.",
    ... ).selected is None
    True
    """

    placed: tuple[str, ...]
    text: str
    mouse: tuple[str, ...]
    description: str
    pointer: str | None = None
    sign: int | None = None
    selected: str | None = None

    stacked: ClassVar[bool] = False  # the picture is beside the words

    def picture(self) -> ScaleInput:
        """
        Draw this step on a small chord staff.

        Returns
        -------
        ScaleInput
            The staff, as `chord_picture` draws it.

        Examples
        --------
        >>> len(CHORD_MOUSE[0].picture().notes)
        1
        """
        return chord_picture(self)


@dataclass(frozen=True)
class ForkStep:
    """
    One thing to do with the mouse, shown on a picture of the key fork.

    Attributes
    ----------
    value : int
        The signature chosen: sharps if positive, flats if negative.
    text : str
        What to do and what it does, as simple HTML.
    mouse : tuple of str
        Mouse pictures from `alto.ui.appearance.icons`, one for each
        way to do it.
    description : str
        The picture in words, for a screen reader.
    hover : int or None, default None
        The number the pointer is over, lit a little.

    Examples
    --------
    >>> ForkStep(
    ...     value=2,
    ...     text="Click.",
    ...     mouse=(MOUSE_CLICK,),
    ...     description="A fork.",
    ... ).hover is None
    True
    """

    value: int
    text: str
    mouse: tuple[str, ...]
    description: str
    hover: int | None = None

    stacked: ClassVar[bool] = True  # the fork is wide: words go below

    def picture(self) -> KeyFork:
        """
        Draw this step on a smaller key fork that only shows, and does
        not take, the mouse or the keyboard.

        Returns
        -------
        KeyFork
            The fork, drawn as the exercise draws it.

        Examples
        --------
        >>> picture = FORK_MOUSE[0].picture()
        >>> picture.value, picture.locked
        (0, True)
        """
        fork = KeyFork(scale=FORK_SCALE)
        fork.set_value(self.value, slide=False)
        fork.light(self.hover)
        fork.locked = True
        fork.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        fork.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        fork.setAccessibleName(self.description)
        fork.setAccessibleDescription("")
        return fork


@dataclass(frozen=True)
class SignatureStep:
    """
    Show the next or selected sign in a D major signature.

    Attributes
    ----------
    editing : bool
        Select the second sharp if placed, or preview it otherwise.
    text : str
        Directions for this step.
    mouse : tuple of str
        Mouse icons shown with the directions.
    description : str
        Accessible description of the staff.

    Examples
    --------
    The placement picture previews C sharp after F sharp.
    """

    editing: bool
    text: str
    mouse: tuple[str, ...]
    description: str
    stacked: ClassVar[bool] = False

    def picture(self) -> SignatureInput:
        """
        Draw the second sharp as it appears during entry or revision.

        Returns
        -------
        SignatureInput
            Read-only staff illustration.

        Examples
        --------
        The editing picture shows the remove button over C sharp.
        """
        staff = SignatureInput()
        staff.compact = True
        staff.margin = PICTURE_MARGIN
        staff.reset_signature("treble", key=2, caption="", starting_slots=[])
        staff.fit_height("treble")
        staff.place_next(Note.parse("F#5"))
        second = Note.parse("C#5")
        if self.editing:
            staff.place_next(second)
            staff.move_slot(-1)
        else:
            staff.show_note(second)
        prepare_staff_picture(staff, description=self.description)
        return staff


class TonicStep:
    """Show how to answer a major-key question with two sharps."""

    stacked = False
    mouse = (MOUSE_CLICK,)
    text = (
        "Click the tonic to submit your answer. Here the staff has two "
        "sharps and the caption asks for major, so click <b>D</b>. "
        "Hover over an answer button to see its keyboard shortcut."
    )

    @staticmethod
    def picture() -> StaffWidget:
        """
        Draw the signature and caption the learner reads.

        Returns
        -------
        StaffWidget
            Treble staff with two sharps and a blank for the tonic.
        """
        # Leave room below the staff for the scale caption.
        staff = StaffWidget(gap=12, margin=5, compact=True)
        staff.show_notes([], key=2, caption="_ Major")
        staff.fit_height("treble")
        prepare_staff_picture(staff, description="Two sharps, labeled Major.")
        return staff


class KeyboardIntervalStep:
    """Show a tritone on the keyboard used in the exercise."""

    stacked = True
    mouse = (MOUSE_CLICK,)
    text = (
        "The highlighted keys are C and F♯, six half steps apart. "
        "Click <b>TT</b> to submit the tritone in any layout. "
        "In <b>Compact</b>, other intervals take two clicks. For a "
        "major third, choose <b>M</b> and <b>3</b> in either order. "
        "The second click submits the answer."
    )

    @staticmethod
    def picture() -> KeyboardWidget:
        """
        Illustrate the six half steps from C to F sharp.

        Returns
        -------
        KeyboardWidget
            An octave with both ends of the tritone highlighted.

        Examples
        --------
        >>> KeyboardIntervalStep.picture().additional_highlights
        {66}
        """
        keyboard = KeyboardWidget()
        keyboard.setFixedWidth(px(PICTURE_WIDTH))
        keyboard.show_keys([60, 66], span=(60, 72))
        keyboard.setAccessibleName("C and F sharp highlighted on the piano.")
        return keyboard


ControlStep = (
    MouseStep | ForkStep | SignatureStep | TonicStep | KeyboardIntervalStep
)


CHORD_MOUSE = (
    MouseStep(
        placed=("C4",),
        pointer="E4",
        text=(
            "<b>Click</b> a line or space to place the next note. A pale "
            "note shows where it will go."
        ),
        mouse=(MOUSE_CLICK,),
        description=(
            "A staff with C placed and a pale E above it where the next "
            "note will go."
        ),
    ),
    MouseStep(
        placed=("C4",),
        pointer="E4",
        sign=-1,
        text=(
            "<b>Right-click</b> or <b>turn the wheel</b> over an empty line "
            "or space to give the next note a sign: none, ♯ or ♭. Then "
            "click to place it."
        ),
        mouse=(
            MOUSE_RIGHT_CLICK,
            MOUSE_WHEEL,
        ),
        description="A staff with C placed and a pale E flat above it.",
    ),
    MouseStep(
        placed=(
            "C4",
            "E4",
            "G4",
        ),
        selected="E4",
        text=(
            "<b>Click</b> a note to select it, in blue, and click it again "
            "to let go. Right-click it or turn the wheel on it to change "
            "its sign. Click the <b>×</b> beside a note you placed to "
            "remove it."
        ),
        mouse=(MOUSE_CLICK,),
        description=(
            "A staff with the chord C, E, G. The E is selected, in blue, "
            "with a remove button beside it."
        ),
    ),
)

CHORD_KEYS = (
    (
        ("↑", "↓"),
        "Move the next note a line or space. Moving onto a note selects it.",
    ),
    (
        ("Page Up", "Page Down"),
        "Move it an octave.",
    ),
    (
        ("A", "…", "G"),
        "Jump to the nearest note with that name.",
    ),
    (
        ("←", "→"),
        (
            "Step the selected note's sign, or the next note's, through "
            "none, ♯ and ♭."
        ),
    ),
    (
        ("+", "-", "0"),
        "Give it a sharp, a flat or a natural.",
    ),
    (
        ("Return",),
        "Place the note. Once every note is placed, answer.",
    ),
    (
        ("Delete",),
        "Remove the selected note, if you placed it.",
    ),
    (
        ("Backspace",),
        "Undo the last change.",
    ),
)


FORK_MOUSE = (
    ForkStep(
        value=0,
        hover=3,
        text=(
            "<b>Click</b> a number to move the circle there. The top row "
            "counts sharps and the bottom row flats. The natural sign at "
            "the left is none, as in C major."
        ),
        mouse=(MOUSE_CLICK,),
        description=(
            "The key fork with its circle on the natural sign and the "
            "pointer over 3 on the sharp row."
        ),
    ),
    ForkStep(
        value=-2,
        text=(
            "Or <b>drag</b> the circle along the fork. It settles on the "
            "nearest number when you let go."
        ),
        mouse=(MOUSE_CLICK,),
        description="The key fork with its circle on 2 flats.",
    ),
    ForkStep(
        value=1,
        text=(
            "Or <b>turn the wheel</b> over the fork or the staff: up for "
            "one more sharp, down for one more flat. The staff shows the "
            "signature you have picked. Press <b>Answer</b> when it is "
            "right."
        ),
        mouse=(MOUSE_WHEEL,),
        description="The key fork with its circle on 1 sharp.",
    ),
)

FORK_KEYS = (
    (
        ("↑", "→"),
        "One sharp more, or one flat fewer.",
    ),
    (
        ("↓", "←"),
        "One flat more, or one sharp fewer.",
    ),
    (
        ("Home",),
        "Back to none, the natural sign.",
    ),
    (
        ("Return",),
        "Answer.",
    ),
)


SIGNATURE_MOUSE = (
    SignatureStep(
        editing=False,
        text=(
            "Choose <b>♯</b> or <b>♭</b>, then click a line or space. "
            "The pale sign previews the pitch. Each new sign fills the "
            "leftmost open position, skipping printed signs."
        ),
        mouse=(MOUSE_CLICK,),
        description="Treble staff with F sharp placed and C sharp in preview.",
    ),
    SignatureStep(
        editing=True,
        text=(
            "Hover over a sign you placed. It turns blue and the pointer "
            "becomes a hand. Click to select it, then click an empty spot "
            "at the new pitch or choose another accidental. Right-click or "
            "scroll over the sign to switch between sharp and flat. Click "
            "<b>×</b> to remove it. <b>Undo</b> reverses the last edit."
        ),
        mouse=(MOUSE_CLICK, MOUSE_RIGHT_CLICK, MOUSE_WHEEL),
        description="C sharp selected in blue with a remove button above it.",
    ),
)

SIGNATURE_KEYS = (
    (("+", "−"), "Choose a sharp or flat. ← and → switch between them."),
    (("↑", "↓"), "Move one line or space."),
    (("Page Up", "Page Down"), "Move an octave."),
    (("A", "…", "G"), "Jump to the nearest pitch with that letter."),
    (
        ("Shift+←", "Shift+→"),
        "Revisit an editable sign or the next open position.",
    ),
    (("P",), "Place the sign or apply the new pitch to the selected sign."),
    (("Delete",), "Remove the selected sign."),
    (("Backspace",), "Undo the last placement, revision, or removal."),
    (("Return",), "Submit the signature, including an empty one."),
)


def chord_picture(step: MouseStep) -> ScaleInput:
    """
    Draw a step on a small chord staff that only shows, and does not
    take, the mouse or the keyboard.

    Parameters
    ----------
    step : MouseStep
        The notes placed, the pointer's note and its sign, and the note
        selected.

    Returns
    -------
    ScaleInput
        The staff, drawn as the exercise draws it.

    Examples
    --------
    >>> chosen = chord_picture(CHORD_MOUSE[2])
    >>> [str(n) for n in chosen.notes], str(chosen.focus)
    (['C4', 'E4', 'G4'], 'E4')
    >>> signed = chord_picture(CHORD_MOUSE[1])
    >>> [str(n) for n in signed.columns[0]]
    ['C4', 'E♭4']
    """
    staff = ScaleInput()
    staff.compact = True
    staff.margin = PICTURE_MARGIN
    staff.reset_scale("treble", slots=3, stacked=True)
    staff.fit_height("treble")
    for name in step.placed:
        staff.place_next(Note.parse(name))
    if step.sign is not None:
        staff.accidental = step.sign
        staff.refresh_preview()
    if step.selected is not None:
        start = staff.caret if staff.caret is not None else staff.caret_start()
        staff.move_cursor(Note.parse(step.selected).diatonic - start)
    if step.pointer is not None:
        staff.show_note(Note.parse(step.pointer))
    prepare_staff_picture(staff, description=step.description)
    return staff


def prepare_staff_picture(staff: StaffWidget, *, description: str) -> None:
    """
    Size and label a staff illustration for the Controls tab.

    Parameters
    ----------
    staff : StaffWidget
        Staff illustrating the question or a placement.
    description : str
        Screen reader description of the example.

    Examples
    --------
    Tab skips the picture while navigating the guide.
    """
    staff.setFixedWidth(px(PICTURE_WIDTH))
    staff.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    staff.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    staff.setAccessibleName(description)


def keycap(name: str) -> QLabel:
    """
    Draw a key's name on a key cap.

    Parameters
    ----------
    name : str
        The key's name. An ellipsis is written plainly, between caps.

    Returns
    -------
    QLabel
        The key cap.

    Examples
    --------
    >>> keycap("Return").text()
    'Return'
    >>> keycap("…").styleSheet()
    ''
    """
    label = QLabel(name)
    if name != "…":
        label.setStyleSheet(KEYCAP_STYLE)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumWidth(px(24))
    return label


class ControlsPanel(QWidget):
    """
    Explain how to answer with the mouse and the keyboard.

    Attributes
    ----------
    pictures : list of StaffWidget, KeyFork or KeyboardWidget
        The pictures of the mouse steps, in order.
    keycaps : list of QLabel
        The key caps of the keyboard list, in order.

    Examples
    --------
    >>> panel = ControlsPanel(
    ...     intro="Use either.",
    ...     mouse=CHORD_MOUSE[:1],
    ...     keys=CHORD_KEYS[:1],
    ... )
    >>> len(panel.pictures), [k.text() for k in panel.keycaps]
    (1, ['↑', '↓'])
    """

    def __init__(
        self,
        intro: str,
        *,
        mouse: tuple[ControlStep, ...],
        keys: tuple[tuple[tuple[str, ...], str], ...],
    ) -> None:
        """
        Lay out the mouse steps with their pictures, then the keys,
        under the help pane's switch, which names the guide.

        Parameters
        ----------
        intro : str
            A sentence or two above the lists.
        mouse : tuple of ControlStep
            The illustrated mouse steps. Keyword-only.
        keys : tuple of (tuple of str, str)
            The keys and what they do. Keyword-only.

        Examples
        --------
        The lists scroll under the introduction when the pane is short.
        """
        super().__init__()
        self.pictures: list[StaffWidget | KeyFork | KeyboardWidget] = []
        self.keycaps: list[QLabel] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        about = QLabel(intro)
        about.setWordWrap(True)
        layout.addWidget(about)
        body = QWidget()
        contents = QVBoxLayout(body)
        contents.setContentsMargins(0, px(4), px(4), 0)
        contents.setSpacing(px(10))
        contents.addWidget(QLabel("<b>Mouse</b>"))
        for step in mouse:
            contents.addWidget(self._mouse_row(step))
        contents.addSpacing(px(8))
        contents.addWidget(QLabel("<b>Keyboard</b>"))
        contents.addWidget(self._key_list(keys))
        contents.addStretch()
        layout.addWidget(vertical_scroll_area(body), 1)

    def _mouse_row(
        self,
        step: ControlStep,
    ) -> QWidget:
        """
        Put a step's picture beside its mouse pictures and text, or
        above them if the picture is wide.

        Parameters
        ----------
        step : ControlStep
            The step to show.

        Returns
        -------
        QWidget
            The row.

        Examples
        --------
        A staff is on the left and the words wrap beside it; a fork is
        on top, with the words under it.
        """
        row = QWidget()
        lay = QVBoxLayout(row) if step.stacked else QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(px(10))
        picture = step.picture()
        self.pictures.append(picture)
        lay.addWidget(
            picture,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )
        words = QVBoxLayout()
        words.setSpacing(px(4))
        icons = QHBoxLayout()
        icons.setSpacing(px(2))
        ink = self.palette().text().color()
        for drawing in step.mouse:
            icon = QLabel()
            icon.setPixmap(
                svg_icon(drawing, color=ink, size=MOUSE_SIZE).pixmap(
                    QSize(px(MOUSE_SIZE), px(MOUSE_SIZE)),
                ),
            )
            icons.addWidget(icon)
        icons.addStretch()
        words.addLayout(icons)
        text = QLabel(step.text)
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignmentFlag.AlignTop)
        words.addWidget(text)
        words.addStretch()
        lay.addLayout(words, 1)
        return row

    def _key_list(
        self,
        keys: tuple[tuple[tuple[str, ...], str], ...],
    ) -> QWidget:
        """
        List the keys on their caps, with what each does beside them.

        Parameters
        ----------
        keys : tuple of (tuple of str, str)
            The keys and what they do.

        Returns
        -------
        QWidget
            A two-column grid.

        Examples
        --------
        Each row's keys share the left-hand column.
        """
        grid_box = QWidget()
        grid = QGridLayout(grid_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(px(12))
        grid.setVerticalSpacing(px(8))
        for row, (names, meaning) in enumerate(keys):
            caps = QHBoxLayout()
            caps.setSpacing(px(4))
            for name in names:
                cap = keycap(name)
                caps.addWidget(cap)
                self.keycaps.append(cap)
            caps.addStretch()
            grid.addLayout(caps, row, 0, Qt.AlignmentFlag.AlignTop)
            text = QLabel(meaning)
            text.setWordWrap(True)
            grid.addWidget(text, row, 1, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(1, 1)
        return grid_box


# each exercise with a guide: its introduction, mouse steps and keys
_GUIDES: dict[
    type[Exercise],
    tuple[
        str,
        tuple[ControlStep, ...],
        tuple[tuple[tuple[str, ...], str], ...],
    ],
] = {
    KeyboardIntervals: (
        (
            "Answer with the buttons below the piano. Hover over a button "
            "to see its shortcut when one is assigned."
        ),
        (KeyboardIntervalStep(),),
        (
            (
                ("1", "…", "9", "0"),
                (
                    "Choose by button position. Use 1 for "
                    "the first button and 0 for the tenth."
                ),
            ),
            (
                ("A", "S", "D", "…"),
                (
                    "In Compact mode, the first nine interval "
                    "numbers use A, S, D, F, G, H, J, K, and L in order."
                ),
            ),
            (
                ("Tab", "Space"),
                (
                    "Press Tab to reach any answer button, then Space "
                    "to choose it."
                ),
            ),
        ),
    ),
    KeySignatures: (
        "Read the signature together with the caption below the staff.",
        (TonicStep(),),
        (
            (
                ("1", "…", "9"),
                "With up to nine answers, use the number in the tooltip.",
            ),
            (
                ("A", "…", "G"),
                "With ten or more answers, use the letter for a natural.",
            ),
            (
                ("Shift+F",),
                "In letter shortcuts, add Shift for a sharp, as in F♯.",
            ),
            (
                ("Ctrl+B",),
                "For a flat such as B♭, add Ctrl (Command on macOS).",
            ),
        ),
    ),
    OrderOfKeys: (
        "Write the signs from left to right, then press Answer.",
        SIGNATURE_MOUSE,
        SIGNATURE_KEYS,
    ),
    ChordConstruction: (
        "Build the chord with the mouse, the keyboard, or both.",
        CHORD_MOUSE,
        CHORD_KEYS,
    ),
    KeySignatureConstruction: (
        (
            "Pick the number of sharps or flats on the fork under the "
            "staff, with the mouse or the keyboard."
        ),
        FORK_MOUSE,
        FORK_KEYS,
    ),
}


def controls_panel_for(exercise: Exercise) -> ControlsPanel | None:
    """
    Return the controls guide for an exercise's help pane.

    Parameters
    ----------
    exercise : Exercise
        The exercise.

    Returns
    -------
    ControlsPanel or None
        The guide, or None for an exercise without one.

    Examples
    --------
    >>> from alto.exercises.library import NoteNames
    >>> controls_panel_for(NoteNames()) is None
    True
    """
    for kind, (intro, mouse, keys) in _GUIDES.items():
        if isinstance(exercise, kind):
            return ControlsPanel(intro, mouse=mouse, keys=keys)
    return None
