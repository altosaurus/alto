"""
The options guide on the help pane's Options tab: what each of an
exercise's settings does, under the name the settings pane gives it.

Examples
--------
>>> from alto.exercises.library import (
...     KeySignatureConstruction,
...     NoteNames,
... )
>>> options_guide_for(NoteNames()) is None
True
>>> guide = options_guide_for(KeySignatureConstruction())
>>> assert guide is not None
>>> [name.text() for name in guide.names]
['Clefs', 'Scales', 'Key signatures', 'Next Question']
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from alto.exercises.base import Exercise
from alto.exercises.library import (
    KeyboardIntervals,
    KeySignatureConstruction,
    KeySignatures,
    OrderOfKeys,
)
from alto.ui.appearance.icons import (
    SLIDERS,
    svg_icon,
)
from alto.ui.appearance.zoom import px
from alto.ui.widgets import vertical_scroll_area

ICON_SIZE = 24  # the sliders button's picture, at 100% zoom


@dataclass(frozen=True)
class OptionNote:
    """
    One setting and what it does.

    Attributes
    ----------
    name : str
        The setting's name, as its row in the settings pane shows it.
    text : str
        What it does, as simple HTML.

    Examples
    --------
    >>> OptionNote(name="Clefs", text="Which clefs.").name
    'Clefs'
    """

    name: str
    text: str


NEXT_QUESTION = OptionNote(
    name="Next Question",
    text=(
        "What happens after you answer. <b>Immediately</b> moves on "
        "without the animation. <b>Wait</b> shows the feedback and stays "
        "until you press <b>Next</b>. <b>After Animation</b>, the "
        "default, moves on when the feedback finishes. Each exercise "
        "remembers its own choice."
    ),
)

KEY_CONSTRUCTION_OPTIONS = (
    OptionNote(
        name="Clefs",
        text=(
            "The clefs the blank staff can be drawn in; each question "
            "picks one. A signature means the same in every clef, but "
            "its sharps and flats sit on different lines and spaces, so "
            "adding a clef is a new thing to learn. One always stays "
            "chosen."
        ),
    ),
    OptionNote(
        name="Scales",
        text=(
            "The kinds of key the name under the staff can ask for: "
            "major, minor, and the other modes. A mode has the signature "
            "of a major key, started from another of its notes: D Dorian "
            "has the signature of C major, with no sharps or flats."
        ),
    ),
    OptionNote(
        name="Key signatures",
        text=(
            "The signatures that can be asked for, from seven flats to "
            "seven sharps. Each question picks one of them and one of "
            "the scales, then names the key they make: two sharps in "
            "Dorian asks for E Dorian."
        ),
    ),
    OptionNote(
        name=NEXT_QUESTION.name,
        text=NEXT_QUESTION.text + " Turn on <b>Submit on click</b> "
        "to answer by clicking a number or the natural sign.",
    ),
)

KEY_IDENTIFICATION_OPTIONS = (
    OptionNote(
        name="Clefs",
        text="Choose the clefs you want to read. A clef changes where the "
        "sharps and flats appear on the staff. The key stays the same.",
    ),
    OptionNote(
        name="Scales",
        text="Choose which scales and modes can appear in the caption. "
        "For example, one flat gives F major or D minor.",
    ),
    OptionNote(
        name="Key signatures",
        text="Choose which signatures can appear, from seven flats to seven "
        "sharps. Include the empty signature to practice reading a key "
        "with no sharps or flats.",
    ),
    OptionNote(
        name="Buttons",
        text="<b>All</b> shows every tonic available for your selected "
        "scales and signatures. Choose <b>Limited</b> and set "
        "<b>Button count</b> to cap the number of answers per question.",
    ),
    NEXT_QUESTION,
)

ORDER_OF_KEYS_OPTIONS = (
    OptionNote(
        name="Clefs",
        text="Choose the clefs to practice. The clef determines which "
        "line or space each sharp or flat belongs on.",
    ),
    OptionNote(
        name="Scales",
        text="Choose the kinds of keys that appear in the prompt, such as "
        "major, minor, or Dorian.",
    ),
    OptionNote(
        name="Key Signatures",
        text="Choose which signatures to practice, from seven flats through "
        "an empty signature to seven sharps.",
    ),
    OptionNote(
        name="Starting Accidentals",
        text="Choose how many sharps or flats are already printed. "
        "<b>0</b> starts with a blank staff. For example, <b>2 ♭</b> "
        "supplies two flats in their written positions. Fill in the missing "
        "signs around them. The available counts depend on the key signatures "
        "you selected.",
    ),
    NEXT_QUESTION,
)


class OptionsGuide(QWidget):
    """
    Explain what each of an exercise's settings does.

    Attributes
    ----------
    names : list of QLabel
        The settings' names, in the order of the settings pane.

    Examples
    --------
    >>> guide = OptionsGuide(
    ...     "Choose them in the settings.",
    ...     options=(NEXT_QUESTION,),
    ... )
    >>> [name.text() for name in guide.names]
    ['Next Question']
    """

    def __init__(
        self,
        intro: str,
        *,
        options: tuple[OptionNote, ...],
    ) -> None:
        """
        Lay out the sliders button's picture beside the introduction,
        then each setting's name and what it does.

        Parameters
        ----------
        intro : str
            A sentence or two above the list.
        options : tuple of OptionNote
            The settings, in the order of the settings pane.
            Keyword-only.

        Examples
        --------
        The list scrolls under the introduction when the pane is short.
        """
        super().__init__()
        self.names: list[QLabel] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.setSpacing(px(8))
        sliders = QLabel()
        sliders.setPixmap(
            svg_icon(
                SLIDERS,
                color=self.palette().text().color(),
                size=ICON_SIZE,
            ).pixmap(QSize(px(ICON_SIZE), px(ICON_SIZE))),
        )
        sliders.setAccessibleName("The sliders button")
        top.addWidget(sliders, 0, Qt.AlignmentFlag.AlignTop)
        about = QLabel(intro)
        about.setWordWrap(True)
        top.addWidget(about, 1)
        layout.addLayout(top)
        body = QWidget()
        contents = QVBoxLayout(body)
        contents.setContentsMargins(0, px(4), px(4), 0)
        contents.setSpacing(px(4))
        for note in options:
            name = QLabel(note.name)
            name.setStyleSheet("font-weight: bold;")
            self.names.append(name)
            contents.addSpacing(px(8))
            contents.addWidget(name)
            text = QLabel(note.text)
            text.setWordWrap(True)
            text.setTextFormat(Qt.TextFormat.RichText)
            contents.addWidget(text)
        contents.addStretch()
        layout.addWidget(vertical_scroll_area(body), 1)


# each exercise with a guide: its introduction and its settings
_GUIDES: dict[type[Exercise], tuple[str, tuple[OptionNote, ...]]] = {
    KeyboardIntervals: (
        (
            "Open the exercise settings with the sliders button. With SM-2 or "
            "FSRS scheduling, Daily Limits sets how many new questions and "
            "reviews you can see each day."
        ),
        (
            OptionNote(
                name="Range",
                text="Drag across the piano or use the arrows to set the "
                "lowest and highest keys. Both highlighted notes will fit "
                "inside this range. <b>Entire keyboard</b> uses the full "
                "available range. The default range is C3–C5.",
            ),
            OptionNote(
                name="Intervals",
                text="Check individual intervals, or use <b>From</b> and "
                "<b>To</b> to select a span. Only distances that fit your "
                "keyboard range are available. Widen the range to practice "
                "intervals larger than an octave. <b>Select all</b> includes "
                "all distances that fit. Turn it off to restore your choices.",
            ),
            OptionNote(
                name="Buttons",
                text="<b>Limited</b> shows up to the <b>Button count</b> "
                "you set (six by default). <b>All</b> shows every selected "
                "interval in order. <b>Compact</b> separates quality and "
                "interval number into two groups. TT has its own button.",
            ),
            NEXT_QUESTION,
        ),
    ),
    KeySignatures: (
        (
            "Open the exercise settings with the sliders button. With SM-2 "
            "or FSRS scheduling, Daily Limits also lets you set the number "
            "of new questions and reviews for each day."
        ),
        KEY_IDENTIFICATION_OPTIONS,
    ),
    OrderOfKeys: (
        "Use the sliders button to change the settings for Order of Keys.",
        ORDER_OF_KEYS_OPTIONS,
    ),
    KeySignatureConstruction: (
        (
            "Open the settings with the sliders button. A change applies "
            "from the next question, and these settings are kept apart "
            "from Key Signature Identification's."
        ),
        KEY_CONSTRUCTION_OPTIONS,
    ),
}


def options_guide_for(exercise: Exercise) -> OptionsGuide | None:
    """
    Return the options guide for an exercise's help pane.

    Parameters
    ----------
    exercise : Exercise
        The exercise.

    Returns
    -------
    OptionsGuide or None
        The guide, or None for an exercise without one.

    Examples
    --------
    >>> from alto.exercises.library import NoteNames
    >>> options_guide_for(NoteNames()) is None
    True
    """
    for kind, (intro, options) in _GUIDES.items():
        if isinstance(exercise, kind):
            return OptionsGuide(intro, options=options)
    return None
