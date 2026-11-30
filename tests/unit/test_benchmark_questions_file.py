from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from polbot.settings import Settings
from polbot_eval.benchmark.questions import PAIR_LISTS, BenchmarkQuestion, load_questions

BENCHMARK = Path("evals/quality/benchmark_questions.yaml")
DEMO = Path("evals/quality/demo_questions.yaml")
SOURCE_IDS = {"cao", "mobiliteitsregeling", "sabbatical"}


@pytest.fixture(scope="module")
def demo() -> dict[str, Any]:
    return yaml.safe_load(DEMO.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def questions(demo: dict[str, Any]) -> tuple[BenchmarkQuestion, ...]:
    return load_questions(yaml.safe_load(BENCHMARK.read_text(encoding="utf-8")), demo)


def test_every_demo_question_and_pair_is_in_the_benchmark(
    questions: tuple[BenchmarkQuestion, ...], demo: dict[str, Any]
) -> None:
    expected = {f"D{q['number']}" for q in demo["questions"]}
    expected |= {pair["id"] for name in PAIR_LISTS for pair in demo[name]}

    assert expected <= {q.id for q in questions}


def test_questions_written_without_the_corpus_are_in_the_test_part(
    questions: tuple[BenchmarkQuestion, ...],
) -> None:
    blind = [q for q in questions if q.origin in ("without_corpus", "team")]

    assert blind and all(q.part == "test" for q in blind)


def test_sections_and_places_are_in_documents_of_the_corpus(
    questions: tuple[BenchmarkQuestion, ...],
) -> None:
    sources = {s.source_id for q in questions for s in q.expected_sections}
    sources |= {p.source_id for q in questions for k in q.key_points for p in k.places}

    assert sources <= SOURCE_IDS


def test_every_question_is_shorter_than_the_limit(
    questions: tuple[BenchmarkQuestion, ...], make_settings: Callable[..., Settings]
) -> None:
    limit = make_settings().max_question_chars

    assert all(0 < len(q.question) < limit for q in questions)


def test_question_that_must_get_no_answer_expects_no_section(
    questions: tuple[BenchmarkQuestion, ...],
) -> None:
    unanswerable = [q for q in questions if q.expected_outcomes == ("insufficient_information",)]

    assert unanswerable and all(not q.expected_sections and not q.key_points for q in unanswerable)
