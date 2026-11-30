from typing import Any

import pytest

from polbot_eval.benchmark.questions import load_questions

DEMO: dict[str, Any] = {
    "questions": [
        {
            "number": 1,
            "question": "Hoe lang is de proeftijd?",
            "kind": "one_document",
            "expected_outcomes": ["answered"],
            "key_points": ["Ten hoogste één maand.", "Schriftelijk."],
            "not_in_answer": ["Twee maanden."],
        }
    ],
    "follow_up_pairs": [
        {
            "id": "P1",
            "kind": "refers_back",
            "earlier_turns": [{"question": "Eerder?", "answer": None}],
            "first_question": "Wat is het salaris in schaal 10?",
            "first_answer": "Het hangt af van de trede [1].",
            "question": "En de middelste trede?",
            "standalone_question": "Wat is de middelste trede van schaal 10?",
            "expected_outcomes": ["answered"],
            "expected_sections": [{"source_id": "cao", "section": "Bruto maandsalarissen"}],
            "key_points": ["P5 en P6."],
        }
    ],
    "test_pairs": [],
    "check_pairs": [],
}

WRITTEN: dict[str, Any] = {
    "id": "N1",
    "part": "test",
    "origin": "without_corpus",
    "kind": "exception",
    "question": "Mag ik een bijbaan?",
    "expected_outcomes": ["answered"],
    "key_points": ["Met toestemming."],
}


def test_demo_question_takes_its_text_and_key_points_from_the_demo_file() -> None:
    benchmark = {"questions": [{"id": "D1", "from": "demo", "part": "development"}]}

    (question,) = load_questions(benchmark, DEMO)

    assert (question.origin, question.question) == ("demo", "Hoe lang is de proeftijd?")
    assert [point.text for point in question.key_points] == [
        "Ten hoogste één maand.",
        "Schriftelijk.",
    ]
    assert question.not_in_answer == ("Twee maanden.",)


def test_pair_searches_with_its_standalone_question_and_keeps_its_turns() -> None:
    benchmark = {"questions": [{"id": "P1", "from": "demo", "part": "development"}]}

    (question,) = load_questions(benchmark, DEMO)

    assert question.question == "En de middelste trede?"
    assert question.search_question == "Wat is de middelste trede van schaal 10?"
    assert [turn.question for turn in question.turns] == [
        "Eerder?",
        "Wat is het salaris in schaal 10?",
    ]
    assert question.expected_sections[0].section == "Bruto maandsalarissen"


def test_written_question_searches_with_itself() -> None:
    (question,) = load_questions({"questions": [WRITTEN]}, DEMO)

    assert question.search_question == question.question == "Mag ik een bijbaan?"
    assert (question.origin, question.turns) == ("without_corpus", ())


def test_written_question_without_origin_fails() -> None:
    entry = {key: value for key, value in WRITTEN.items() if key != "origin"}

    with pytest.raises(KeyError):
        load_questions({"questions": [entry]}, DEMO)


def test_unknown_demo_id_fails() -> None:
    benchmark = {"questions": [{"id": "D9", "from": "demo", "part": "test"}]}

    with pytest.raises(ValueError, match="D9"):
        load_questions(benchmark, DEMO)


def test_question_named_twice_fails() -> None:
    with pytest.raises(ValueError, match="twice"):
        load_questions({"questions": [WRITTEN, WRITTEN]}, DEMO)


def test_places_must_give_one_list_per_key_point() -> None:
    entry: dict[str, Any] = {**WRITTEN, "places": [[], []]}

    with pytest.raises(ValueError, match="2 lists of places, 1 key points"):
        load_questions({"questions": [entry]}, DEMO)


def test_places_go_to_their_key_point() -> None:
    place = {"source_id": "cao", "quote": "met schriftelijke toestemming"}
    entry = {**WRITTEN, "places": [[place]]}

    (question,) = load_questions({"questions": [entry]}, DEMO)

    assert question.key_points[0].places[0].quote == "met schriftelijke toestemming"


def test_question_not_located_yet_has_key_points_without_places() -> None:
    (question,) = load_questions({"questions": [WRITTEN]}, DEMO)

    assert question.key_points[0].places == ()


def test_sections_of_the_entry_go_before_those_of_the_demo_file() -> None:
    sections = [{"source_id": "cao", "section": "2.5 Proeftijd"}]
    benchmark = {
        "questions": [{"id": "D1", "from": "demo", "part": "test", "expected_sections": sections}]
    }

    (question,) = load_questions(benchmark, DEMO)

    assert question.expected_sections[0].section == "2.5 Proeftijd"


def test_question_that_must_get_no_answer_has_no_key_points_to_cover() -> None:
    demo = {
        **DEMO,
        "questions": [
            {
                "number": 10,
                "question": "Wat is het wifi-wachtwoord?",
                "kind": "unanswerable_far",
                "expected_outcomes": ["insufficient_information"],
                "key_points": ["De melding dat de documenten hier geen antwoord op geven."],
                "not_in_answer": ["Een verzonnen wachtwoord."],
            }
        ],
    }
    benchmark = {"questions": [{"id": "D10", "from": "demo", "part": "development"}]}

    (question,) = load_questions(benchmark, demo)

    assert question.key_points == ()
    assert question.not_in_answer == ("Een verzonnen wachtwoord.",)


def test_key_point_named_to_skip_is_left_out() -> None:
    benchmark = {
        "questions": [{"id": "D1", "from": "demo", "part": "test", "skip_key_points": [2]}]
    }

    (question,) = load_questions(benchmark, DEMO)

    assert [point.text for point in question.key_points] == ["Ten hoogste één maand."]


def test_question_with_a_places_entry_is_located_even_when_empty() -> None:
    entry: dict[str, Any] = {**WRITTEN, "places": [[]]}

    (located,) = load_questions({"questions": [entry]}, DEMO)
    (not_yet,) = load_questions({"questions": [WRITTEN]}, DEMO)

    assert (located.located, not_yet.located) == (True, False)
