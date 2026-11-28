"""
Describe the question on screen for a bug report, and check a report.

A learner who thinks an answer was graded wrongly copies the question's
details from the exercise toolbar and pastes them into the bug report
form. The details hold the question as it was shown, the settings that
shaped it and the answers given, and nothing about the learner's
profile or practice history. A maintainer runs this module on the
pasted text to rebuild the question and grade the answers again::

    python -m alto.report question-details.txt

Examples
--------
>>> details = QuestionDetails(
...     "NoteNames",
...     name="Note Identification",
...     question=Question("Name it.", choices=["C", "D"], answer="C"),
...     answers=(Attempt("D", kind="choice", correct=False),),
... )
>>> QuestionDetails.from_text(details.to_text()) == details
True
"""

from __future__ import annotations

import json
import platform
import re
import sys
from collections.abc import Sequence
from dataclasses import (
    KW_ONLY,
    dataclass,
)
from pathlib import Path
from urllib.parse import urlencode

from PySide6.QtCore import qVersion

from alto.exercises.base import (
    Exercise,
    Question,
)
from alto.exercises.packs import PackExercise
from alto.updates import installed_version

# The version of the copied format. Raise it when a change would stop an
# older Alto's details from being read.
FORMAT = 1
ISSUE_FORM = "https://github.com/altosaurus/alto/issues/new"
BUG_REPORT_TEMPLATE = "bug-report.yml"
FEATURE_REQUEST_TEMPLATE = "feature-request.yml"
# Answers made by pressing a button, a pair of them, or a notation
# symbol are graded by `Question.check` alone, so they can be graded
# again from the details.
REGRADED_KINDS = (
    "choice",
    "pair",
    "notation",
    "signature",
)
_JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n\s*```", re.DOTALL)


@dataclass(frozen=True)
class Attempt:
    """
    One graded answer to a question.

    Attributes
    ----------
    given : str
        The answer as Alto describes it, such as a button's text.
    kind : str
        The input that produced it, such as "choice", "pair" or "note".
    correct : bool
        Whether Alto graded it correct.

    Examples
    --------
    >>> Attempt("6/8", kind="choice", correct=False).correct
    False
    """

    given: str
    _: KW_ONLY
    kind: str
    correct: bool


@dataclass(frozen=True)
class QuestionDetails:
    """
    What a bug report needs to reproduce one question and its grading.

    Attributes
    ----------
    exercise : str
        The exercise's class name, as practice history records it.
    name : str
        The exercise's title on screen.
    question : Question
        The question as it was shown, including the expected answer.
    answers : tuple of Attempt
        The graded answers to the question, oldest first.
    settings : object
        The exercise's settings signature, parsed from JSON when it is
        JSON. None means the exercise's defaults in that Alto version.
    pack : str
        The pack ID of a plugin exercise, or "" for a built-in one.
    alto : str
        The Alto version.
    system : str
        The operating system.
    qt : str
        The Qt version.

    Examples
    --------
    >>> details = QuestionDetails(
    ...     "OrderOfKeys",
    ...     name="Order of Keys",
    ...     question=Question("?", choices=["A"], answer="A"),
    ... )
    >>> details.answers, details.settings
    ((), None)
    """

    exercise: str
    _: KW_ONLY
    name: str
    question: Question
    answers: tuple[Attempt, ...] = ()
    settings: object = None
    pack: str = ""
    alto: str = ""
    system: str = ""
    qt: str = ""

    @classmethod
    def capture(
        cls,
        exercise: Exercise,
        *,
        question: Question,
        answers: Sequence[Attempt],
    ) -> QuestionDetails:
        """
        Describe a question on screen in the running Alto.

        Parameters
        ----------
        exercise : Exercise
            The exercise that asked the question.
        question : Question
            The question on screen.
        answers : sequence of Attempt
            The answers graded so far, oldest first.

        Returns
        -------
        QuestionDetails
            The details, with this Alto's version and system.

        Examples
        --------
        >>> from alto.exercises.library import OrderOfKeys
        >>> details = QuestionDetails.capture(
        ...     OrderOfKeys(),
        ...     question=Question("?", choices=["A"], answer="A"),
        ...     answers=[],
        ... )
        >>> details.exercise, details.alto == installed_version()
        ('OrderOfKeys', True)
        """
        found = exercise.settings_signature()
        try:
            settings: object = json.loads(found) if found else None
        except json.JSONDecodeError:
            settings = found
        return cls(
            type(exercise).__name__,
            name=exercise.name,
            question=question,
            answers=tuple(answers),
            settings=settings,
            pack=exercise.pack_id
            if isinstance(exercise, PackExercise)
            else "",
            alto=installed_version(),
            system=system_description(),
            qt=qVersion(),
        )

    def to_text(self) -> str:
        """
        Write the details for pasting into a bug report.

        A short summary for people comes first, then a JSON block that
        `from_text` reads.

        Returns
        -------
        str
            Markdown that GitHub shows as a list and a code block.

        Examples
        --------
        >>> text = QuestionDetails(
        ...     "BeatIdentification",
        ...     name="Beat Identification",
        ...     question=Question(
        ...         "What is the time signature?",
        ...         choices=["3/4", "6/8"],
        ...         answer="3/4",
        ...     ),
        ...     answers=(Attempt("6/8", kind="choice", correct=False),),
        ... ).to_text()
        >>> print(text.split("```")[0].strip())
        **Alto question details**
        - Exercise: Beat Identification
        - Prompt: What is the time signature?
        - Expected answer: 3/4
        - Answer given: 6/8, graded incorrect
        """
        lines = ["**Alto question details**"]
        if self.alto:
            qt = f", Qt {self.qt}" if self.qt else ""
            lines.append(f"- Alto {self.alto} on {self.system}{qt}")
        plugin = f" (plugin {self.pack})" if self.pack else ""
        lines.append(f"- Exercise: {self.name}{plugin}")
        prompt = self.question.prompt or self.question.caption
        if prompt:
            lines.append(f"- Prompt: {prompt}")
        if self.question.answer:
            lines.append(f"- Expected answer: {self.question.answer}")
        lines.extend(
            f"- Answer given: {a.given}, graded {grade_word(a.correct)}"
            for a in self.answers
        )
        if not self.answers:
            lines.append("- No answer given yet")
        data = {
            "format": FORMAT,
            "alto": self.alto,
            "system": self.system,
            "qt": self.qt,
            "exercise": self.exercise,
            "name": self.name,
            "pack": self.pack,
            "settings": self.settings,
            "question": compact_question(self.question),
            "answers": [
                {
                    "given": a.given,
                    "kind": a.kind,
                    "correct": a.correct,
                }
                for a in self.answers
            ],
        }
        block = json.dumps(data, indent=2, ensure_ascii=False)
        return "\n".join(lines) + f"\n\n```json\n{block}\n```\n"

    @classmethod
    def from_text(cls, text: str) -> QuestionDetails:
        """
        Read details pasted from a bug report.

        Parameters
        ----------
        text : str
            The copied details, or the whole issue text around them.
            The JSON on its own is accepted too.

        Returns
        -------
        QuestionDetails
            The details, with the question rebuilt.

        Raises
        ------
        ValueError
            If the text holds no question details, or details in a
            newer format.

        Examples
        --------
        >>> QuestionDetails.from_text("My answer was wrong.")
        Traceback (most recent call last):
        ...
        ValueError: The text holds no Alto question details.
        """
        found = _JSON_BLOCK.search(text)
        try:
            data = json.loads(found.group(1) if found else text)
        except json.JSONDecodeError:
            data = None
        if not isinstance(data, dict) or "question" not in data:
            msg = "The text holds no Alto question details."
            raise ValueError(msg)
        if data.get("format", FORMAT) > FORMAT:
            msg = (
                "These details come from a newer Alto. "
                "Read them with that version."
            )
            raise ValueError(msg)
        return cls(
            str(data["exercise"]),
            name=str(data.get("name", "")),
            question=Question.from_dict(data["question"]),
            answers=tuple(
                Attempt(
                    str(a["given"]),
                    kind=str(a["kind"]),
                    correct=bool(a["correct"]),
                )
                for a in data.get("answers", [])
            ),
            settings=data.get("settings"),
            pack=str(data.get("pack", "")),
            alto=str(data.get("alto", "")),
            system=str(data.get("system", "")),
            qt=str(data.get("qt", "")),
        )

    def regrade(self) -> list[bool | None]:
        """
        Grade each answer again with this Alto's code.

        Returns
        -------
        list of bool or None
            For each answer, whether it is correct now, or None when it
            cannot be graded outside the exercise screen: a placed note,
            scale, clef or beat, or one part of a question that needs
            several answers.

        Examples
        --------
        >>> QuestionDetails(
        ...     "BeatIdentification",
        ...     name="Beat Identification",
        ...     question=Question(
        ...         "?", choices=["3/4", "6/8"], answer="3/4"
        ...     ),
        ...     answers=(
        ...         Attempt("6/8", kind="choice", correct=False),
        ...         Attempt("D4", kind="note", correct=True),
        ...     ),
        ... ).regrade()
        [False, None]
        """
        return [
            self.question.check(a.given)
            if a.kind in REGRADED_KINDS and not self.question.required
            else None
            for a in self.answers
        ]


def grade_word(correct: bool) -> str:
    """
    Name a grade in a report.

    Parameters
    ----------
    correct : bool
        Whether the answer was graded correct.

    Returns
    -------
    str
        "correct" or "incorrect".

    Examples
    --------
    >>> grade_word(False)
    'incorrect'
    """
    return "correct" if correct else "incorrect"


def compact_question(question: Question) -> dict[str, object]:
    """
    Give a question's data without the fields left at their defaults.

    `Question.from_dict` fills the missing fields back in.

    Parameters
    ----------
    question : Question
        The question to describe.

    Returns
    -------
    dict
        The prompt, choices and answer, and every other field that
        differs from its default.

    Examples
    --------
    >>> compact_question(
    ...     Question("Name it.", choices=["C"], answer="C", key=2)
    ... )
    {'prompt': 'Name it.', 'choices': ['C'], 'answer': 'C', 'key': 2}
    """
    blank = Question("", choices=[], answer="").to_dict()
    return {
        name: value
        for name, value in question.to_dict().items()
        if name in ("prompt", "choices", "answer") or value != blank[name]
    }


def system_description() -> str:
    """
    Name the operating system the way a bug report asks for it.

    Returns
    -------
    str
        For example "Ubuntu 24.04.1 LTS (Linux)", "macOS 15.1" or
        "Windows 11 (10.0.26100)".

    Examples
    --------
    >>> bool(system_description())
    True
    """
    kind = platform.system()
    if kind == "Darwin":
        return f"macOS {platform.mac_ver()[0]}".strip()
    if kind == "Windows":
        return f"Windows {platform.release()} ({platform.version()})"
    if kind == "Linux":
        try:
            name = platform.freedesktop_os_release().get("PRETTY_NAME", "")
        except OSError:
            name = ""
        return f"{name} (Linux)" if name else f"Linux {platform.release()}"
    return platform.platform()


def bug_report_url() -> str:
    """
    Link to the bug report form with this Alto's version and system
    filled in.

    Returns
    -------
    str
        The address of a new issue that uses the bug report form.

    Examples
    --------
    >>> bug_report_url().startswith(
    ...     "https://github.com/altosaurus/alto/issues/new?template=bug-report.yml&version="
    ... )
    True
    """
    query = urlencode(
        {
            "template": BUG_REPORT_TEMPLATE,
            "version": installed_version(),
            "os": system_description(),
        },
    )
    return f"{ISSUE_FORM}?{query}"


def feature_request_url() -> str:
    """
    Link to the feature request form.

    Returns
    -------
    str
        The address of a new issue that uses the feature request form.

    Examples
    --------
    >>> feature_request_url()
    'https://github.com/altosaurus/alto/issues/new?template=feature-request.yml'
    """
    query = urlencode({"template": FEATURE_REQUEST_TEMPLATE})
    return f"{ISSUE_FORM}?{query}"


def main(argv: Sequence[str] | None = None) -> int:
    """
    Rebuild a reported question and grade its answers again.

    Parameters
    ----------
    argv : sequence of str or None
        One path to a file holding the pasted details, or "-" to read
        them from standard input. None reads the command line.

    Returns
    -------
    int
        0 when every answer that can be graded again gets the grade
        the report shows, 1 when one does not, and 2 when the details
        cannot be read.

    Examples
    --------
    >>> main(["missing-details.txt"])
    Cannot read missing-details.txt.
    2
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("Usage: python -m alto.report DETAILS-FILE")
        print("Use - as the file to read standard input.")
        return 2
    try:
        text = (
            sys.stdin.read()
            if args[0] == "-"
            else Path(args[0]).read_text(encoding="utf-8")
        )
        details = QuestionDetails.from_text(text)
    except OSError:
        print(f"Cannot read {args[0]}.")
        return 2
    except ValueError as error:
        print(error)
        return 2
    question = details.question
    title = details.name or details.exercise
    print(f"{title} · {question.prompt or question.caption}")
    version = details.alto or "an unknown version"
    system = details.system or "an unknown system"
    print(f"Reported by Alto {version} on {system}")
    print(f"Expected answer: {question.answer}")
    if not details.answers:
        print("The report has no answers to grade.")
    matched = True
    for attempt, now in zip(details.answers, details.regrade(), strict=True):
        reported = f"{attempt.given}: graded {grade_word(attempt.correct)}"
        if now is None:
            print(f"{reported}; grade it again on the exercise screen")
            continue
        regraded = grade_word(now)
        if now == attempt.correct:
            print(f"{reported}, graded {regraded} again (matches)")
        else:
            matched = False
            print(f"{reported}, but graded {regraded} now (differs)")
    return 0 if matched else 1


if __name__ == "__main__":
    raise SystemExit(main())
