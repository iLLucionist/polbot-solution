import json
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
from polbot.generation.grounded_prompt import prompt_version
from polbot.main import build_chat_service, new_id
from polbot.settings import Settings, load_settings
from polbot_contracts.audit_event import AuditEvent

pytestmark = pytest.mark.integration

DEMO_QUESTIONS = Path("evals/quality/demo_questions.yaml")
RUNS = Path(".local/conversation-runs")


@pytest.fixture
def conversation_settings() -> Settings:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ENVIRONMENT", ENVIRONMENT)
        patch.setenv("CONVERSATION_STATE", "memory")
        patch.setenv("HTTP_CHAT_MODE", "dev")
        patch.setenv("ALLOWED_CHANNELS", '["teams_personal","http"]')
        return load_settings(Path("config/application.yaml"), Path("prompts"), Path(".local"))


def read_pairs(pair_list: str) -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))[pair_list]


def questions_of(pair: dict[str, Any]) -> list[tuple[str, str]]:
    earlier = [("earlier", turn["question"]) for turn in pair.get("earlier_turns", [])]
    return [*earlier, ("first", pair["first_question"]), ("follow_up", pair["question"])]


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


def turn_record(
    pair: dict[str, Any],
    number: int,
    role: str,
    response: httpx.Response,
    events: list[AuditEvent],
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "pair": pair["id"],
        "kind": pair["kind"],
        "turn": number,
        "role": role,
        "http_status": response.status_code,
        "audit_lines": len(events),
    }
    if response.status_code != 200 or len(events) != 1:
        return record
    body, [event] = response.json(), events
    sources = cited_sources(body, event)
    record |= {
        "question": event.question,
        "rewritten_question": event.rewritten_question,
        "rewrite_calls": event.rewrite_calls,
        "rewrite_tokens": event.rewrite_tokens.model_dump() if event.rewrite_tokens else None,
        "timings": event.timings.model_dump(),
        "outcome": event.outcome,
        "outcome_reason": event.outcome_reason,
        "answer": body["answer"],
        "follow_up_questions": body["follow_up_questions"],
        "cited_sources": sources,
    }
    if role == "follow_up":
        expected = {source["source_id"] for source in pair["expected_sources"]}
        record["expected_outcome"] = event.outcome in pair["expected_outcomes"]
        record["expected_source_cited"] = any(s["source_id"] in expected for s in sources)
    return record


def run_pairs(settings: Settings, pairs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    async def use(clients: AzureClients) -> list[dict[str, Any]]:
        # The route and the wiring of the app, in this process and event loop.
        audit = FakeAuditSink()
        api = FastAPI()
        service = build_chat_service(settings, clients, audit)
        api.include_router(create_chat_router(service, dev_principal(settings), new_id))

        # Per pair one conversation: the earlier turns, the first question, the follow-up.
        # A turn takes longer than the default limit of five seconds.
        started = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
        records: list[dict[str, Any]] = []
        transport = httpx.ASGITransport(app=api)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://polbot.test", timeout=None
        ) as client:
            for pair in pairs:
                conversation_id = f"{started}-{pair['id']}"
                for number, (role, question) in enumerate(questions_of(pair), start=1):
                    before = len(audit.events)
                    body = {"question": question, "conversation_id": conversation_id}
                    response = await client.post("/v1/chat", json=body)
                    events = audit.events[before:]
                    records.append(turn_record(pair, number, role, response, events))
        return records

    return run_with_clients(settings, use)


def write_run(settings: Settings, pair_list: str, turns: list[dict[str, Any]]) -> Path:
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
    run = {
        "pair_list": pair_list,
        "chat_deployment": settings.chat_deployment_name,
        "rewrite_deployment": settings.rewrite_deployment,
        "reasoning_effort": settings.reasoning_effort,
        "rewrite_reasoning_effort": settings.rewrite_reasoning_effort,
        "grounded_prompt_version": prompt_version(settings.grounded_prompt),
        "rewrite_prompt_version": prompt_version(settings.rewrite_prompt),
        "session_timeout_minutes": settings.session_timeout_minutes,
        "conversation_state_turns": settings.conversation_state_turns,
        "turns": turns,
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{started}-{pair_list}.json"
    path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


@pytest.mark.parametrize("pair_list", ["follow_up_pairs", "test_pairs"])
def test_pairs_run_through_the_chat_route_with_a_session(
    conversation_settings: Settings, pair_list: str
) -> None:
    pairs = read_pairs(pair_list)

    turns = run_pairs(conversation_settings, pairs)
    write_run(conversation_settings, pair_list, turns)

    assert len(turns) == sum(len(questions_of(pair)) for pair in pairs)
    assert all(turn["http_status"] == 200 and turn["audit_lines"] == 1 for turn in turns)
    assert all(turn["rewrite_calls"] for turn in turns if turn["turn"] > 1)
    assert not [turn for turn in turns if turn["outcome"] == "error"]
