from pathlib import Path
from typing import Any

import pytest
import yaml

from polbot_eval.benchmark.settings import benchmark_settings

SETTINGS_FILE = Path("evals/quality/benchmark.yaml")


def settings_data(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "search_ways": {"hybrid": {"kind": "hybrid", "candidates": 30}},
        "selections": {
            "hybrid-8-3": {"search_way": "hybrid", "top_k": 8, "max_chunks_per_source": 3}
        },
        "baseline": "hybrid-8-3",
        "rounds": 3,
        "variants": [
            {"name": "hybrid-8-3", "context": "hybrid-8-3"},
            {"name": "hybrid-8-3-low", "context": "hybrid-8-3", "reasoning_effort": "low"},
            {"name": "corpus", "context": "corpus"},
        ],
        "places": {"reasoning_effort": "medium", "max_output_tokens": 12000},
        "judge": {"reasoning_effort": "low", "max_output_tokens": 3000},
        "label_count": 60,
        "seed": 2026,
        "permutation_rounds": 10000,
    }
    return {**data, **changes}


def test_a_variant_without_reasoning_follows_the_app() -> None:
    settings = benchmark_settings(settings_data())

    assert [v.reasoning_effort for v in settings.variants] == [None, "low", None]


def test_a_selection_of_an_unknown_search_way_is_refused() -> None:
    selections = {
        "semantic-12-5": {"search_way": "semantic", "top_k": 12, "max_chunks_per_source": 5}
    }

    with pytest.raises(ValueError, match="unknown search way"):
        benchmark_settings(settings_data(selections=selections, baseline="semantic-12-5"))


def test_a_baseline_that_is_no_selection_is_refused() -> None:
    with pytest.raises(ValueError, match="no selection"):
        benchmark_settings(settings_data(baseline="corpus"))


def test_a_variant_of_an_unknown_context_is_refused() -> None:
    variants = [{"name": "hybrid-16-16", "context": "hybrid-16-16"}]

    with pytest.raises(ValueError, match="unknown context"):
        benchmark_settings(settings_data(variants=variants))


def test_a_variant_name_used_twice_is_refused() -> None:
    variants = [{"name": "corpus", "context": "corpus"}, {"name": "corpus", "context": "places"}]

    with pytest.raises(ValueError, match="used twice"):
        benchmark_settings(settings_data(variants=variants))


def test_an_unknown_setting_is_refused() -> None:
    with pytest.raises(ValueError):
        benchmark_settings(settings_data(top_k=8))


def test_the_settings_file_holds_the_baselines_and_the_ceilings_of_the_design() -> None:
    settings = benchmark_settings(yaml.safe_load(SETTINGS_FILE.read_text(encoding="utf-8")))

    contexts = {v.context for v in settings.variants}
    assert {
        "hybrid-8-3",
        "hybrid-12-5",
        "hybrid-16-16",
        "semantic-12-5",
        "corpus",
        "places",
    } <= contexts
