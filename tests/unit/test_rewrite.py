import asyncio
import json

import pytest
from tests.fakes.generator import FakeGenerator, ScriptedGenerator

from polbot.generation.generator import (
    GenerationEnd,
    GenerationError,
    Prompt,
    TextDelta,
)
from polbot.generation.rewrite import (
    REWRITE_FORMAT,
    REWRITE_SCHEMA,
    Rewrite,
    RewriteFormatError,
    RewriteOutput,
    RewriteUnusableError,
    check_rewritten_question,
    chosen_question,
    is_copied,
    misses_subject,
    parse_rewrite_output,
    rewrite_question,
)
from polbot_contracts.audit_event import TokenCounts

QUESTION = "En bij deeltijd?"
PROMPT = Prompt(instructions="Herschrijf.", message=f"<question>\n{QUESTION}\n</question>")
END = GenerationEnd(
    status="completed",
    content_filter_category=None,
    tokens=TokenCounts(input_tokens=900, output_tokens=60, reasoning_tokens=30),
)


def output_json(refers: bool, question: str, facts: tuple[str, ...] = ()) -> str:
    return json.dumps(
        {
            "refers_to_conversation": refers,
            "subject": "vakantie-uren",
            "user_facts": list(facts),
            "standalone_question": question,
        }
    )


def output(refers: bool, question: str, subject: str = "vakantie-uren") -> RewriteOutput:
    return RewriteOutput(
        refers_to_conversation=refers,
        subject=subject,
        user_facts=(),
        standalone_question=question,
    )


def test_output_is_read_from_the_json_of_the_model() -> None:
    text = output_json(True, "Hoeveel vakantie-uren bij deeltijd?", ("werk 24 uur",))

    parsed = parse_rewrite_output(text)

    assert parsed.user_facts == ("werk 24 uur",)
    assert parsed.standalone_question == "Hoeveel vakantie-uren bij deeltijd?"


def test_text_that_is_no_json_raises_rewrite_format_error() -> None:
    with pytest.raises(RewriteFormatError):
        parse_rewrite_output("Hoeveel vakantie-uren bij deeltijd?")


def test_json_with_a_missing_field_raises_rewrite_format_error() -> None:
    with pytest.raises(RewriteFormatError):
        parse_rewrite_output('{"refers_to_conversation": true}')


def test_question_that_refers_back_becomes_the_standalone_question() -> None:
    question = chosen_question(QUESTION, output(True, "  Hoeveel vakantie-uren bij deeltijd?\n"))

    assert question == "Hoeveel vakantie-uren bij deeltijd?"


def test_question_that_stands_alone_comes_back_exactly_as_asked() -> None:
    asked = "Moet ik me ook ziek melden?"

    question = chosen_question(asked, output(False, "Moet ik me ziek melden?"))

    assert question == asked


def test_format_names_every_field_of_the_output_in_order_and_is_strict() -> None:
    schema = REWRITE_SCHEMA

    assert list(schema["properties"]) == list(RewriteOutput.model_fields)
    assert schema["required"] == list(RewriteOutput.model_fields)
    assert (REWRITE_FORMAT.get("strict"), schema["additionalProperties"]) == (True, False)


def test_rewrite_joins_the_streamed_json_and_chooses_the_question() -> None:
    text = output_json(True, "Hoeveel vakantie-uren bouw ik op bij deeltijd?")
    generator = FakeGenerator((TextDelta(text[:20]), TextDelta(text[20:]), END))

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert rewrite.question == "Hoeveel vakantie-uren bouw ik op bij deeltijd?"
    assert rewrite.end == END


def test_rewrite_sends_the_prompt_to_the_generator() -> None:
    generator = FakeGenerator((TextDelta(output_json(False, QUESTION)), END))

    asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert generator.prompts == [PROMPT]


def test_rewrite_that_did_not_complete_gives_no_question_and_no_output() -> None:
    filtered = GenerationEnd(
        status="content_filter_input", content_filter_category="hate", tokens=None
    )
    generator = FakeGenerator((filtered,))

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert (rewrite.question, rewrite.output, rewrite.end) == ("", None, filtered)


def test_completed_rewrite_without_json_raises_rewrite_format_error() -> None:
    generator = FakeGenerator((TextDelta("Hoeveel vakantie-uren?"), END))

    with pytest.raises(RewriteFormatError):
        asyncio.run(rewrite_question(generator, PROMPT, QUESTION))


def test_failed_rewrite_call_raises_generation_error() -> None:
    generator = FakeGenerator((TextDelta("{"), END), fails_after=1)

    with pytest.raises(GenerationError):
        asyncio.run(rewrite_question(generator, PROMPT, QUESTION))


def test_rewrite_stream_without_end_event_raises_generation_error() -> None:
    generator = FakeGenerator((TextDelta(output_json(False, QUESTION)),))

    with pytest.raises(GenerationError):
        asyncio.run(rewrite_question(generator, PROMPT, QUESTION))


def test_question_that_refers_back_but_comes_back_as_asked_is_a_copy() -> None:
    assert is_copied("En bij een vast contract?", output(True, " en bij een  vast contract? "))


def test_question_that_stands_alone_and_comes_back_as_asked_is_no_copy() -> None:
    assert not is_copied(QUESTION, output(False, QUESTION))


def test_copied_rewrite_is_made_once_more_and_the_second_answer_is_used() -> None:
    texts = (output_json(True, QUESTION), output_json(True, "Hoeveel vakantie-uren bij deeltijd?"))
    generator = ScriptedGenerator(texts, END)

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert (rewrite.question, rewrite.attempts, generator.calls) == (
        "Hoeveel vakantie-uren bij deeltijd?",
        2,
        2,
    )


def test_second_copy_is_returned_without_a_third_call() -> None:
    generator = ScriptedGenerator((output_json(True, QUESTION), output_json(True, QUESTION)), END)

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert (rewrite.question, rewrite.attempts, generator.calls) == (QUESTION, 2, 2)


def test_second_try_keeps_the_end_of_both_calls() -> None:
    generator = ScriptedGenerator((output_json(True, QUESTION), output_json(True, QUESTION)), END)

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert (rewrite.ends, rewrite.end) == ((END, END), END)


def test_rewrite_that_is_no_copy_makes_one_call() -> None:
    generator = ScriptedGenerator((output_json(True, "Hoeveel vakantie-uren bij deeltijd?"),), END)

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, QUESTION))

    assert (rewrite.attempts, generator.calls) == (1, 1)


def test_rewrite_without_the_subject_it_adds_misses_its_subject() -> None:
    rewritten = output(True, "Mag dat bij een vast contract?", "proeftijd bij een vast contract")

    assert misses_subject("En bij een vast contract?", rewritten)


def test_subject_in_a_longer_compound_counts_as_present() -> None:
    rewritten = output(
        True, "Wat betekent een sabbatical voor mijn vakantie-uren?", "sabbaticalverlof"
    )

    assert not misses_subject("En als hij de helft opneemt?", rewritten)


def test_subject_split_into_two_words_counts_as_present() -> None:
    rewritten = output(
        True, "Mag een ander me ziek melden als ik dat zelf niet kan?", "ziekmelding"
    )

    assert not misses_subject("En als ik dat zelf niet kan?", rewritten)


def test_subject_that_adds_no_word_to_the_question_cannot_be_missed() -> None:
    rewritten = output(True, "Mag dat bij een vast contract?", "vast contract")

    assert not misses_subject("En bij een vast contract?", rewritten)


def test_question_that_stands_alone_never_misses_its_subject() -> None:
    rewritten = output(False, "Hoe meld ik me ziek?", "ziekmelding")

    assert not misses_subject("Wanneer krijg ik vakantiegeld?", rewritten)


def test_rewrite_that_misses_its_subject_is_made_once_more() -> None:
    vague = json.dumps(
        {
            "refers_to_conversation": True,
            "subject": "proeftijd",
            "user_facts": [],
            "standalone_question": "Mag dat bij een vast contract?",
        }
    )
    complete = output_json(True, "Hoe lang is de proeftijd bij een vast contract?")
    generator = ScriptedGenerator((vague, complete), END)

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, "En bij een vast contract?"))

    assert (rewrite.question, rewrite.attempts) == (
        "Hoe lang is de proeftijd bij een vast contract?",
        2,
    )


def test_empty_rewritten_question_is_unusable() -> None:
    rewrite = Rewrite(question="", output=None, ends=(END,))

    with pytest.raises(RewriteUnusableError):
        check_rewritten_question(rewrite, 500)


def test_rewritten_question_longer_than_the_limit_is_unusable() -> None:
    rewrite = Rewrite(question="x" * 501, output=output(True, "x" * 501), ends=(END,))

    with pytest.raises(RewriteUnusableError):
        check_rewritten_question(rewrite, 500)


def test_rewritten_question_of_exactly_the_limit_is_usable() -> None:
    rewrite = Rewrite(question="x" * 500, output=output(True, "x" * 500), ends=(END,))

    check_rewritten_question(rewrite, 500)


def test_question_that_names_its_subject_goes_on_as_asked_though_said_to_refer_back() -> None:
    asked = "Moet ik me ook ziek melden als ik tijdens mijn sabbatical ziek word?"
    filled = output(True, f"{asked[:-1]} en deze week ziek ben geworden?", "ziekmelding sabbatical")

    question = chosen_question(asked, filled)

    assert question == asked


def test_question_that_lacks_a_word_of_the_subject_is_rewritten() -> None:
    rewritten = output(True, "Hoe lang is de proeftijd bij een vast contract?", "proeftijd")

    question = chosen_question("En bij een vast contract?", rewritten)

    assert question == "Hoe lang is de proeftijd bij een vast contract?"


def test_subject_without_a_word_to_check_leaves_the_choice_to_the_model() -> None:
    rewritten = output(True, "Geldt de cao ook voor mij als ik 32 uur werk?", "cao")

    question = chosen_question("En de cao?", rewritten)

    assert question == "Geldt de cao ook voor mij als ik 32 uur werk?"


def test_copy_of_a_question_that_names_its_subject_gets_no_second_try() -> None:
    asked = "Hoeveel vakantie-uren krijg ik bij deeltijd?"
    generator = ScriptedGenerator(
        (output_json(True, asked), output_json(True, "Iets anders?")), END
    )

    rewrite = asyncio.run(rewrite_question(generator, PROMPT, asked))

    assert (rewrite.question, rewrite.attempts, generator.calls) == (asked, 1, 1)
