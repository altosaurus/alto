"""Reading the notes of a chord from its bass and figures."""

from alto.lessons.base import Lesson, Staff, Step, Task

# Noto Serif SemiBold outlines: uppercase V with a stacked 6 and 5.
_FIGURED_BASS_ICON = (
    '<path fill="COLOR" d="'
    "M2.91 6.45 C2.76 6 2.56 5.7 2.29 5.55 C2.03 5.4 1.74 5.32 1.43 "
    "5.32 L1 5.32 L1 4.22 L7.95 4.22 L7.95 5.32 L7.12 5.32 C6.82 5.32 "
    "6.57 5.38 6.37 5.51 C6.16 5.64 6.06 5.87 6.06 6.2 C6.06 6.33 "
    "6.08 6.48 6.12 6.65 C6.16 6.81 6.2 6.96 6.26 7.1 L8.63 14.18 "
    "C8.78 14.63 8.93 15.15 9.08 15.74 C9.23 16.32 9.34 16.85 9.41 "
    "17.31 C9.49 16.88 9.6 16.38 9.75 15.83 C9.9 15.27 10.07 14.74 "
    "10.25 14.23 L12.63 7.26 C12.68 7.09 12.72 6.91 12.78 6.7 C12.83 "
    "6.5 12.86 6.34 12.86 6.22 C12.86 5.62 12.49 5.32 11.75 5.32 "
    "L10.83 5.32 L10.83 4.22 L16.5 4.22 L16.5 5.32 L15.67 5.32 C15.38 "
    "5.32 15.15 5.43 14.98 5.64 C14.81 5.85 14.6 6.3 14.36 7.01 L9.75 "
    "20.28 L7.73 20.28 L2.91 6.45 Z "
    "M20.05 11.75 C19.51 11.75 "
    "19.03 11.61 18.61 11.33 C18.19 11.05 17.87 10.61 17.63 10.02 "
    "C17.39 9.43 17.28 8.66 17.28 7.73 C17.28 7.13 17.34 6.57 17.47 "
    "6.04 C17.6 5.51 17.8 5.05 18.06 4.64 C18.31 4.24 18.64 3.92 19.04 "
    "3.69 C19.44 3.46 19.9 3.35 20.44 3.35 C21.14 3.35 21.64 3.47 "
    "21.95 3.73 C22.25 3.98 22.41 4.26 22.41 4.58 C22.41 4.81 22.31 "
    "5.01 22.13 5.16 C21.95 5.32 21.65 5.4 21.23 5.4 C21.23 5.16 21.2 "
    "4.93 21.15 4.72 C21.09 4.5 21.01 4.32 20.88 4.18 C20.76 4.05 "
    "20.59 3.98 20.37 3.98 C19.87 3.98 19.48 4.25 19.21 4.79 C18.93 "
    "5.33 18.77 6.11 18.73 7.13 C18.9 7 19.11 6.89 19.37 6.79 C19.62 "
    "6.7 19.94 6.65 20.33 6.65 C21.03 6.65 21.58 6.85 22 7.27 C22.42 "
    "7.69 22.62 8.26 22.62 9 C22.62 9.55 22.52 10.02 22.33 10.44 "
    "C22.13 10.85 21.84 11.17 21.46 11.4 C21.07 11.64 20.6 11.75 20.05 "
    "11.75 Z M20.08 11.04 C20.42 11.04 20.68 10.89 20.87 10.58 C21.05 "
    "10.28 21.15 9.79 21.15 9.12 C21.15 8.49 21.04 8.02 20.84 7.73 "
    "C20.63 7.44 20.35 7.3 19.98 7.3 C19.73 7.3 19.49 7.36 19.26 7.49 "
    "C19.02 7.61 18.84 7.75 18.72 7.89 C18.73 9.01 18.86 9.81 19.11 "
    "10.3 C19.37 10.8 19.69 11.04 20.08 11.04 Z M19.64 21.39 C19.07 "
    "21.39 18.62 21.33 18.28 21.2 C17.95 21.07 17.72 20.91 17.57 20.71 "
    "C17.43 20.51 17.36 20.31 17.36 20.1 C17.36 19.86 17.44 19.67 "
    "17.59 19.54 C17.73 19.41 17.94 19.35 18.2 19.35 C18.2 19.57 18.24 "
    "19.78 18.33 19.98 C18.42 20.17 18.56 20.33 18.75 20.46 C18.95 "
    "20.58 19.2 20.64 19.5 20.64 C19.78 20.64 20.03 20.58 20.26 20.47 "
    "C20.49 20.35 20.67 20.16 20.8 19.89 C20.94 19.62 21 19.25 21 "
    "18.77 C21 18.19 20.86 17.75 20.57 17.47 C20.28 17.19 19.88 17.04 "
    "19.38 17.04 C19.05 17.04 18.79 17.07 18.59 17.11 C18.39 17.16 "
    "18.21 17.21 18.05 17.26 L17.63 17.1 L17.99 13.11 L22.13 13.11 "
    "L22.18 15.05 L21.6 15.05 L21.52 14.69 C21.49 14.54 21.44 14.43 "
    "21.37 14.35 C21.3 14.28 21.16 14.24 20.96 14.24 L18.64 14.24 "
    "L18.44 16.51 C18.56 16.47 18.74 16.43 18.97 16.39 C19.2 16.35 "
    "19.46 16.33 19.73 16.33 C20.29 16.33 20.78 16.42 21.2 16.6 C21.62 "
    "16.78 21.95 17.05 22.18 17.42 C22.42 17.78 22.54 18.23 22.54 "
    "18.77 C22.54 19.38 22.4 19.87 22.13 20.26 C21.86 20.65 21.5 20.94 "
    "21.06 21.12 C20.62 21.3 20.14 21.39 19.64 21.39 Z"
    '"/>'
)


def _example(
    title: str,
    *,
    text: str,
    chord: tuple[str, ...],
    figures: tuple[str, ...],
    task: Task,
) -> Step:
    """
    Pair the figured bass with one written and playable realization.

    Parameters
    ----------
    title : str
        Step heading.
    text : str
        Lesson prose.
    chord : tuple of str
        Sounding notes, bass first.
    figures : tuple of str
        Symbols printed under the bass, highest on the page first.
    task : Task
        Knowledge check for this example.

    Returns
    -------
    Step
        Illustrated lesson step.
    """
    return Step(
        title=title,
        text=text,
        staves=(Staff(clef="bass", note=chord[0], figures=figures),),
        hear=(chord,),
        hear_display="staff",
        hear_clef="bass",
        hear_label="Hear the chord",
        make_task=lambda _rng: task,
        single_question=True,
    )


FIGURED_BASS = Lesson(
    key="figured-bass",
    title="Figured Bass",
    category="Chords",
    about="Use a bass note and its figures to choose the upper notes.",
    summary="Build chords by counting intervals above the bass.",
    icon=_FIGURED_BASS_ICON,
    exercise="ChordQualities",
    related_exercises=("ChordConstruction",),
    steps=(
        _example(
            "Intervals above the bass",
            text="<p>The first staff shows D. It is the <b>bass</b>, "
            "the lowest sounding note. Look directly below it. The numbers "
            "there, called <b>figures</b>, tell you which intervals to play "
            "above D. The second staff shows one way to play them together. "
            "Turning those instructions into sound is called <b>realizing</b> "
            "a figured bass.</p>"
            "<p>Count D as one each time. D–E–F reaches the third, F. "
            "D–E–F–G–A reaches the fifth, A. Play D, F, and A together "
            "and you have a <b>chord</b>. Try singing the bass when you "
            "play the example.</p>",
            chord=("D3", "F3", "A3"),
            figures=("5", "3"),
            task=Task(
                prompt=(
                    "Move the bass to E. In C major, which notes give you a "
                    "third and a fifth above E?"
                ),
                choices=("G and B", "G and C", "A and C"),
                correct="G and B",
                hint="Count E as one, F as two, and keep going.",
                explanation=(
                    "E–F–G gives the third. Continue through A to B for the "
                    "fifth."
                ),
            ),
        ),
        _example(
            "A triad with a 6",
            text="<p>D, F, and A form a <b>triad</b>, a three-note chord that "
            "can be stacked in thirds. D is its <b>root</b>, the bottom "
            "of that stack. With D in the bass, the triad is in <b>root "
            "position</b>. The familiar 5 and 3 are usually left out, so "
            "a bass note can stand on its own.</p>"
            "<p>Now put F in the bass and keep the same three note names. "
            "A is a third above F and D is a sixth. A single <b>6</b> "
            "stands for that sixth and third. The root is still D. "
            "Putting the chord’s third in the bass gives <b>first "
            "inversion</b>.</p>",
            chord=("F3", "A3", "D4"),
            figures=("6",),
            task=Task(
                prompt=(
                    "In C major, a 6 appears under E. Which notes go above E?"
                ),
                choices=("G and B", "G and C", "A and C"),
                correct="G and C",
                hint="Find a third and a sixth, counting each from E.",
                explanation=(
                    "G is the third and C is the sixth. Stack C–E–G in "
                    "thirds to find the root, C."
                ),
            ),
        ),
        _example(
            "A triad with 6 over 4",
            text="<p>Keep D, F, and A, but put A at the bottom. Count up "
            "from A to D for a fourth and from A to F for a sixth. "
            "Both figures are written, with 6 above 4. In running text "
            "you may see the same stack written <b>6/4</b>.</p>"
            "<p>A is the fifth of the D triad. With the fifth in the bass, "
            "the chord is in <b>second inversion</b>. Listen for low A "
            "under the two upper notes.</p>",
            chord=("A2", "D3", "F3"),
            figures=("6", "4"),
            task=Task(
                prompt=(
                    "Keep A as the bass. If the 4 disappears and only 6 "
                    "remains, which upper note changes?"
                ),
                choices=("D moves to C", "F moves to E", "D moves to E"),
                correct="D moves to C",
                hint=(
                    "The sixth stays. Replace the fourth above A with a third."
                ),
                explanation=(
                    "D was the fourth. C is the third above A, so the new "
                    "notes are A, C, and F."
                ),
            ),
        ),
        _example(
            "Accidentals in the figures",
            text="<p>Use the key signature when you count. For example, a "
            "third above D is F in C major and F♯ in G major. A sign next "
            "to a figure changes the note at that interval.</p>"
            "<p>A sharp, flat, or natural written alone applies to the "
            "third. Here the signature is empty. The sharp under D calls "
            "for F♯, and the implied fifth is still A. Compare this chord "
            "with the D–F–A that opened the lesson.</p>",
            chord=("D3", "F#3", "A3"),
            figures=("♯",),
            task=Task(
                prompt=(
                    "In C major, a flat stands alone under G. Which note do "
                    "you flatten?"
                ),
                choices=("G", "B", "D"),
                correct="B",
                hint="Find the third above the written bass.",
                explanation="G–A–B reaches the third. Play G, B♭, and D.",
            ),
        ),
        _example(
            "Seventh-chord figures",
            text="<p>Add one more third to G–B–D and you get G–B–D–F, a "
            "<b>seventh chord</b>. With G in the bass, a single <b>7</b> "
            "asks for the seventh along with the usual third and fifth.</p>"
            "<p>Change the bass while keeping those four notes. With B "
            "lowest, the shorthand is <b>6/5</b> (the third is implied). "
            "With D lowest, it is <b>4/3</b> (the sixth is implied). "
            "In the example, F is a third above D, G a fourth, "
            "and B a sixth. With F lowest, the shorthand is <b>4/2</b> "
            "or just <b>2</b> (play the second, fourth, and sixth).</p>",
            chord=("D3", "F3", "G3", "B3"),
            figures=("4", "3"),
            task=Task(
                prompt=(
                    "Keep G, B, D, and F. Which figures fit if B becomes "
                    "the bass?"
                ),
                choices=("6/5", "4/3", "4/2"),
                correct="6/5",
                hint=(
                    "Count from B to each of D, F, and G. Which is the "
                    "widest interval?"
                ),
                explanation=(
                    "Above B, D is the third, F the fifth, and G the sixth. "
                    "Write 6 over 5 and leave the third implied."
                ),
            ),
        ),
        Step(
            title="Chord practice",
            text=(
                "<p>Read the bass, fill in any implied figures, and count "
                "each interval from the bass using the key signature. "
                "Keep the bass in place. You can spread the other chord "
                "tones across octaves for another realization.</p>"
                "<p>In <b>Chord Identification</b>, turn on inversions "
                "to practice finding the root when another note is lowest. "
                "<b>Chord Construction</b> gives you a chord symbol and "
                "asks you to place its notes in root position.</p>"
            ),
            closing=True,
        ),
    ),
)
