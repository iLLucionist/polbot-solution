import json
from collections.abc import AsyncGenerator, Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from fastapi import FastAPI
from tests.fakes.audit_sink import FakeAuditSink
from tests.integration.conftest import ENVIRONMENT, run_with_clients

from polbot.api.chat import create_chat_router, dev_principal
from polbot.azure_clients import AzureClients
from polbot.conversation.session import same_question
from polbot.generation.generator import GenerationEvent, Generator, Prompt, TextDelta
from polbot.generation.grounded_prompt import prompt_version
from polbot.generation.rewrite import RewriteOutput, names_its_subject
from polbot.main import build_chat_service, new_id
from polbot.settings import Settings, load_settings
from polbot_contracts.audit_event import AuditEvent

pytestmark = pytest.mark.integration

DEMO_QUESTIONS = Path("evals/quality/demo_questions.yaml")
RUNS = Path(".local/conversation-runs")
ROUNDS = 3
CLICKS = 6
# A turn whose streamed answer text was replaced by a notice has lost the line with it in
# /v1/chat (design §5.5); these turns sent no answer text, so the line must be there.
KEEPS_THE_LINE = {
    ("answered", "answered"),
    ("insufficient_information", "sentinel"),
    ("insufficient_information", "no_hits"),
}


@pytest.fixture
def conversation_settings() -> Settings:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ENVIRONMENT", ENVIRONMENT)
        patch.setenv("CONVERSATION_STATE", "memory")
        patch.setenv("HTTP_CHAT_MODE", "dev")
        patch.setenv("ALLOWED_CHANNELS", '["teams_personal","http"]')
        return load_settings(Path("config/application.yaml"), Path("prompts"), Path(".local"))


def read_list(name: str) -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))[name]


def questions_of(pair: dict[str, Any]) -> list[tuple[str, str]]:
    earlier = [("earlier", turn["question"]) for turn in pair.get("earlier_turns", [])]
    return [*earlier, ("first", pair["first_question"]), ("follow_up", pair["question"])]


class RecordingGenerator:
    """Passes on the stream of the rewrite call and keeps the text of every call."""

    def __init__(self, generator: Generator) -> None:
        self.generator = generator
        self.texts: list[str] = []

    async def stream(self, prompt: Prompt) -> AsyncGenerator[GenerationEvent]:
        pieces: list[str] = []
        async for event in self.generator.stream(prompt):
            if isinstance(event, TextDelta):
                pieces.append(event.text)
            else:
                self.texts.append("".join(pieces))
            yield event


@dataclass
class Asked:
    """Where a turn stands: its list, round, conversation and place in it."""

    list_name: str
    round: int
    conversation_id: str
    item: dict[str, Any]
    offered: list[str] = field(default_factory=list[str])


def cited_sources(body: dict[str, Any], event: AuditEvent) -> list[dict[str, Any]]:
    # The numbers of the answer are those of the fragments in the prompt, as in the audit line.
    sources = {source.number: source for source in event.sources}
    return [
        {
            "number": citation["number"],
            "source_id": sources[int(citation["number"])].source_id,
            "chunk_id": sources[int(citation["number"])].chunk_id,
            "title": citation["title"],
            "section": citation["section"],
        }
        for citation in body["citations"]
    ]


def is_expected_section(source: dict[str, Any], item: dict[str, Any]) -> bool:
    return any(
        source["source_id"] == section["source_id"]
        and (source["section"] or "").startswith(section["section"])
        for section in item["expected_sections"]
    )


def section_cited(item: dict[str, Any], sources: list[dict[str, Any]]) -> bool:
    return any(is_expected_section(source, item) for source in sources)


def rewrite_outputs(texts: list[str]) -> list[dict[str, Any] | str]:
    outputs: list[dict[str, Any] | str] = []
    for text in texts:
        try:
            outputs.append(json.loads(text))
        except json.JSONDecodeError:
            outputs.append(text)
    return outputs


def how_it_went_on(event: AuditEvent, outputs: list[dict[str, Any] | str]) -> str:
    if event.rewrite_calls is None:
        return "no_rewrite_call"
    if not same_question(event.rewritten_question, event.question):
        return "changed" if event.rewritten_question else "no_question"
    last = outputs[-1] if outputs else None
    if not isinstance(last, dict):
        return "unknown"
    if not last["refers_to_conversation"]:
        return "model"
    if names_its_subject(event.question, RewriteOutput.model_validate(last)):
        return "subject_check"
    return "copy"


def turn_record(
    asked: Asked,
    turn: tuple[int, str, str],
    response: httpx.Response,
    events: list[AuditEvent],
    texts: list[str],
) -> dict[str, Any]:
    number, role, question = turn
    record: dict[str, Any] = {
        "list": asked.list_name,
        "round": asked.round,
        "item": asked.item.get("id", asked.item.get("number")),
        "kind": asked.item["kind"],
        "turn": number,
        "role": role,
        "suggested_before": any(same_question(question, s) for s in asked.offered),
        "http_status": response.status_code,
        "audit_lines": len(events),
    }
    if response.status_code != 200 or len(events) != 1:
        return record
    body, [event] = response.json(), events
    sources, outputs = cited_sources(body, event), rewrite_outputs(texts)
    asked.offered.extend(body["follow_up_questions"])
    record |= {
        "question": event.question,
        "rewritten_question": event.rewritten_question,
        "rewrite_calls": event.rewrite_calls,
        "rewrite_outputs": outputs,
        "went_on": how_it_went_on(event, outputs),
        "rewrite_tokens": event.rewrite_tokens.model_dump() if event.rewrite_tokens else None,
        "timings": event.timings.model_dump(),
        "outcome": event.outcome,
        "outcome_reason": event.outcome_reason,
        "answer": body["answer"],
        "follow_up_questions": body["follow_up_questions"],
        "cited_sources": sources,
    }
    if role == "follow_up":
        record["expected_section_cited"] = section_cited(asked.item, sources)
    return record


@dataclass
class Chat:
    """The local /v1/chat in this process, with the audit sink and the recorded rewrite calls."""

    client: httpx.AsyncClient
    audit: FakeAuditSink
    rewriter: RecordingGenerator

    async def ask(self, asked: Asked, turn: tuple[int, str, str]) -> dict[str, Any]:
        events_before, texts_before = len(self.audit.events), len(self.rewriter.texts)
        body = {"question": turn[2], "conversation_id": asked.conversation_id}
        response = await self.client.post("/v1/chat", json=body)
        events = self.audit.events[events_before:]
        texts = self.rewriter.texts[texts_before:]
        return turn_record(asked, turn, response, events, texts)


def run_chats(settings: Settings, plan: Callable[[Chat], Awaitable[list[dict[str, Any]]]]) -> Any:
    async def use(clients: AzureClients) -> list[dict[str, Any]]:
        # The route and the wiring of the app, in this process and event loop, with a
        # recorder around the rewrite call to keep the fields the model wrote.
        audit = FakeAuditSink()
        service = build_chat_service(settings, clients, audit)
        rewriter = RecordingGenerator(service.rewriter)
        service.rewriter = rewriter
        api = FastAPI()
        api.include_router(create_chat_router(service, dev_principal(settings), new_id))

        # A turn takes longer than the default limit of five seconds.
        transport = httpx.ASGITransport(app=api)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://polbot.test", timeout=None
        ) as client:
            return await plan(Chat(client, audit, rewriter))

    return run_with_clients(settings, use)


def started_at() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")


async def ask_in_order(chat: Chat, asked: Asked, questions: list[tuple[str, str]]) -> list[Any]:
    return [
        await chat.ask(asked, (number, role, question))
        for number, (role, question) in enumerate(questions, start=1)
    ]


def pair_rounds(list_name: str, pairs: list[dict[str, Any]]) -> Callable[[Chat], Awaitable[Any]]:
    async def plan(chat: Chat) -> list[dict[str, Any]]:
        # Per round and pair one conversation: the earlier turns, the first question, the
        # follow-up.
        started = started_at()
        records: list[dict[str, Any]] = []
        for round_number in range(1, ROUNDS + 1):
            for pair in pairs:
                conversation_id = f"{started}-r{round_number}-{pair['id']}"
                asked = Asked(list_name, round_number, conversation_id, pair)
                records += await ask_in_order(chat, asked, questions_of(pair))
        return records

    return plan


def demo_rounds(questions: list[dict[str, Any]]) -> Callable[[Chat], Awaitable[Any]]:
    async def plan(chat: Chat) -> list[dict[str, Any]]:
        # Per round one conversation with every demo question in its order.
        started = started_at()
        records: list[dict[str, Any]] = []
        for round_number in range(1, ROUNDS + 1):
            offered: list[str] = []
            for question in questions:
                conversation_id = f"{started}-r{round_number}-demo"
                asked = Asked("demo_conversation", round_number, conversation_id, question, offered)
                turn = (question["number"], "demo", question["question"])
                records.append(await chat.ask(asked, turn))
        return records

    return plan


def click_round(questions: list[dict[str, Any]]) -> Callable[[Chat], Awaitable[Any]]:
    async def plan(chat: Chat) -> list[dict[str, Any]]:
        # Per demo question one conversation: the question, then its first suggested follow-up
        # question, sent as it stands, as a click on its button sends it.
        started = started_at()
        records: list[dict[str, Any]] = []
        for question in questions[:CLICKS]:
            asked = Asked("clicks", 1, f"{started}-click-{question['number']}", question)
            first = await chat.ask(asked, (1, "first", question["question"]))
            records.append(first)
            if first.get("follow_up_questions"):
                records.append(await chat.ask(asked, (2, "click", first["follow_up_questions"][0])))
        return records

    return plan


def write_run(settings: Settings, name: str, turns: list[dict[str, Any]]) -> Path:
    run = {
        "list": name,
        "chat_deployment": settings.chat_deployment_name,
        "rewrite_deployment": settings.rewrite_deployment,
        "reasoning_effort": settings.reasoning_effort,
        "rewrite_reasoning_effort": settings.rewrite_reasoning_effort,
        "grounded_prompt_version": prompt_version(settings.grounded_prompt),
        "conversation_prompt_version": prompt_version(settings.conversation_prompt),
        "rewrite_prompt_version": prompt_version(settings.rewrite_prompt),
        "question_as_read": settings.user_texts.question_as_read,
        "session_timeout_minutes": settings.session_timeout_minutes,
        "conversation_state_turns": settings.conversation_state_turns,
        "turns": turns,
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{started_at()}-{name}.json"
    path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def turns_without_the_line(settings: Settings, turns: list[dict[str, Any]]) -> list[Any]:
    changed = [
        turn
        for turn in turns
        if turn["went_on"] == "changed"
        and (turn["outcome"], turn["outcome_reason"]) in KEEPS_THE_LINE
    ]
    return [
        turn
        for turn in changed
        if not turn["answer"].startswith(
            f"{settings.user_texts.question_as_read} {turn['rewritten_question']}"
        )
    ]


def assert_turns_worked(settings: Settings, turns: list[dict[str, Any]]) -> None:
    assert all(turn["http_status"] == 200 and turn["audit_lines"] == 1 for turn in turns)
    assert not [turn for turn in turns if turn["outcome"] == "error"]
    assert not turns_without_the_line(settings, turns)


@pytest.mark.parametrize("list_name", ["follow_up_pairs", "test_pairs", "check_pairs"])
def test_pairs_run_through_the_chat_route_with_a_session(
    conversation_settings: Settings, list_name: str
) -> None:
    pairs = read_list(list_name)

    turns = run_chats(conversation_settings, pair_rounds(list_name, pairs))
    write_run(conversation_settings, list_name, turns)

    assert len(turns) == ROUNDS * sum(len(questions_of(pair)) for pair in pairs)
    assert_turns_worked(conversation_settings, turns)


def test_demo_questions_run_in_one_conversation(conversation_settings: Settings) -> None:
    questions = read_list("questions")

    turns = run_chats(conversation_settings, demo_rounds(questions))
    write_run(conversation_settings, "demo_conversation", turns)

    assert len(turns) == ROUNDS * len(questions)
    assert_turns_worked(conversation_settings, turns)


def test_clicked_suggestion_makes_no_rewrite_call(conversation_settings: Settings) -> None:
    questions = read_list("questions")

    turns = run_chats(conversation_settings, click_round(questions))
    write_run(conversation_settings, "clicks", turns)

    clicks = [turn for turn in turns if turn["role"] == "click"]
    assert clicks
    assert all(turn["rewrite_calls"] is None for turn in clicks)
    assert_turns_worked(conversation_settings, turns)
