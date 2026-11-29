#!/usr/bin/env python3
"""Generate the installed glossary module from validated term files."""

import sys
from pathlib import Path

from alto.glossary import GLOSSARY_DIR, load_glossary


def write_catalog(folder: Path, *, output: Path) -> None:
    """
    Write each built-in term once and index aliases by the same object.

    Parameters
    ----------
    folder : Path
        Source directory containing the topic folders.
    output : Path
        Catalog module in the wheel staging directory.

    Raises
    ------
    ValueError
        If the catalog is empty or contains an invalid entry.

    Examples
    --------
    The wheel build calls `write_catalog(GLOSSARY_DIR, output=module)`
    with the path of the staged catalog module.
    """
    entries = load_glossary(folder)
    if not entries:
        raise ValueError(f"No glossary terms found in {folder}.")
    lines = [
        '"""Built-in glossary generated from the authoring files."""',
        "",
        "from alto.glossary_examples import GlossaryExample",
        "from alto.terms import GlossaryTerm",
        "",
        "ENTRIES = {}",
    ]
    for name, term in entries.items():
        if name == term.name:
            lines.append(f"ENTRIES[{name!r}] = {term!r}")
        else:
            lines.append(f"ENTRIES[{name!r}] = ENTRIES[{term.name!r}]")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_catalog(GLOSSARY_DIR, output=Path(sys.argv[1]))
