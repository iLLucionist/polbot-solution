import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.integration.conftest import run_with_clients

from polbot.azure_clients import AzureClients
from polbot.conversation.session import Turn
from polbot.generation.model_adapter import ResponsesGenerator
from polbot.generation.rewrite import REWRITE_FORMAT, Rewrite, rewrite_question
from polbot.generation.rewrite_prompt import build_rewrite_prompt
from polbot.retrieval.retriever import Hit
from polbot.retrieval.search_retriever import SearchRetriever, question_embedder
from polbot.retrieval.selection import select_hits
from polbot.settings import Settings

pytestmark = pytest.mark.integration

DEMO_QUESTIONS = Path("evals/quality/demo_questions.yaml")
RUNS = Path(".local/rewrite-runs")
CALLS_PER_PAIR = 5
ENTITLEMENTS = ("all-employees",)


def read_pairs(pair_list: str) -> list[dict[str, Any]]:
    return yaml.safe_load(DEMO_QUESTIONS.read_text(encoding="utf-8"))[pair_list]


def session_turns(pair: dict[str, Any]) -> tuple[Turn, ...]:
    earlier = tuple(
        Turn(turn["question"], turn["answer"]) for turn in pair.get("earlier_turns", [])
    )
    return (*earlier, Turn(pair["first_question"], pair["first_answer"]))


def section_rank(hits: tuple[Hit, ...], pair: dict[str, Any]) -> int | None:
    expected = [(section["source_id"], section["section"]) for section in pair["expected_sections"]]
    ranks = [
        rank
        for rank, hit in enumerate(hits, start=1)
        if any(
            hit.chunk.source_id == source and (hit.chunk.section or "").startswith(title)
            for source, title in expected
        )
    ]
    return ranks[0] if ranks else None


def call_record(
    pair: dict[str, Any], call: int, rewrite: Rewrite, ms: int, rank: int | None
) -> dict[str, Any]:
    tokens = rewrite.end.tokens
    output = rewrite.output
    return {
        "pair": pair["id"],
        "call": call,
        "question": pair["question"],
        "standalone_question": pair["standalone_question"],
        "rewritten_question": rewrite.question,
        "refers_to_conversation": output.refers_to_conversation if output else None,
        "subject": output.subject if output else None,
        "user_facts": list(output.user_facts) if output else None,
        "attempts": rewrite.attempts,
        "expected_section_rank": rank,
        "duration_ms": ms,
        "tokens": tokens.model_dump() if tokens else None,
        "status": rewrite.end.status,
    }


def measure(settings: Settings, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    async def use(clients: AzureClients) -> dict[str, Any]:
        generator = ResponsesGenerator(
            clients.model,
            settings.rewrite_deployment,
            settings.max_output_tokens,
            settings.rewrite_reasoning_effort,
            REWRITE_FORMAT,
        )
        embed = question_embedder(
            clients.model, settings.embedding_deployment_name, settings.embedding_dimensions
        )
        retriever = SearchRetriever(clients.search, embed, settings.search_candidates)

        # Where among the selected hits for a question the first expected section is.
        async def rank_of(question: str, pair: dict[str, Any]) -> int | None:
            if not question:
                return None
            candidates = await retriever.search(question, ENTITLEMENTS)
            hits = select_hits(candidates, settings.top_k, settings.max_chunks_per_source)
            return section_rank(hits, pair)

        # Per pair: the two baselines once, then the rewrite call five times, each searched.
        calls: list[dict[str, Any]] = []
        baselines: dict[str, dict[str, int | None]] = {}
        for pair in pairs:
            baselines[pair["id"]] = {
                "as_asked": await rank_of(pair["question"], pair),
                "as_written_down": await rank_of(pair["standalone_question"], pair),
            }
            prompt = build_rewrite_prompt(
                settings.rewrite_prompt, session_turns(pair), pair["question"]
            )
            for call in range(1, CALLS_PER_PAIR + 1):
                started = time.perf_counter()
                rewrite = await rewrite_question(generator, prompt, pair["question"])
                ms = round((time.perf_counter() - started) * 1000)
                rank = await rank_of(rewrite.question, pair)
                calls.append(call_record(pair, call, rewrite, ms, rank))
        return {"baselines": baselines, "calls": calls}

    return run_with_clients(settings, use)


def write_run(settings: Settings, pair_list: str, result: dict[str, Any]) -> Path:
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
    run = {
        "pair_list": pair_list,
        "deployment": settings.rewrite_deployment,
        "reasoning_effort": settings.rewrite_reasoning_effort,
        "max_output_tokens": settings.max_output_tokens,
        **result,
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{started}-{pair_list}.json"
    path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


@pytest.mark.parametrize("pair_list", ["follow_up_pairs", "test_pairs"])
def test_rewrite_call_completes_five_times_for_every_pair(
    settings: Settings, pair_list: str
) -> None:
    pairs = read_pairs(pair_list)

    result = measure(settings, pairs)
    write_run(settings, pair_list, result)

    assert len(result["calls"]) == CALLS_PER_PAIR * len(pairs)
    assert all(record["status"] == "completed" for record in result["calls"])
