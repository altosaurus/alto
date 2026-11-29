"""Discover built-in glossary entries by topic."""

import json
from collections.abc import Iterator, Mapping
from functools import cached_property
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


class _BuiltinTerms(Mapping[str, GlossaryTerm]):
    """Load the shared catalog the first time a caller reads it."""

    @cached_property
    def _entries(self) -> dict[str, GlossaryTerm]:
        """Import the catalog when a glossary view first needs it."""
        from alto._glossary_catalog import ENTRIES  # noqa: PLC0415

        return ENTRIES

    def __getitem__(self, name: str) -> GlossaryTerm:
        """
        Look up a term or alias.

        Returns
        -------
        GlossaryTerm
            The entry shared by all its searchable names.
        """
        return self._entries[name]

    def __iter__(self) -> Iterator[str]:
        """
        Enumerate the catalog.

        Returns
        -------
        Iterator of str
            The term names and aliases in source order.
        """
        return iter(self._entries)

    def __len__(self) -> int:
        """
        Count searchable names.

        Returns
        -------
        int
            Number of terms and aliases combined.
        """
        return len(self._entries)


TERMS: Mapping[str, GlossaryTerm] = _BuiltinTerms()
