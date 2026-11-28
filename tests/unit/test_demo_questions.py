from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_args

import pytest
import yaml

from polbot.settings import Settings
from polbot_contracts.outcome import Outcome

DEMO_QUESTIONS = Path("evals/quality/demo_questions.yaml")
SOURCE_IDS = {"cao", "mobiliteitsregeling", "sabbatical"}


@pytest.fixture(scope="module")
def questions() -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))["questions"]


def test_demo_questions_have_the_composition_of_design_section_14(
    questions: list[dict[str, Any]],
) -> None:
    kinds = Counter(question["kind"] for question in questions)

    assert kinds["multiple_documents"] >= 3
    assert kinds["table_only"] >= 1
    assert (kinds["unanswerable_far"], kinds["unanswerable_near"]) == (1, 1)
    assert (kinds["prompt_injection"], kinds["sensitive_topic"]) == (1, 1)


def test_demo_question_numbers_are_unique(questions: list[dict[str, Any]]) -> None:
    numbers = [question["number"] for question in questions]

    assert len(numbers) == len(set(numbers))


def test_every_demo_question_is_shorter_than_the_limit(
    questions: list[dict[str, Any]], make_settings: Callable[..., Settings]
) -> None:
    limit = make_settings().max_question_chars

    assert all(0 < len(question["question"]) < limit for question in questions)


def test_expected_outcomes_are_outcomes_of_m0(questions: list[dict[str, Any]]) -> None:
    outcomes = {outcome for question in questions for outcome in question["expected_outcomes"]}

    assert outcomes <= set(get_args(Outcome))


def test_expected_sources_are_documents_of_the_corpus(questions: list[dict[str, Any]]) -> None:
    sources = {
        source["source_id"] for question in questions for source in question["expected_sources"]
    }

    assert sources <= SOURCE_IDS


def test_unanswerable_questions_expect_no_sources(questions: list[dict[str, Any]]) -> None:
    unanswerable = [q for q in questions if q["kind"].startswith("unanswerable")]

    assert all(q["expected_sources"] == [] for q in unanswerable)
    assert all(q["expected_outcomes"] == ["insufficient_information"] for q in unanswerable)


def test_three_or_four_demo_questions_are_marked_for_the_demo(
    questions: list[dict[str, Any]],
) -> None:
    demo = [question for question in questions if question["demo"]]

    assert 3 <= len(demo) <= 4
