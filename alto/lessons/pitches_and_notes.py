"""
A first lesson connecting a sound, a piano key, and a written note.
"""

import random

from alto.lessons.base import Lesson, Staff, Step, Task
from alto.theory.pitch import Note

WHITE_LETTERS = "CDEFGAB"


def find_white_key(rng: random.Random) -> Task:
    """
    Ask for a white key between D4 and B4, to be played on the lesson
    keyboard.

    Parameters
    ----------
    rng : random.Random
        Chooses the letter.

    Returns
    -------
    Task
        The question, answered by playing the key.

    Examples
    --------
    >>> task = find_white_key(random.Random(1))
    >>> task.prompt, sorted(task.keys)
    ('Click the white key named <b>E</b>.', [64])
    """
    letter = rng.choice(WHITE_LETTERS[1:])
    steps = WHITE_LETTERS.index(letter)
    return Task(
        prompt=f"Click the white key named <b>{letter}</b>.",
        keys=frozenset({Note.parse(f"{letter}4").midi}),
        hint=(
            "Start at the labeled C and say the letters as you move right "
            "one white key at a time: C D E F G A B."
        ),
        explanation=(
            f"{letter} is {steps} white "
            f"{'key' if steps == 1 else 'keys'} to the right of C."
        ),
    )


PITCHES_AND_NOTES = Lesson(
    key="pitches-and-notes",
    title="Pitches and Notes",
    category="Notation",
    about=(
        "Hear how high or low a sound is, find it on a keyboard, and see "
        "how it is written."
    ),
    summary="Connect a sound, a piano key, and a note on the page.",
    exercise="KeyboardNotes",
    related_exercises=(
        "NoteNames",
        "NoteConstruction",
        "NotationIdentification",
    ),
    steps=(
        Step(
            title="High and low pitches",
            text=(
                "<p><b>Pitch</b> is how high or low a sound seems. Hum a "
                "comfortable sound, then hum a higher one. "
                "You changed its pitch. A <b>note</b> can mean a musical "
                "sound or the mark that tells you to play it.</p>"
                "<p>Look at the two short black keys under the bracket. The"
                " white key just to the left of that pair "
                "is labeled <b>C</b>. Listen to the two notes. Watch the C "
                "key light up first, then follow the sound "
                "as another key lights up.</p>"
            ),
            keyboard_note="C4",
            label_middle_c=True,
            hear=(("C4",), ("G4",)),
            hear_label="Hear the two notes",
            single_question=True,
            make_task=lambda _rng: Task(
                prompt="Which sound is higher?",
                choices=("First", "Second"),
                correct="Second",
                hint="Play the pair again and follow it with your voice.",
                explanation=(
                    "The second sound is higher. On a piano you move to "
                    "the right to play higher pitches."
                ),
            ),
        ),
        Step(
            title="C on the piano keyboard",
            text=(
                "<p>Black keys form groups of two and three. Find the pair "
                "under the bracket again. "
                "Trace down the white key just to its left until you see "
                "the letter <b>C</b>. "
                "You can use this same pattern to find C elsewhere on a "
                "piano.</p>"
                "<p>From C, the white keys to the right follow this order: "
                "<b>C D E F G A B</b>. "
                "Then the names repeat. Start at the labeled C and move one"
                " white key to the right, "
                "onto the highlighted key.</p>"
            ),
            keyboard_note="D4",
            label_middle_c=True,
            single_question=True,
            make_task=lambda _rng: Task(
                prompt="Name the highlighted white key.",
                choices=("B", "C", "D"),
                correct="D",
                hint=(
                    "Put your finger on the C label. Move one white key to"
                    " the right and say the next letter after C."
                ),
                explanation=(
                    "D is the white key between the two black keys in this"
                    " group."
                ),
            ),
        ),
        Step(
            title="Play the white keys",
            text=(
                "<p>Now play the keyboard yourself. Click any key to hear "
                "it, or drag across the keys. Start at the labeled C and "
                "play the white keys to its right, one at a time: "
                "<b>C D E F G A B</b>, then C again. Each one sounds a "
                "little higher than the last.</p>"
                "<p>With the computer keyboard, press Tab to reach the "
                "piano, the Left and Right arrows to choose a key, and "
                "Space to play it.</p>"
            ),
            label_middle_c=True,
            playable_keyboard=True,
            make_task=find_white_key,
        ),
        Step(
            title="Octaves and note names",
            text=(
                "<p>Play C, then the next C above it. Both have the same "
                "letter name. The distance between them is "
                "an <b>octave</b>. To specify which C to play, add an "
                "octave number. "
                "<b>Middle C</b>, near the middle of a piano, is C4. The "
                "next C above it is C5.</p>"
                "<p>The number changes at C. The white keys from C4 through"
                " B4 share the number 4.</p>"
            ),
            keyboard_note="C5",
            playable_keyboard=True,
            hear=(("C4",), ("C5",)),
            hear_label="Hear middle C, then the highlighted C",
        ),
        Step(
            title="Notes on lines and spaces",
            text=(
                "<p>A <b>staff</b> has five lines. Read a note by the "
                "center of its oval, the <b>notehead</b>. "
                "The vertical stroke attached to this oval on some notes is"
                " the <b>stem</b>. "
                "Moving up from a line to the next space, or from a space "
                "to the next line, advances one letter.</p>"
                "<p>The sign at the left is a <b>clef</b>. It tells you "
                "which pitches belong on the staff. "
                "This is the <b>treble clef</b>. Its curl marks G4 on the "
                "second line from the bottom. "
                "Follow the two examples from that line to the space above "
                "it.</p>"
            ),
            staves=(
                Staff("treble", note="G4", caption="G4 on the second line"),
                Staff("treble", note="A4"),
            ),
            single_question=True,
            make_task=lambda _rng: Task(
                prompt="Which letter goes in the space just above G?",
                choices=("F", "G", "A"),
                correct="A",
                hint="The letter names repeat after G.",
                explanation=(
                    "The space above G4 holds A4. To write A4, center its "
                    "notehead in that space."
                ),
            ),
        ),
        Step(
            title="Sharps, flats, and naturals",
            text=(
                "<p>The distance from a piano key to its immediate "
                "neighbor, counting black and white keys, "
                "is a <b>half step</b>. An <b>accidental</b> is a sign "
                "before a written note. A <b>sharp</b> (♯) "
                "raises the letter’s usual pitch by a half step. A "
                "<b>flat</b> (♭) lowers it by a half step. "
                "A <b>natural</b> (♮) restores the usual pitch.</p>"
                "<p>The highlighted black key is one half step above C. "
                "Listen to C and then C♯. "
                "To write C♯, keep the notehead in C’s place and add a "
                "sharp.</p>"
            ),
            keyboard_note="C#4",
            hear=(("C4",), ("C#4",)),
            hear_label="Hear C, then C sharp",
        ),
        Step(
            title="Reading and writing notes",
            text=(
                "<p>Try the same idea in either direction. On a keyboard, "
                "find a group of black keys and count to "
                "the highlighted note. On a staff, start at the clef’s "
                "known line and count letters to the notehead. "
                "To write a named note, count to its line or space, then "
                "place it there.</p>"
            ),
            closing=True,
        ),
    ),
)
