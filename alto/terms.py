"""Shared JSON glossary entries and installed plugin terms."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from alto.exercises.base import (
    FingerboardPosition,
    PicturePosition,
)
from alto.glossary_examples import GlossaryExample, read_example
from alto.instrument_packs import (
    PackFiles,
    PackInstrument,
    identifier,
    read_text,
)
from alto.lessons.packs import (
    inline,
    read_picture,
)

TERM_LIMIT = 40  # glossary entries in one plugin
TERM_KEYS = {
    "$schema",
    "id",
    "examples",
    "aliases",
    "display",
    "label_steps",
    "term",
    "definition",
    "guide",
    "picture",
    "caption",
    "exercises",
    "lessons",
}


@dataclass(frozen=True, kw_only=True)
class GlossaryTerm:
    """
    Text, practice links and examples for a glossary entry.

    Attributes
    ----------
    name : str
        The term, as listed.
    pack : str
        The plugin's display name.
    definition : str
        What the term means, as simple HTML.
    guide : str
        How to recognize or use it, as simple HTML. May be empty.
    picture : PicturePosition or None
        An instrument picture to show beside the text, with the term
        marked on it. None for none.
    caption : str
        The words under the picture. May be empty.
    exercises : tuple of str
        The registered keys of the exercises to offer as practice.
    lessons : tuple of str
        The keys of the lessons to offer.

    Examples
    --------
    >>> GlossaryTerm(
    ...     name="nut",
    ...     pack="Demo",
    ...     definition="It holds the strings.",
    ... ).exercises
    ()
    """

    name: str
    pack: str = ""
    pack_id: str = ""
    id: str = ""
    aliases: tuple[str, ...] = ()
    examples: tuple[GlossaryExample, ...] = ()
    keyboard: bool = False
    circle: bool = False
    label_steps: bool = False
    definition: str
    guide: str = ""
    picture: PicturePosition | None = None
    caption: str = ""
    exercises: tuple[str, ...] = ()
    lessons: tuple[str, ...] = ()


# Existing plugins and callers may still import this name.
PluginTerm = GlossaryTerm

PLUGIN_TERMS: dict[str, GlossaryTerm] = {}


def register_term(entry: GlossaryTerm) -> None:
    """
    Register a term under its source-qualified ID.

    Parameters
    ----------
    entry : GlossaryTerm
        A validated plugin entry. Legacy callers without a pack ID
        retain their original name-based lookup.

    Raises
    ------
    ValueError
        If the key has already been registered.
    """
    key = f"pack.{entry.pack_id}.{entry.id}" if entry.pack_id else entry.name
    if key in PLUGIN_TERMS:
        raise ValueError(
            f"The term {key} is already supplied by {PLUGIN_TERMS[key].pack}.",
        )
    PLUGIN_TERMS[key] = entry


def read_terms(
    value: object,
    *,
    pack_id: str,
    pack_name: str,
    instruments: Mapping[str, PackInstrument],
    exercises: Mapping[str, str],
    lessons: Mapping[str, str],
) -> tuple[PluginTerm, ...]:
    """
    Validate the optional ``glossary`` list of a plugin manifest.

    Parameters
    ----------
    value : object
        The manifest's ``glossary`` entry: a list of objects with a
        ``term`` and a ``definition``, and optionally a ``guide``, a
        ``picture`` with a ``caption``, and the ids of related
        ``exercises`` and ``lessons``. None when there is none.
    pack_id : str
        The plugin's id. Keyword-only.
    pack_name : str
        The plugin's display name. Keyword-only.
    instruments : mapping of str to PackInstrument
        The plugin's instruments by qualified key. Keyword-only.
    exercises : mapping of str to str
        The plugin's exercises, from the id the manifest uses to the key
        Alto registers it under. Keyword-only.
    lessons : mapping of str to str
        The plugin's lessons, from the id the manifest uses to the key
        Alto registers it under. Keyword-only.

    Returns
    -------
    tuple of PluginTerm
        The entries, in the order the manifest lists them.

    Raises
    ------
    ValueError
        If an entry is malformed, repeats a term, or links to an
        exercise or lesson the plugin does not declare.

    Examples
    --------
    >>> read_terms(
    ...     None,
    ...     pack_id="demo",
    ...     pack_name="Demo",
    ...     instruments={},
    ...     exercises={},
    ...     lessons={},
    ... )
    ()
    >>> read_terms(
    ...     [
    ...         {
    ...             "term": "nut",
    ...             "definition": "It holds the strings.",
    ...         }
    ...     ],
    ...     pack_id="demo",
    ...     pack_name="Demo",
    ...     instruments={},
    ...     exercises={},
    ...     lessons={},
    ... )[0].name
    'nut'
    """
    if value is None:
        return ()
    if not isinstance(value, list) or not value or len(value) > TERM_LIMIT:
        raise ValueError(f"List between 1 and {TERM_LIMIT} glossary entries.")
    read_pack_term = partial(
        read_term,
        pack_id=pack_id,
        pack_name=pack_name,
        instruments=instruments,
        exercises=exercises,
        lessons=lessons,
    )
    entries = tuple(map(read_pack_term, value))
    names = [
        name.casefold()
        for entry in entries
        for name in (entry.name, *entry.aliases)
    ]
    if len(set(names)) != len(names) or len(
        {entry.id for entry in entries},
    ) != len(entries):
        raise ValueError(
            "A glossary term, alias, or id appears twice in this pack.",
        )
    return entries


def read_term(
    row: object,
    *,
    pack_id: str,
    pack_name: str,
    instruments: Mapping[str, PackInstrument],
    exercises: Mapping[str, str],
    lessons: Mapping[str, str],
) -> GlossaryTerm:
    """
    Resolve a term using its source's available activities and media.

    Returns
    -------
    GlossaryTerm
        An entry ready for the glossary view.

    Raises
    ------
    ValueError
        If an example, activity reference, or field is invalid.
    """
    if (
        not isinstance(row, dict)
        or set(row) - TERM_KEYS
        or not {"term", "definition"} <= set(row)
    ):
        raise ValueError(
            "Each glossary entry takes a term and a definition, and "
            "only these fields: "
            f"{', '.join(sorted(TERM_KEYS))}"
            ".",
        )
    name = read_text(
        row["term"],
        limit=40,
        what="term",
        where="a glossary entry",
    )
    where = f"glossary entry {name!r}"
    picture = None
    if "picture" in row:
        shown = read_picture(
            row["picture"],
            where=where,
            pack_id=pack_id,
            instruments=instruments,
        )
        if isinstance(shown, FingerboardPosition):
            raise ValueError(
                "Show "
                f"{where}"
                " a marked place on the picture, not a note on a "
                "string.",
            )
        picture = shown
    links = []
    for field, known in (("exercises", exercises), ("lessons", lessons)):
        ids = row.get(field, [])
        if (
            not isinstance(ids, list)
            or len(ids) > 5
            or len(set(map(str, ids))) != len(ids)
        ):
            raise ValueError(
                f"List up to five distinct {field} for {where}.",
            )
        if any(not isinstance(item, str) or item not in known for item in ids):
            raise ValueError(
                f"Each of the {field} of {where} "
                f"must be one of the available {field}.",
            )
        links.append(tuple(known[item] for item in ids))
    if "$schema" in row and not isinstance(row["$schema"], str):
        raise ValueError("Give the editor schema location as a string.")
    display = row.get("display", "staff")
    steps = row.get("label_steps", False)
    if (
        display not in ("staff", "keyboard", "circle")
        or type(steps) is not bool
    ):
        raise ValueError(f"Invalid display or label_steps for {where}.")
    raw_examples = row.get("examples", [])
    if (
        not isinstance(raw_examples, list)
        or len(raw_examples) > 32
        or raw_examples
        and ("picture" in row or "caption" in row)
    ):
        raise ValueError(
            f"Choose playable examples or a captioned picture for {where}.",
        )
    aliases = row.get("aliases", [])
    if not isinstance(aliases, list) or len(aliases) > 16:
        raise ValueError(f"List at most sixteen aliases for {where}.")
    try:
        examples = tuple(
            read_example(example, display=display, label_steps=steps)
            for example in raw_examples
        )
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from error
    return GlossaryTerm(
        id=identifier(row["id"]) if "id" in row else name,
        pack_id=pack_id,
        aliases=tuple(
            read_text(alias, limit=40, what="alias", where=where)
            for alias in aliases
        ),
        examples=examples,
        keyboard=display == "keyboard",
        circle=display == "circle",
        label_steps=steps,
        name=name,
        pack=pack_name,
        definition=inline(
            read_text(
                row["definition"],
                limit=500,
                what="definition",
                where=where,
            ),
        ),
        guide=inline(
            read_text(
                row["guide"],
                limit=500,
                what="guide",
                where=where,
            ),
        )
        if "guide" in row
        else "",
        picture=picture,
        caption=read_text(
            row["caption"],
            limit=120,
            what="caption",
            where=where,
        )
        if "caption" in row
        else "",
        exercises=links[0],
        lessons=links[1],
    )


def glossary_rows(files: PackFiles, *, inline: object) -> object:
    """
    Collect inline entries and term files from one plugin.

    Returns
    -------
    object
        Combined rows for validation or the original manifest value.

    Raises
    ------
    ValueError
        If the files exceed the entry limit or contain invalid JSON.
    """
    if files.archive is None:
        names = sorted(
            p.relative_to(files.root).as_posix()
            for p in files.root.glob("glossary/*/*.json")
        )
    else:
        names = sorted(
            name
            for name in files.archive.namelist()
            if re.fullmatch(r"glossary/[^/]+/[^/]+\.json", name)
        )
    if not names:
        return inline
    rows = [] if inline is None else inline
    if not isinstance(rows, list) or len(rows) + len(names) > TERM_LIMIT:
        raise ValueError("List up to 40 glossary entries per pack.")
    combined = list(rows)
    for name in names:
        try:
            path = files.asset(name, extensions=(".json",))
            row = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(row, dict):
                raise ValueError("Expected a glossary entry object.")
            row.setdefault("id", Path(name).stem)
            combined.append(row)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
    return combined
