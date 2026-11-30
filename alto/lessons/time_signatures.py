"""
A rhythm lesson on reading time signatures, from the two numbers to
simple and compound meters.
"""

from __future__ import annotations

import random
from fractions import Fraction

from alto.lessons.base import Lesson, Step, Task
from alto.settings import (
    COMPOUND_METERS,
    beat_length,
    beat_note,
)

BEAT_NOTES = {2: "Half note", 4: "Quarter note", 8: "Eighth note"}
"The note that gets one beat in a simple meter, by bottom number."

_GROUPINGS = {2: "Duple", 3: "Triple", 4: "Quadruple"}
_SIMPLE = ((2, 4), (3, 4), (4, 4), (2, 2), (3, 2), (3, 8))
_CLASSIFIED = (
    (2, 4),
    (3, 4),
    (4, 4),
    (6, 8),
    (9, 8),
    (12, 8),
)
# A measure's opening notes, and the one note that completes it.
_UNFINISHED = (
    ((3, 4), ("half",), "quarter"),
    ((3, 4), ("quarter",), "half"),
    ((4, 4), ("half", "quarter"), "quarter"),
    ((4, 4), ("quarter",), "dotted-half"),
    ((4, 4), ("half",), "half"),
    ((2, 4), ("quarter",), "quarter"),
    ((2, 2), ("half",), "half"),
)
_NOTE_NAMES = {
    "quarter": "quarter note",
    "half": "half note",
    "dotted-half": "dotted half note",
}


# The cut time sign, U+1D135 in Noto Music, filling the icon's height.
_TIME_SIGNATURE_ICON = (
    '<path fill="COLOR" d="'
    "M12.22 23.50L11.40 23.50L11.40 18.79C10.39 18.63 9.51 18.20 8.74"
    " 17.51C7.97 16.81 7.37 15.94 6.94 14.90C6.51 13.85 6.29 12.73"
    " 6.29 11.54C6.29 10.55 6.52 9.61 6.98 8.71C7.44 7.82 8.06 7.05"
    " 8.83 6.41C9.61 5.77 10.47 5.36 11.40 5.18L11.40 0.50L12.22 0.50"
    "L12.22 5.07C12.31 5.06 12.42 5.05 12.57 5.05C13.41 5.05 14.22"
    " 5.23 14.99 5.59C15.76 5.95 16.38 6.43 16.87 7.04C17.36 7.64"
    " 17.60 8.32 17.60 9.08C17.60 9.74 17.37 10.31 16.92 10.78C16.47"
    " 11.25 15.90 11.49 15.22 11.49C14.60 11.49 14.10 11.30 13.70"
    " 10.93C13.31 10.56 13.11 10.10 13.11 9.54C13.11 9.03 13.25 8.61"
    " 13.54 8.28C13.83 7.95 14.15 7.71 14.49 7.56C14.69 7.47 14.93"
    " 7.40 15.22 7.35C15.51 7.29 15.65 7.20 15.65 7.08C15.65 6.86"
    " 15.52 6.66 15.26 6.48C15.00 6.30 14.68 6.16 14.31 6.05C13.94"
    " 5.94 13.58 5.89 13.22 5.89C13.04 5.89 12.86 5.90 12.70 5.93"
    "C12.54 5.95 12.38 5.99 12.22 6.02L12.22 17.82C12.47 17.87 12.76"
    " 17.90 13.08 17.90C13.98 17.90 14.80 17.49 15.54 16.68C16.28"
    " 15.87 16.76 14.78 16.98 13.41L17.71 13.41C17.64 14.45 17.36"
    " 15.39 16.90 16.21C16.43 17.03 15.80 17.68 15.00 18.14C14.21"
    " 18.61 13.30 18.85 12.27 18.85L12.22 18.85L12.22 23.50M11.40"
    " 17.49L11.40 6.40C10.88 6.78 10.48 7.34 10.20 8.10C9.92 8.86 9.78"
    " 10.04 9.78 11.65C9.78 12.05 9.79 12.43 9.79 12.80C9.80 13.17"
    " 9.82 13.53 9.84 13.89C9.87 14.63 10.01 15.34 10.24 16.00C10.47"
    " 16.67 10.86 17.17 11.40 17.49Z"
    '"/>'
)


def signature(meter: tuple[int, int]) -> str:
    """
    Write a time signature as text.

    Parameters
    ----------
    meter : tuple of int
        Numerator and denominator.

    Returns
    -------
    str
        The two numbers with a slash.

    Examples
    --------
    >>> signature((6, 8))
    '6/8'
    """
    return f"{meter[0]}/{meter[1]}"


def classify(meter: tuple[int, int]) -> str:
    """
    Name a meter by how its beat divides and how many beats a measure
    has, as Beat Identification does.

    Parameters
    ----------
    meter : tuple of int
        Numerator and denominator.

    Returns
    -------
    str
        Such as "Simple triple" or "Compound duple".

    Examples
    --------
    >>> classify((3, 4)), classify((12, 8))
    ('Simple triple', 'Compound quadruple')
    """
    beats = beats_per_measure(meter)
    kind = "Compound" if meter in COMPOUND_METERS else "Simple"
    return f"{kind} {_GROUPINGS[beats].lower()}"


def beats_per_measure(meter: tuple[int, int]) -> int:
    """
    Count the beats a listener taps in one measure.

    Parameters
    ----------
    meter : tuple of int
        Numerator and denominator.

    Returns
    -------
    int
        The top number, or a third of it in a compound meter.

    Examples
    --------
    >>> beats_per_measure((4, 4)), beats_per_measure((9, 8))
    (4, 3)
    """
    return meter[0] // 3 if meter in COMPOUND_METERS else meter[0]


def _count(beats: Fraction) -> str:
    """
    Say a number of beats in words.

    Parameters
    ----------
    beats : Fraction
        A whole number of beats.

    Returns
    -------
    str
        Such as "1 beat" or "3 beats".

    Examples
    --------
    >>> _count(Fraction(1)), _count(Fraction(3))
    ('1 beat', '3 beats')
    """
    return f"{beats} beat" + ("" if beats == 1 else "s")


def which_beat_note(rng: random.Random) -> Task:
    """
    Ask which note the bottom number of a simple time signature names.

    Parameters
    ----------
    rng : random.Random
        Chooses the signature.

    Returns
    -------
    Task
        A question answered with a note value.

    Examples
    --------
    >>> task = which_beat_note(random.Random(0))
    >>> task.prompt, task.correct
    ('In <b>2/2</b>, which note gets one beat?', 'Half note')
    """
    meter = rng.choice(_SIMPLE)
    top, bottom = meter
    note = BEAT_NOTES[bottom]
    return Task(
        prompt=f"In <b>{signature(meter)}</b>, which note gets one beat?",
        choices=tuple(BEAT_NOTES.values()),
        correct=note,
        hint=(
            "Read the bottom number. It splits a whole note: 2 for "
            "halves, 4 for quarters, 8 for eighths."
        ),
        explanation=(
            f"The bottom number {bottom} names the {note.lower()}, and the "
            f"top number says {top} of them fill a measure."
        ),
    )


def name_the_grouping(rng: random.Random) -> Task:
    """
    Ask whether a simple time signature is duple, triple or quadruple.

    Parameters
    ----------
    rng : random.Random
        Chooses the signature.

    Returns
    -------
    Task
        A question answered with a grouping.

    Examples
    --------
    >>> task = name_the_grouping(random.Random(0))
    >>> task.prompt, task.correct
    ('Is <b>2/2</b> duple, triple, or quadruple?', 'Duple')
    """
    meter = rng.choice(_SIMPLE)
    grouping = _GROUPINGS[meter[0]]
    return Task(
        prompt=f"Is <b>{signature(meter)}</b> duple, triple, or quadruple?",
        choices=tuple(_GROUPINGS.values()),
        correct=grouping,
        hint="Count the beats in a measure with the top number.",
        explanation=(
            f"{signature(meter)} has {meter[0]} beats in a measure, so "
            f"it is {grouping.lower()}."
        ),
    )


def fill_the_measure(rng: random.Random) -> Task:
    """
    Ask which single note completes a measure that has begun.

    Parameters
    ----------
    rng : random.Random
        Chooses the signature and the notes already written.

    Returns
    -------
    Task
        A question answered with a note value.

    Examples
    --------
    >>> task = fill_the_measure(random.Random(7))
    >>> "a half note and a quarter note." in task.prompt
    True
    >>> print(task.explanation)  # doctest: +NORMALIZE_WHITESPACE
    4/4 holds 4 beats. The half note and the quarter note take 3 beats,
    leaving 1 beat for a quarter note.
    """
    meter, written, answer = rng.choice(_UNFINISHED)
    beat = beat_length(meter)
    used = sum(beat_note(value)[2] for value in written) / beat
    left = meter[0] - used
    named = [_NOTE_NAMES[value] for value in written]
    opening = " and a ".join(named)
    takes = "take" if len(named) > 1 else "takes"
    the = "The " + " and the ".join(named)
    return Task(
        prompt=(
            f"A measure of <b>{signature(meter)}</b> begins with a "
            f"{opening}. Which note fills the rest of it?"
        ),
        choices=tuple(name.capitalize() for name in _NOTE_NAMES.values()),
        correct=_NOTE_NAMES[answer].capitalize(),
        hint=(
            "Count the beats the measure needs, take away the beats "
            "already written, and find the note that lasts that long."
        ),
        explanation=(
            f"{signature(meter)} holds {_count(Fraction(meter[0]))}. "
            f"{the} {takes} {_count(used)}, leaving {_count(left)} "
            f"for a {_NOTE_NAMES[answer]}."
        ),
    )


def simple_or_compound(rng: random.Random) -> Task:
    """
    Ask for a time signature's full classification.

    Parameters
    ----------
    rng : random.Random
        Chooses the signature and the wrong choices.

    Returns
    -------
    Task
        A question with three classifications to choose from.

    Examples
    --------
    >>> task = simple_or_compound(random.Random(3))
    >>> task.correct in task.choices and len(task.choices)
    3
    """
    meter = rng.choice(_CLASSIFIED)
    correct = classify(meter)
    others = [classify(other) for other in _CLASSIFIED if other != meter]
    choices = [correct, *rng.sample(others, 2)]
    rng.shuffle(choices)
    beats = beats_per_measure(meter)
    if meter in COMPOUND_METERS:
        why = (
            f"Its eighth notes group in threes, so {meter[0]} eighths "
            f"make {beats} dotted-quarter beats."
        )
    else:
        why = (
            f"Its {BEAT_NOTES[meter[1]].lower()} beats divide in two, "
            f"and there are {beats} of them."
        )
    return Task(
        prompt=f"How would you describe <b>{signature(meter)}</b>?",
        choices=tuple(choices),
        correct=correct,
        hint=(
            "A top number of 6, 9 or 12 over 8 means compound: divide "
            "it by three to count the beats."
        ),
        explanation=f"{signature(meter)} is {correct.lower()}. {why}",
    )


TIME_SIGNATURES = Lesson(
    key="time-signatures",
    title="Time Signatures",
    category="Rhythm",
    about=(
        "Read the two numbers at the start of a rhythm, and hear how "
        "they group the beats into simple and compound meters."
    ),
    summary="Read time signatures and feel simple and compound meter.",
    exercise="BeatIdentification",
    related_exercises=("BeatConstruction",),
    icon=_TIME_SIGNATURE_ICON,
    steps=(
        Step(
            title="Beats come in groups",
            text=(
                "<p>Music rarely counts “one, one, one.” Its beats fall "
                "into groups, and the first beat of each group, the "
                "<b>downbeat</b>, feels strongest. A <b>measure</b> holds "
                "one group, and a bar line ends it.</p>"
                "<p>The <b>time signature</b> at the start says how the "
                "beats are grouped. Listen to two measures of 4/4. The "
                "click on beat one is loudest, beat three is a little "
                "softer, and beats two and four are lightest. Count "
                "“<b>one</b>, two, three, four” with it.</p>"
            ),
            rhythm=("quarter",) * 8,
            rhythm_meter=(4, 4),
            accent_beats=True,
            hear_label="Hear two measures of 4/4",
        ),
        Step(
            title="The top number",
            text=(
                "<p>The <b>top number</b> says how many beats fill a "
                "measure. In 3/4 there are three. A half note takes two "
                "of them, so the first measure here is a half note and "
                "then a quarter note.</p>"
                "<p>Count “<b>one</b>, two, three” as you listen. The "
                "strong click returns every three beats.</p>"
            ),
            rhythm=("half", "quarter", "quarter", "quarter", "quarter"),
            rhythm_meter=(3, 4),
            accent_beats=True,
            hear_label="Hear 3/4",
            single_question=True,
            make_task=lambda _rng: Task(
                prompt="How many beats does each measure of 3/4 have?",
                choices=("2", "3", "4"),
                correct="3",
                hint="Read the top number of the time signature.",
                explanation=(
                    "The top number is 3, so three beats fill each "
                    "measure: a half note and a quarter note, or three "
                    "quarter notes."
                ),
            ),
        ),
        Step(
            title="The bottom number",
            text=(
                "<p>The <b>bottom number</b> names the note that gets one "
                "beat. Think of it as splitting a whole note: 2 means "
                "half notes, 4 means quarter notes, and 8 means eighth "
                "notes.</p>"
                "<p>This example is in 2/2, so a measure holds two "
                "half-note beats. The whole note in the second measure "
                "lasts both of them. Each beat is as long as a half "
                "note, so count “<b>one</b>, two” slowly.</p>"
            ),
            rhythm=("half", "half", "whole"),
            rhythm_meter=(2, 2),
            accent_beats=True,
            hear_label="Hear 2/2",
            make_task=which_beat_note,
        ),
        Step(
            title="Duple, triple, and quadruple",
            text=(
                "<p>A meter is named for the beats in its measure. "
                "<b>Duple</b> meter has two, strong and weak, like a "
                "march. <b>Triple</b> meter has three, strong, weak, "
                "weak, like a waltz. <b>Quadruple</b> meter has four, "
                "with a lighter accent on beat three.</p>"
                "<p>This example is in 2/4. In the first measure, "
                "two eighth notes share the second beat. Their clicks "
                "are softer, because they fall inside a beat rather "
                "than on one.</p>"
            ),
            rhythm=("quarter", "eighth", "eighth", "quarter", "quarter"),
            rhythm_meter=(2, 4),
            accent_beats=True,
            hear_label="Hear 2/4",
            make_task=name_the_grouping,
        ),
        Step(
            title="Filling a measure",
            text=(
                "<p>Every measure holds exactly the time its signature "
                "asks for, no more and no less. In 3/4, a "
                "<b>dotted half note</b> fills a measure by itself: the "
                "dot adds half of the half note’s two beats.</p>"
                "<p>The second measure fills the same three beats with "
                "a quarter note and a half note.</p>"
            ),
            rhythm=("dotted-half", "quarter", "half"),
            rhythm_meter=(3, 4),
            accent_beats=True,
            hear_label="Hear the two measures",
            make_task=fill_the_measure,
        ),
        Step(
            title="Compound meter: 6/8",
            text=(
                "<p>In 2/4, 3/4 and 4/4, each beat divides into two. "
                "These are <b>simple</b> meters. In a <b>compound</b> "
                "meter, each beat divides into three.</p>"
                "<p>6/8 holds six eighth notes, but you do not tap six "
                "beats. The eighths are beamed in two groups of three, "
                "and each group is one beat as long as a "
                "<b>dotted quarter note</b>. Count "
                "“<b>one</b>-la-li, two-la-li.” 3/4 also holds six "
                "eighths, in three groups of two. Its beats and accents "
                "fall in different places.</p>"
            ),
            rhythm=("eighth",) * 6 + ("dotted-quarter", "dotted-quarter"),
            rhythm_meter=(6, 8),
            accent_beats=True,
            hear_label="Hear 6/8",
            single_question=True,
            make_task=lambda _rng: Task(
                prompt="How many beats do you tap in a measure of 6/8?",
                choices=("2", "3", "6"),
                correct="2",
                hint="Tap once for each group of three eighth notes.",
                explanation=(
                    "Six eighth notes make two groups of three, so a "
                    "measure of 6/8 has two dotted-quarter beats. It is "
                    "compound duple."
                ),
            ),
        ),
        Step(
            title="Simple and compound",
            text=(
                "<p>When the top number is 2, 3 or 4, the meter is "
                "<b>simple</b>, and the top number is the count of "
                "beats.</p>"
                "<p>With 6, 9 or 12 over 8, the meter is "
                "<b>compound</b>. "
                "Divide the top number by three to count the beats: "
                "6/8 is duple, 9/8 is triple, and 12/8 is quadruple. "
                "This example is in 9/8, with three dotted-quarter "
                "beats.</p>"
                "<p>In <b>Beat Identification</b>, listen to and read "
                "two measures to name their time signature or meter. "
                "<b>Beat Construction</b> asks you to mark where each "
                "beat falls.</p>"
            ),
            rhythm=(
                "dotted-quarter",
                "eighth",
                "eighth",
                "eighth",
                "dotted-quarter",
            ),
            rhythm_meter=(9, 8),
            accent_beats=True,
            hear_label="Hear 9/8",
            make_task=simple_or_compound,
            closing=True,
        ),
    ),
)
