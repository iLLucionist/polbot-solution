"""The questions of the benchmark, joined from its own file and the demo questions (design §14).

`benchmark_questions.yaml` names every question once. A demo question or a pair keeps its
text, outcomes and key points in `demo_questions.yaml` and gets only its part, its expected
sections and its places here; every other question is written out in full. Pure: both
files come in parsed.
"""

from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Part = Literal["development", "test"]
Origin = Literal["demo", "pair", "unit_c", "with_corpus", "without_corpus", "team"]
PAIR_LISTS = ("follow_up_pairs", "test_pairs", "check_pairs")


class Place(BaseModel):
    """A place in the source text that carries a key point: its document and a quote."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    quote: str


class KeyPoint(BaseModel):
    """What a right answer contains, with every place that carries it; none before go 1."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    places: tuple[Place, ...]


class ExpectedSection(BaseModel):
    """A section the answer comes from: its document and the start of its heading (unit C)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    section: str


class EarlierTurn(BaseModel):
    """A turn before the question: the question as asked and the answer the user saw."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str
    answer: str | None


class BenchmarkQuestion(BaseModel):
    """One question of the benchmark, ready to search, answer and count.

    `search_question` is the question written out in full; for a follow-up it is what the
    rewrite step should return, so the search does not depend on the rewrite. `turns` are
    the turns before `question`, oldest first; empty for a first question. `located` says
    whether the places were looked for, also when none was found.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    part: Part
    origin: Origin
    kind: str
    question: str
    search_question: str
    turns: tuple[EarlierTurn, ...]
    expected_outcomes: tuple[str, ...]
    key_points: tuple[KeyPoint, ...]
    not_in_answer: tuple[str, ...]
    expected_sections: tuple[ExpectedSection, ...]
    located: bool


def load_questions(
    benchmark: Mapping[str, Any], demo: Mapping[str, Any]
) -> tuple[BenchmarkQuestion, ...]:
    """Return the questions of the benchmark file in its order, joined with the demo file.

    Raises:
        ValueError: When an entry names a demo question or pair that does not exist, an ID
            comes twice, or the places do not give one list per key point.
    """
    # The demo questions and pairs by their benchmark ID.
    demo_entries: dict[str, tuple[Origin, Mapping[str, Any]]] = {
        f"D{item['number']}": ("demo", item) for item in demo["questions"]
    }
    for name in PAIR_LISTS:
        demo_entries.update({pair["id"]: ("pair", pair) for pair in demo[name]})

    # Every entry once, joined with its demo entry where it names one.
    questions: list[BenchmarkQuestion] = []
    for entry in benchmark["questions"]:
        if entry["id"] in (question.id for question in questions):
            raise ValueError(f"question {entry['id']} comes twice")
        questions.append(question_of(entry, demo_entries))
    return tuple(questions)


def question_of(
    entry: Mapping[str, Any], demo_entries: Mapping[str, tuple[Origin, Mapping[str, Any]]]
) -> BenchmarkQuestion:
    """Return one question: the entry itself, or the entry on top of the demo entry it names.

    Raises:
        ValueError: When the demo entry does not exist or the places do not fit.
    """
    # Text, outcomes and key points come from the demo file when the entry says so.
    source: Mapping[str, Any] = entry
    if "from" not in entry:
        origin: Origin = entry["origin"]
    else:
        if entry["id"] not in demo_entries:
            raise ValueError(f"question {entry['id']} is not in the demo questions")
        origin, source = demo_entries[entry["id"]]

    # The key points with their places, then the question as the benchmark uses it.
    key_points = key_points_of(entry, source)
    return BenchmarkQuestion(
        id=entry["id"],
        part=entry["part"],
        origin=origin,
        kind=source["kind"],
        question=source["question"],
        search_question=source.get("standalone_question", source["question"]),
        turns=turns_of(source),
        expected_outcomes=tuple(source["expected_outcomes"]),
        key_points=key_points,
        not_in_answer=tuple(source.get("not_in_answer", [])),
        expected_sections=sections_of(entry, source),
        located="places" in entry,
    )


def key_points_of(entry: Mapping[str, Any], source: Mapping[str, Any]) -> tuple[KeyPoint, ...]:
    """Return the key points of the source with the places of the entry, one list per key point.

    A question that must get no answer has no place in the corpus: its key point ("De
    melding dat de documenten hier geen antwoord op geven") is the outcome, which code
    counts, so it has no key points to cover. Neither has a key point the entry names in
    `skip_key_points` (numbers from 1): one about how the answer behaves rather than what
    it says, such as "met een bronvermelding", which code counts too. Without places the
    key points are not located yet.

    Raises:
        ValueError: When the places do not give one list per key point.
    """
    unanswerable = list(source["expected_outcomes"]) == ["insufficient_information"]
    skipped = set(entry.get("skip_key_points", []))
    all_texts = () if unanswerable else tuple(source.get("key_points", []))
    texts = tuple(text for n, text in enumerate(all_texts, start=1) if n not in skipped)
    places = entry.get("places", [[] for _ in texts])
    if len(places) != len(texts):
        raise ValueError(
            f"question {entry['id']}: {len(places)} lists of places, {len(texts)} key points"
        )
    return tuple(
        KeyPoint(text=text, places=tuple(Place(**place) for place in found))
        for text, found in zip(texts, places, strict=True)
    )


def turns_of(source: Mapping[str, Any]) -> tuple[EarlierTurn, ...]:
    """Return the turns before the question: the earlier turns, then the first question."""
    if "first_question" not in source:
        return ()
    earlier = tuple(EarlierTurn(**turn) for turn in source.get("earlier_turns", []))
    first = EarlierTurn(question=source["first_question"], answer=source["first_answer"])
    return (*earlier, first)


def sections_of(entry: Mapping[str, Any], source: Mapping[str, Any]) -> tuple[ExpectedSection, ...]:
    """Return the expected sections: those of the entry, else those of its demo entry."""
    found = entry.get("expected_sections", source.get("expected_sections", []))
    return tuple(
        ExpectedSection(source_id=item["source_id"], section=item["section"]) for item in found
    )
