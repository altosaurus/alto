"""Question details for bug reports, and the issue forms."""

from __future__ import annotations

import json
import platform
import random
from collections.abc import (
    Callable,
    Iterator,
)
from pathlib import Path
from typing import NoReturn
from urllib.parse import (
    parse_qs,
    urlsplit,
)

import pytest

# noinspection PyPackageRequirements
import yaml
from PySide6.QtCore import QEvent
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from alto.audio import sounds
from alto.exercises.base import (
    REGISTRY,
    Question,
)
from alto.exercises.library import BeatIdentification
from alto.learning import Learner
from alto.location import database_path
from alto.report import (
    Attempt,
    QuestionDetails,
    bug_report_url,
    feature_request_url,
    main,
    system_description,
)
from alto.ui import motion
from alto.ui.practice.exercise_page import ExercisePage

FORM = Path(".github/ISSUE_TEMPLATE/bug-report.yml")
FEATURE_FORM = Path(".github/ISSUE_TEMPLATE/feature-request.yml")
ROADMAP = Path("docs/roadmap.md")
# The Beat Identification question from the report in issue #125: two
# measures of 3/4 that a learner answered as 6/8.
SAMPLE = Question(
    "What is the time signature?",
    choices=["2/4", "3/4", "4/4", "6/8", "9/8", "12/8"],
    answer="3/4",
    rhythm=(
        "eighth",
        "eighth",
        "sixteenth",
        "sixteenth",
        "sixteenth",
        "sixteenth",
        "quarter",
        "eighth-rest",
        "eighth",
        "eighth-rest",
        "eighth",
        "eighth-rest",
        "eighth",
    ),
)


@pytest.fixture
def page(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    practiced_learner: Callable[..., Learner],
) -> Iterator[ExercisePage]:
    """
    Open Beat Identification for a profile with a practice history.

    Parameters
    ----------
    app : QApplication
        The shared Qt application.
    monkeypatch : pytest.MonkeyPatch
        Silences the feedback sounds.
    practiced_learner : callable
        Builds the profile with its history.

    Yields
    ------
    ExercisePage
        The exercise screen.
    """
    del app
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(sounds, "play_notes", lambda *_args, **_kwargs: None)
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(sounds, "play_correct", lambda *_args, **_kwargs: None)
    view = ExercisePage(
        BeatIdentification(),
        rng=random.Random(1),
        learner=practiced_learner(30, name="Quillon Private"),
    )
    yield view
    view.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("exercise", REGISTRY, ids=lambda cls: cls.__name__)
def test_every_exercise_question_survives_the_copied_text(
    exercise: type,
) -> None:
    """
    Rebuild each built-in exercise's questions from the copied text.

    Parameters
    ----------
    exercise : type
        The exercise class.
    """
    rng = random.Random(7)
    instance = exercise()
    for _ in range(5):
        question = instance.generate(rng)
        details = QuestionDetails.capture(
            instance,
            question=question,
            answers=[Attempt(question.answer, kind="choice", correct=True)],
        )
        assert QuestionDetails.from_text(details.to_text()) == details


def test_a_grading_report_reproduces_after_the_learner_moves_on(
    page: ExercisePage,
    tmp_path: Path,
) -> None:
    """
    Regrade a copied 6/8 answer after the learner moves on.

    Parameters
    ----------
    page : ExercisePage
        Beat Identification for a practiced profile.
    tmp_path : Path
        Where the maintainer saves the pasted details.
    """
    page.controller.question = SAMPLE
    page.show_question(SAMPLE)
    six_eight = next(
        b for b in page.control_area.answers.buttons if b.text() == "6/8"
    )
    six_eight.click()
    assert page.controller.attempts == [
        Attempt("6/8", kind="choice", correct=False),
    ]
    page.toolbar.copy_btn.click()
    copied = QGuiApplication.clipboard().text()
    page.controller.next_question()
    assert page.controller.attempts == []
    issue = (
        "### Steps to reproduce\n\nI answered 6/8.\n\n"
        f"### Question details\n\n{copied}\n\n"
        "### Anything else\n\n_No response_"
    )
    details = QuestionDetails.from_text(issue)
    assert details.exercise == "BeatIdentification"
    assert details.question == SAMPLE
    assert details.regrade() == [False]
    saved = tmp_path / "question-details.txt"
    saved.write_text(issue, encoding="utf-8")
    assert main([str(saved)]) == 0


def test_copied_details_leave_out_the_profile_and_its_history(
    page: ExercisePage,
) -> None:
    """
    Keep the profile, its database and its history out of a report.

    Parameters
    ----------
    page : ExercisePage
        Beat Identification for a practiced profile.
    """
    learner = page.controller.learner
    assert learner is not None
    page.controller.question = SAMPLE
    text = page.copy_question_details()
    data = json.loads(text.split("```json\n")[1].split("\n```")[0])
    assert set(data) == {
        "format",
        "alto",
        "system",
        "qt",
        "exercise",
        "name",
        "pack",
        "settings",
        "question",
        "answers",
    }
    assert data["answers"] == []
    assert "Quillon" not in text
    assert str(database_path()) not in text
    assert str(Path.home()) not in text


def test_copy_is_unavailable_without_a_question(page: ExercisePage) -> None:
    """
    Copy nothing while no question is on screen.

    Parameters
    ----------
    page : ExercisePage
        Beat Identification for a practiced profile.
    """
    page.controller.question = None
    assert page.copy_question_details() == ""


def test_a_changed_grade_is_reported(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Say when an answer would now get a different grade than the report.

    Parameters
    ----------
    tmp_path : Path
        Where the details are saved.
    capsys : pytest.CaptureFixture
        The printed summary.
    """
    details = QuestionDetails(
        "BeatIdentification",
        name="Beat Identification",
        question=SAMPLE,
        answers=(
            Attempt("3/4", kind="choice", correct=False),
            Attempt("4/4", kind="beats", correct=False),
        ),
    )
    saved = tmp_path / "details.txt"
    saved.write_text(details.to_text(), encoding="utf-8")
    assert main([str(saved)]) == 1
    printed: str = capsys.readouterr().out
    assert "3/4: graded incorrect, but graded correct now (differs)" in printed
    assert (
        "4/4: graded incorrect; grade it again on the exercise screen"
        in printed
    )


def test_unreadable_details_are_refused(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Refuse text without details, and details from a newer format.

    Parameters
    ----------
    tmp_path : Path
        Where the details are saved.
    capsys : pytest.CaptureFixture
        The printed message.
    """
    saved = tmp_path / "details.txt"
    saved.write_text(
        '```json\n{"format": 99, "question": {}}\n```',
        encoding="utf-8",
    )
    assert main([str(saved)]) == 2
    printed: str = capsys.readouterr().out
    assert "newer Alto" in printed
    assert main([]) == 2


def test_report_link_fills_in_fields_the_form_has() -> None:
    """Prefill only fields the bug report form defines."""
    form = yaml.safe_load(FORM.read_text(encoding="utf-8"))
    ids = {field["id"] for field in form["body"] if "id" in field}
    url = urlsplit(bug_report_url())
    query = parse_qs(url.query)
    assert query.pop("template") == [FORM.name]
    assert set(query) <= ids
    assert set(query) == {"version", "os"}
    required = {
        field["id"]
        for field in form["body"]
        if field.get("validations", {}).get("required")
    }
    assert required == {"version", "os", "steps", "expected", "observed"}


def test_feature_request_link_opens_the_feature_form() -> None:
    """Open the feature request form and check its required fields."""
    form = yaml.safe_load(FEATURE_FORM.read_text(encoding="utf-8"))
    query = parse_qs(urlsplit(feature_request_url()).query)
    assert query == {"template": [FEATURE_FORM.name]}
    assert form["labels"] == ["enhancement"]
    required = {
        field["id"]
        for field in form["body"]
        if field.get("validations", {}).get("required")
    }
    assert required == {"part", "feature", "motivation"}
    check = next(
        field for field in form["body"] if field.get("id") == "roadmap-check"
    )
    assert all(option["required"] for option in check["attributes"]["options"])


def test_feature_request_music_topics_match_the_roadmap() -> None:
    """Offer the roadmap's music sections as the form's music topics."""
    form = yaml.safe_load(FEATURE_FORM.read_text(encoding="utf-8"))
    topic = next(field for field in form["body"] if field.get("id") == "topic")
    alpha = ROADMAP.read_text(encoding="utf-8").split("## Alpha phase")[1]
    alpha = alpha.split("\n## ")[0]
    sections = [
        line.removeprefix("### ")
        for line in alpha.splitlines()
        if line.startswith("### ")
    ]
    # The last two sections are about the app, which the form's
    # "Part of Alto" question covers.
    assert sections[-2:] == ["Lessons and practice", "App features"]
    assert topic["attributes"]["options"] == sections[:-2]


def test_copy_confirms_with_a_check_then_restores_the_button(
    page: ExercisePage,
) -> None:
    """
    Show a green check and "Copied!" after a copy, then the clipboard.

    Parameters
    ----------
    page : ExercisePage
        Beat Identification for a practiced profile.
    """
    button = page.toolbar.copy_btn
    assert button.toolTip() == "Copy question details"
    clipboard = button.icon().pixmap(24).toImage()
    page.controller.question = SAMPLE
    button.click()
    assert button.accessibleDescription() == "Copied!"
    assert button.icon().pixmap(24).toImage() != clipboard
    motion.settle()
    assert button.accessibleDescription() == ""
    assert button.icon().pixmap(24).toImage() == clipboard


def test_plain_text_settings_are_kept_as_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Copy settings that are not JSON as the text the exercise gave.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Gives the exercise a plain-text settings signature.
    """
    exercise = BeatIdentification()
    monkeypatch.setattr(
        exercise,
        "settings_signature",
        lambda: "compound meters only",
    )
    details = QuestionDetails.capture(
        exercise,
        question=SAMPLE,
        answers=[],
    )
    assert details.settings == "compound meters only"
    assert QuestionDetails.from_text(details.to_text()) == details


def test_a_report_without_answers_says_so(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Say there is nothing to grade when the report has no answers.

    Parameters
    ----------
    tmp_path : Path
        Where the details are saved.
    capsys : pytest.CaptureFixture
        The printed summary.
    """
    details = QuestionDetails(
        "BeatIdentification",
        name="",
        question=SAMPLE,
    )
    saved = tmp_path / "details.txt"
    saved.write_text(details.to_text(), encoding="utf-8")
    assert main([str(saved)]) == 0
    printed: str = capsys.readouterr().out
    assert "BeatIdentification · What is the time signature?" in printed
    assert "an unknown version on an unknown system" in printed
    assert "The report has no answers to grade." in printed


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("Darwin", "macOS 15.1"),
        ("Windows", "Windows 11 (10.0.26100)"),
        ("Linux", "Ubuntu 24.04.1 LTS (Linux)"),
        ("FreeBSD", "FreeBSD-14.1"),
    ],
)
def test_the_system_is_named_for_each_platform(
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    expected: str,
) -> None:
    """
    Name the operating system the way people know it.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Stands in for the platform module.
    kind : str
        The platform's system name.
    expected : str
        The description the bug report form gets.
    """
    monkeypatch.setattr(platform, "system", lambda: kind)
    monkeypatch.setattr(
        platform,
        "mac_ver",
        lambda: ("15.1", ("", "", ""), "arm64"),
    )
    monkeypatch.setattr(platform, "release", lambda: "11")
    monkeypatch.setattr(platform, "version", lambda: "10.0.26100")
    monkeypatch.setattr(
        platform,
        "freedesktop_os_release",
        lambda: {"PRETTY_NAME": "Ubuntu 24.04.1 LTS"},
    )
    monkeypatch.setattr(platform, "platform", lambda: "FreeBSD-14.1")
    assert system_description() == expected


def test_linux_without_os_release_uses_the_kernel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Fall back to the kernel release when os-release cannot be read.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Stands in for the platform module.
    """

    def missing() -> NoReturn:
        """
        Fail the way a system without an os-release file does.

        Raises
        ------
        OSError
            Always.
        """
        raise OSError

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(platform, "release", lambda: "6.8.0")
    monkeypatch.setattr(platform, "freedesktop_os_release", missing)
    assert system_description() == "Linux 6.8.0"
