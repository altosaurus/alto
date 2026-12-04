"""
Tests for the script that writes the code review checklist.

The checklist is ticked by hand, so these tests check that rerunning the
script keeps the ticks, and unticks only the code that changed.
"""

from __future__ import annotations

import doctest
import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
MODULE = "alto/a.py"
SOURCE = '''class Session:
    """A session."""

    size = 1

    def open(self):
        return 1

    def close(self):
        return 2


def main():
    return 0
'''


def load() -> ModuleType:
    """
    Load `scripts/review_checklist.py` as a module, without running it.

    Its dataclass looks itself up in `sys.modules`, so the module is
    registered there before it runs.

    Returns
    -------
    ModuleType
        The loaded module.
    """
    spec = importlib.util.spec_from_file_location(
        "review_checklist",
        ROOT / "scripts" / "review_checklist.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


review_checklist = load()


def tick(
    text: str,
    *,
    name: str,
) -> str:
    """
    Tick one item, as the reviewer would by hand.

    Parameters
    ----------
    text : str
        The checklist.
    name : str
        The item's name as shown. Keyword-only.

    Returns
    -------
    str
        The checklist with that item ticked.
    """
    return text.replace(f"- [ ] `{name}`", f"- [x] `{name}`", 1)


def run(
    source: str,
    *,
    previous: str = "",
) -> tuple[str, int, int]:
    """
    Write the checklist for one module.

    Parameters
    ----------
    source : str
        The module's source.
    previous : str, default ""
        The checklist as it was. Keyword-only.

    Returns
    -------
    tuple
        The checklist, the ticked count and the changed count.
    """
    return review_checklist.checklist({MODULE: source}, previous=previous)


def test_the_doctests_of_the_script_pass() -> None:
    """Run the examples in the script's docstrings."""
    result = doctest.testmod(
        review_checklist,
        optionflags=doctest.NORMALIZE_WHITESPACE | doctest.ELLIPSIS,
    )
    assert result.attempted and not result.failed


def test_methods_are_listed_under_their_class() -> None:
    """Methods are indented under their class, with a module count."""
    text, _, _ = run(SOURCE)
    assert f"## {MODULE}\n\n0 of 4 reviewed\n" in text
    items = [line for line in text.splitlines() if "- [" in line]
    assert [line.split("`")[1] for line in items] == [
        "Session",
        "open",
        "close",
        "main",
    ]
    assert [line.index("-") for line in items] == [0, 2, 2, 0]


def test_editing_a_method_unticks_only_that_method() -> None:
    """A class's own lines and its other methods keep their ticks."""
    first, _, _ = run(SOURCE)
    for name in ("Session", "open", "close"):
        first = tick(first, name=name)
    edited = SOURCE.replace("return 1", "return 10")
    text, done, changed = run(edited, previous=first)
    assert (done, changed) == (2, 1)
    assert "- [ ] `open` **changed since review**" in text
    assert "- [x] `Session` (class) <!--" in text
    assert "- [x] `close` <!--" in text


def test_ticking_a_changed_item_again_clears_its_mark() -> None:
    """Once the reviewer rereads and ticks it, the mark goes away."""
    first, _, _ = run(SOURCE)
    edited = SOURCE.replace("return 2", "return 20")
    flagged, _, _ = run(edited, previous=tick(first, name="close"))
    text, done, changed = run(edited, previous=tick(flagged, name="close"))
    assert (done, changed) == (1, 0)
    assert "changed since review" not in text


def test_the_command_keeps_ticks_in_the_file(tmp_path: Path) -> None:
    """
    Rerunning the command over the real source keeps a tick.

    Parameters
    ----------
    tmp_path : Path
        A folder for the checklist.
    """
    target = tmp_path / "review.md"
    arguments = ["--file", str(target), "--roadmap", str(tmp_path / "no")]
    assert review_checklist.main(arguments) == 0
    target.write_text(tick(target.read_text(), name="main"))
    assert review_checklist.main(arguments) == 0
    assert "- [x] `main` <!--" in target.read_text()


def test_a_fully_ticked_module_becomes_first_pass(tmp_path: Path) -> None:
    """
    Ticking every entry of a module promotes its roadmap row once.

    Parameters
    ----------
    tmp_path : Path
        A folder for the checklist and the roadmap.
    """
    target = tmp_path / "review.md"
    roadmap = tmp_path / "roadmap.md"
    row = "| [`{0}`]({{{{ source }}}}/alto/{0}) | About it. | {1} |"
    roadmap.write_text(
        "\n".join(
            [
                row.format("__main__.py", "Planned"),
                row.format("application.py", "Planned"),
                row.format("audio.py", "{{ complete }}"),
            ],
        ),
    )
    arguments = ["--file", str(target), "--roadmap", str(roadmap)]
    review_checklist.main(arguments)
    target.write_text(
        tick(target.read_text(), name="main").replace(
            "## alto/audio.py",
            "## alto/audio.py\n\n- [x] `x` <!-- 0000000 -->",
        ),
    )
    review_checklist.main(arguments)
    rows = roadmap.read_text().splitlines()
    assert rows[0].endswith(f"| {review_checklist.FIRST_PASS} |")
    assert rows[1].endswith("| Planned |")
    assert rows[2].endswith("| {{ complete }} |")


def test_downloaded_module_status_survives_regeneration() -> None:
    """Keep the reviewer's status for a module without definitions."""
    empty = "alto/empty.py"
    downloaded = (
        f"## {empty}\n\nStatus: First pass\n\nNo classes or functions.\n"
    )
    row = "| [`empty.py`]({{ source }}/alto/empty.py) | Empty. | Planned |"
    text, checked, _ = review_checklist.checklist(
        {empty: ""},
        previous=downloaded,
    )
    assert checked == 0
    data = review_checklist.review_page_data(text, roadmap=row)
    (module,) = data["modules"]
    assert module["items"] == []
    assert module["savedStatus"] == "First pass"
    assert module["roadmapStatus"] == "Planned"
    updated, moved = review_checklist.promote(
        row,
        finished=set(),
        statuses={empty: module["savedStatus"]},
    )
    assert moved == [empty]
    assert review_checklist.FIRST_PASS in updated
