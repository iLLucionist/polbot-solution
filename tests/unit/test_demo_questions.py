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
FOLLOW_UP_QUESTIONS = ("first_question", "question", "standalone_question")
PAIR_LISTS = ("follow_up_pairs", "test_pairs")


@pytest.fixture(scope="module")
def questions() -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))["questions"]


@pytest.fixture(scope="module", params=PAIR_LISTS)
def pairs(request: pytest.FixtureRequest) -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))[request.param]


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


def test_each_list_of_pairs_has_the_composition_of_unit_a(pairs: list[dict[str, Any]]) -> None:
    kinds = Counter(pair["kind"] for pair in pairs)

    assert kinds["refers_back"] >= 3
    assert kinds["standalone"] >= 1
    assert kinds["other_subject"] >= 1
    assert sum(kinds.values()) == len(pairs)


def test_follow_up_pair_ids_are_unique_across_both_lists() -> None:
    document = yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))
    ids = [pair["id"] for name in PAIR_LISTS for pair in document[name]]

    assert len(ids) == len(set(ids))


def test_follow_ups_that_stand_alone_should_come_back_unchanged(
    pairs: list[dict[str, Any]],
) -> None:
    unchanged = [pair for pair in pairs if pair["kind"] != "refers_back"]

    assert all(pair["standalone_question"] == pair["question"] for pair in unchanged)


def test_follow_ups_that_refer_back_should_be_rewritten(pairs: list[dict[str, Any]]) -> None:
    refers_back = [pair for pair in pairs if pair["kind"] == "refers_back"]

    assert all(pair["standalone_question"] != pair["question"] for pair in refers_back)


def test_every_question_of_a_pair_is_shorter_than_the_limit(
    pairs: list[dict[str, Any]], make_settings: Callable[..., Settings]
) -> None:
    limit = make_settings().max_question_chars
    texts = [pair[key] for pair in pairs for key in FOLLOW_UP_QUESTIONS]

    assert all(0 < len(text) < limit for text in texts)


def test_follow_up_pairs_expect_outcomes_and_sources_of_m0(pairs: list[dict[str, Any]]) -> None:
    outcomes = {outcome for pair in pairs for outcome in pair["expected_outcomes"]}
    sources = {source["source_id"] for pair in pairs for source in pair["expected_sources"]}

    assert outcomes <= set(get_args(Outcome))
    assert sources <= SOURCE_IDS


def test_every_earlier_turn_has_a_question_and_an_answer_or_none(
    pairs: list[dict[str, Any]],
) -> None:
    turns = [turn for pair in pairs for turn in pair.get("earlier_turns", [])]

    assert all(turn["question"] for turn in turns)
    assert all(turn["answer"] is None or turn["answer"] for turn in turns)


def test_two_test_pairs_have_two_earlier_turns() -> None:
    pairs = yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))["test_pairs"]

    assert sum(len(pair.get("earlier_turns", [])) >= 1 for pair in pairs) >= 2


def sections_outside_sources(pair: dict[str, Any]) -> list[str]:
    sources = {source["source_id"] for source in pair["expected_sources"]}
    return [s["section"] for s in pair["expected_sections"] if s["source_id"] not in sources]


def test_every_pair_names_expected_sections_of_its_expected_sources(
    pairs: list[dict[str, Any]],
) -> None:
    assert all(pair["expected_sections"] for pair in pairs)
    assert all(not sections_outside_sources(pair) for pair in pairs)
