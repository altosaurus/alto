"""Render Python source listings for the developer guide."""

# ruff: noqa: INP001 -- Sphinx loads this extension by path.
from __future__ import annotations

import json
from typing import TYPE_CHECKING

from docs_excerpts import SOURCE, excerpts
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer
from sphinx.directives.code import LiteralIncludeReader

if TYPE_CHECKING:
    from sphinx.application import Sphinx


def render_listing(app: Sphinx, *, path: str, code: str, start: int) -> str:
    """
    Render a numbered Python excerpt.

    Returns
    -------
    str
        Highlighted HTML with the file header and line gutter.
    """
    app.env.note_dependency(app.confdir / "templates/source-listing.html")
    return app.builder.templates.render(
        "source-listing.html",
        {
            "path": path,
            "url": app.config.alto_source_urls.get(path, ""),
            "start": start,
            "end": start + len(code.splitlines()) - 1,
            "highlighted": highlight(
                code,
                PythonLexer(),
                HtmlFormatter(nowrap=True),
            ),
        },
    )


def source_listing(app: Sphinx, path: str, start: str, end: str) -> str:  # noqa: PLR0917 -- Liquid filter arguments are positional.
    """
    Select an inclusive range from a Python file by its text anchors.

    Returns
    -------
    str
        The source excerpt rendered with the walkthrough template.
    """
    module = app.srcdir.parent / path
    app.env.note_dependency(module)
    options = {
        "start-at": start,
        "end-at": end,
        "lineno-match": None,
        "dedent": None,
    }
    reader = LiteralIncludeReader(str(module), options, app.config)
    code, _ = reader.read()
    return render_listing(app, path=path, code=code, start=reader.lineno_start)


def listings(app: Sphinx) -> dict[str, str]:
    """
    Render the source listings used in the ExerciseView walkthrough.

    Returns
    -------
    dict
        Highlighted listings keyed by the chapter’s excerpt names.
    """
    module = app.srcdir.parent / SOURCE
    selections = app.srcdir / "_data/exercise_view_excerpts.json"
    for path in (module, selections):
        app.env.note_dependency(path)
    snippets = excerpts(
        module.read_text(encoding="utf-8"),
        selections=json.loads(selections.read_text(encoding="utf-8")),
    )
    return {
        name: render_listing(
            app,
            path=SOURCE,
            code=str(snippet["code"]),
            start=int(snippet["start"]),
        )
        for name, snippet in snippets.items()
    }
