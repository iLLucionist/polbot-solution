"""The settings of the benchmark: how it searches, what each variant answers with (design §14).

`benchmark.yaml` holds them, so the benchmark can run again on another corpus build or
with other variants without a change of code. Pure: the file comes in parsed.
"""

from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ReasoningEffort = Literal["low", "medium", "high"]
# The two ceilings of design §14: the whole corpus, and only the chunks that hold a place.
CEILINGS = ("corpus", "places")


class SearchWay(BaseModel):
    """One way to search: hybrid search, or hybrid search with the semantic ranker."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["hybrid", "semantic"]
    candidates: int = Field(gt=0)


class Selection(BaseModel):
    """The choice from the hits of a search way, as the app makes it with `select_hits`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    search_way: str
    top_k: int = Field(gt=0)
    max_chunks_per_source: int = Field(gt=0)


class AnswerVariant(BaseModel):
    """What the answer model gets: a selection or a ceiling, and its reasoning.

    Without `reasoning_effort` the variant follows the app's config.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    context: str
    reasoning_effort: ReasoningEffort | None = None


class ModelCallSettings(BaseModel):
    """The reasoning and the output ceiling of one kind of model call of the benchmark."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reasoning_effort: ReasoningEffort
    max_output_tokens: int = Field(gt=0)


class BenchmarkSettings(BaseModel):
    """Every setting of one benchmark run, checked against each other.

    `baseline` is the selection every other one is compared with; `seed` draws the
    permutations and the sample of hand labels.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    search_ways: dict[str, SearchWay]
    selections: dict[str, Selection]
    baseline: str
    rounds: int = Field(gt=0)
    variants: tuple[AnswerVariant, ...]
    places: ModelCallSettings
    judge: ModelCallSettings
    label_count: int = Field(gt=0)
    seed: int
    permutation_rounds: int = Field(gt=0)


def benchmark_settings(data: Mapping[str, Any]) -> BenchmarkSettings:
    """Return the settings of a parsed `benchmark.yaml`, after checking what refers to what.

    Raises:
        ValueError: When a name refers to nothing, or a variant name is used twice.
    """
    settings = BenchmarkSettings.model_validate(data)

    # Every selection searches a known way, the baseline is a selection.
    for name, selection in settings.selections.items():
        if selection.search_way not in settings.search_ways:
            raise ValueError(f"selection {name}: unknown search way {selection.search_way}")
    if settings.baseline not in settings.selections:
        raise ValueError(f"baseline {settings.baseline} is no selection")

    # Every variant answers from a selection or a ceiling, under a name of its own.
    names = [variant.name for variant in settings.variants]
    if len(set(names)) != len(names):
        raise ValueError(f"a variant name is used twice: {names}")
    for variant in settings.variants:
        if variant.context not in settings.selections and variant.context not in CEILINGS:
            raise ValueError(f"variant {variant.name}: unknown context {variant.context}")
    return settings
