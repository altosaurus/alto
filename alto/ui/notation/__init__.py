"""
Notation drawing shared by the exercises, lessons, glossary and
previews: the staff (`staff`), the staves that take placed notes
(`staff_input`), staffless rhythms (`meter_staff`), playback
highlights (`staff_playback`), the selected notation style (`style`),
the music-font glyphs it draws with (`engraving`, `notes`), engraved
score excerpts (`score_excerpt`) and scale-degree numbers with their
hats (`degree_text`).

The style's public names are re-exported here, so
`from alto.ui import notation` and `notation.current()` keep working.
The selected style and baritone clef live in `alto.ui.notation.style`;
code that replaces them directly, as the test fixtures do, must assign
on that module, not on this package.

Examples
--------
Both import routes share one selected style.

>>> from alto.ui import notation
>>> from alto.ui.notation import style
>>> notation.set_style("leland")
>>> style.current() is notation.current() is notation.BY_KEY["leland"]
True
>>> notation.set_style(notation.DEFAULT)
>>> style.current().key == notation.DEFAULT
True
"""

from alto.ui.notation.style import (
    BARITONE_CLEFS,
    BY_KEY,
    DEFAULT,
    DEFAULT_BARITONE,
    STYLES,
    NotationStyle,
    baritone_clef,
    clef_shape,
    current,
    load_style,
    on_redraw,
    set_baritone_clef,
    set_style,
)

__all__ = [
    "BARITONE_CLEFS",
    "BY_KEY",
    "DEFAULT",
    "DEFAULT_BARITONE",
    "STYLES",
    "NotationStyle",
    "baritone_clef",
    "clef_shape",
    "current",
    "load_style",
    "on_redraw",
    "set_baritone_clef",
    "set_style",
]
