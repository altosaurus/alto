"""Discover built-in glossary entries by topic."""

import json
from pathlib import Path

from alto.exercises import REGISTRY
from alto.lessons import LESSONS
from alto.terms import GlossaryTerm, read_term

GLOSSARY_DIR = Path(__file__).parent / "assets" / "glossary"


def load_glossary(folder: Path) -> dict[str, GlossaryTerm]:
    """
    Index JSON entries by their names and aliases.

    Parameters
    ----------
    folder : Path
        The glossary root containing topic directories.

    Returns
    -------
    dict
        All searchable names and their validated entries.

    Raises
    ------
    ValueError
        If a file is invalid or collides with another entry.
    """
    terms: dict[str, GlossaryTerm] = {}
    names: set[str] = set()
    ids: set[str] = set()
    exercises = {cls.__name__: cls.__name__ for cls in REGISTRY}
    lessons = {lesson.key: lesson.key for lesson in LESSONS}
    for path in sorted(folder.glob("*/*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(row, dict):
                row.setdefault("id", path.stem)
            term = read_term(
                row,
                pack_id="",
                pack_name="",
                instruments={},
                exercises=exercises,
                lessons=lessons,
            )
            if term.id in ids:
                raise ValueError(f"Duplicate glossary id {term.id!r}.")
            ids.add(term.id)
            for name in (term.name, *term.aliases):
                if name.casefold() in names:
                    raise ValueError(f"Duplicate glossary term {name!r}.")
                names.add(name.casefold())
                terms[name] = term
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    return terms


TERMS = load_glossary(GLOSSARY_DIR)
