"""Read and play the notation examples supplied by glossary authors."""

from dataclasses import dataclass
from itertools import pairwise

from alto.instrument_packs import pitch, read_text
from alto.settings import (
    CLEFS,
    COMPOUND_METERS,
    RHYTHM_DURATIONS,
    beat_note,
)


@dataclass(frozen=True)
class GlossaryExample:
    """
    A caption and the spelled pitches to display and play, in reading
    order.

    Pitches are separated by spaces and sound one after another. Join
    pitches with "+" to stack them in one column, so that
    they are written and sound together, as in "C4+G4". A rhythm
    with empty pitches plays clicks at its written onsets.
    """

    pitches: str
    caption: str
    clef: str = "treble"
    signature: int = 0
    rhythm: str = ""
    bpm: int = 100
    meter: tuple[int, int] | None = None
    counts: tuple[str, ...] = ()
    bar_line: str = ""
    click_levels: tuple[float, ...] = ()

    @property
    def beat_ms(self) -> int | None:
        """Return the pulse interval for counted examples."""
        if not self.rhythm or not self.pitches:
            return None
        meter = self.meter or (4, 4)
        unit_ms = 60_000 / self.bpm * 4 / meter[1]
        units = 3 if meter in COMPOUND_METERS else 1
        return round(units * unit_ms)

    def durations_ms(self) -> tuple[int, ...]:
        """
        Convert written rhythm into playback timing.

        Returns
        -------
        tuple of int
            Milliseconds per sounding note, combining tied values.
        """
        quarter = RHYTHM_DURATIONS["quarter"]
        return tuple(
            round(
                60_000
                / self.bpm
                * sum(beat_note(v)[2] for v in group.split("~"))
                / quarter,
            )
            for group in self.rhythm.split()
        )


def _meter_example(
    beats: int,
    *,
    divisions: int = 1,
    bars_per_group: int = 1,
) -> GlossaryExample:
    """
    Build two groups of counted measures at the same tapping speed.

    Parameters
    ----------
    beats : int
        Main beats in each measure.
    divisions : int
        Sound one pulse, two equal parts, or three equal parts per beat.
    bars_per_group : int
        Measures per group. A louder downbeat marks each group’s start.

    Returns
    -------
    GlossaryExample
        Counts, click levels, note values, and time signature.
    """
    syllables = {1: (), 2: ("&",), 3: ("la", "li")}[divisions]
    levels = []
    counts = []
    for bar in range(bars_per_group):
        for beat in range(1, beats + 1):
            level = 0.6
            if beat == 1:
                level = 1.0 if bar == 0 else 0.8
            elif beats == 4 and beat == 3:
                level = 0.8
            levels.append(level)
            levels.extend([0.35] * len(syllables))
            counts.extend((str(beat), *syllables))
    value = "quarter" if divisions == 1 else "eighth"
    meter = (beats * 3, 8) if divisions == 3 else (beats, 4)
    caption = f"{meter[0]}/{meter[1]} · {beats} beats per measure"
    if divisions > 1:
        caption += f" · {divisions} sounds per beat"
    if bars_per_group > 1:
        caption += f" · {bars_per_group}-measure groups"
    return GlossaryExample(
        "",
        caption,
        rhythm=" ".join([value] * (len(counts) * 2)),
        # At 150 quarters per minute, a dotted quarter lasts 600 ms too.
        bpm=150 if divisions == 3 else 100,
        meter=meter,
        counts=tuple(counts * 2),
        click_levels=tuple(levels * 2),
    )


def _integer(value: object, *, low: int, high: int, field: str) -> int:
    """
    Read a bounded integer.

    Returns
    -------
    int
        Validated field value.

    Raises
    ------
    ValueError
        If the named field is outside its range.
    """
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{field} must be an integer from {low} to {high}.")
    return value


def read_example(
    row: object,
    *,
    display: str,
    label_steps: bool,
) -> GlossaryExample:
    """
    Read a measured rhythm, a pitch sequence, or a generated pulse.

    Parameters
    ----------
    row : object
        The JSON object for this example.
    display : str
        The display selected for this term.
    label_steps : bool
        Whether to mark half and whole steps between pitches.

    Returns
    -------
    GlossaryExample
        An immutable example for display and playback.

    Raises
    ------
    ValueError
        If the example is malformed or cannot use the requested view.
    """
    if not isinstance(row, dict):
        raise ValueError("Give each example as an object.")
    if "pulse" in row:
        pulse = row["pulse"]
        if (
            set(row) != {"pulse"}
            or not isinstance(pulse, dict)
            or set(pulse) - {"beats", "divisions", "bars_per_group"}
            or display != "staff"
            or label_steps
        ):
            raise ValueError(
                "Use beats, divisions and bars_per_group for a staff pulse.",
            )
        return _meter_example(
            _integer(pulse.get("beats"), low=1, high=4, field="beats"),
            divisions=_integer(
                pulse.get("divisions", 1),
                low=1,
                high=3,
                field="divisions",
            ),
            bars_per_group=_integer(
                pulse.get("bars_per_group", 1),
                low=1,
                high=4,
                field="bars_per_group",
            ),
        )
    if set(row) - GlossaryExample.__dataclass_fields__.keys():
        raise ValueError("Unknown glossary example field.")
    caption = read_text(
        row.get("caption"),
        limit=160,
        what="caption",
        where="a glossary example",
    )
    pitches = row.get("pitches", "")
    rhythm = row.get("rhythm", "")
    if (
        not isinstance(pitches, str)
        or not isinstance(rhythm, str)
        or len(pitches) > 1000
        or len(rhythm) > 2000
    ):
        raise ValueError("Give pitches and rhythm as short strings.")
    pitches = pitches.strip()
    rhythm = rhythm.strip()
    columns = [
        [pitch(name) for name in column.split("+")]
        for column in pitches.split()
    ]
    groups = rhythm.split()
    if not columns and not groups:
        raise ValueError("Give an example pitches or a rhythm.")
    if (groups or display == "keyboard" or label_steps) and any(
        len(col) != 1 for col in columns
    ):
        raise ValueError(
            "Use single pitches for keyboard, rhythm and step examples.",
        )
    if label_steps and (
        display != "staff"
        or groups
        or any(
            abs(a[0].midi - b[0].midi) not in (1, 2, 3)
            for a, b in pairwise(columns)
        )
    ):
        raise ValueError(
            "Use melodic steps of one to three semitones for step labels.",
        )
    if groups and (
        display != "staff" or (columns and len(columns) != len(groups))
    ):
        raise ValueError(
            "Give pitched rhythms one pitch per onset on a staff.",
        )
    for group in groups:
        for token in group.split("~"):
            try:
                written, _, _ = beat_note(token)
            except KeyError as error:
                raise ValueError(f"Unknown rhythm value {token!r}.") from error
            if written.removesuffix(
                "-rest",
            ) not in RHYTHM_DURATIONS or written.endswith("-rest-rest"):
                raise ValueError(f"Unknown rhythm value {token!r}.")
            if "-rest" in written and (columns or "~" in group):
                raise ValueError(
                    "Use rests in untied, click-only rhythm groups.",
                )
    clef = row.get("clef", "treble")
    if clef not in (*CLEFS, "grand"):
        raise ValueError("Unknown glossary example clef.")
    meter = row.get("meter")
    if meter is not None and not (
        isinstance(meter, list)
        and len(meter) == 2
        and all(type(v) is int for v in meter)
        and 1 <= meter[0] <= 32
        and meter[1] in (1, 2, 4, 8, 16, 32)
    ):
        raise ValueError(
            "Give meter as a numerator and a note-value denominator.",
        )
    counts = row.get("counts", [])
    if (
        not isinstance(counts, list)
        or counts
        and (
            len(counts) != len(groups)
            or not all(isinstance(c, str) and len(c) <= 16 for c in counts)
        )
    ):
        raise ValueError("Supply one count per rhythm onset.")
    levels = row.get("click_levels", [])
    if (
        not isinstance(levels, list)
        or levels
        and (
            columns
            or len(levels) != len(groups)
            or not all(type(v) in (int, float) and 0 <= v <= 1 for v in levels)
        )
    ):
        raise ValueError("Supply one click level from zero to one per click.")
    if any(g.endswith("-rest") for g in groups):
        levels = [
            0.0 if g.endswith("-rest") else level
            for g, level in zip(
                groups,
                levels or [1.0] * len(groups),
                strict=True,
            )
        ]
    bar = row.get("bar_line", "")
    if bar not in ("", "Barline", "Double barline"):
        raise ValueError("Use Barline or Double barline.")
    return GlossaryExample(
        pitches,
        caption,
        clef=clef,
        signature=_integer(
            row.get("signature", 0),
            low=-7,
            high=7,
            field="signature",
        ),
        rhythm=rhythm,
        bpm=_integer(row.get("bpm", 100), low=1, high=600, field="bpm"),
        meter=(meter[0], meter[1]) if meter else None,
        counts=tuple(counts),
        click_levels=tuple(levels),
        bar_line=bar,
    )
