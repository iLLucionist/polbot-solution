"""The chunk: one piece of a document as the corpus tool writes it and the index holds it."""

from pydantic import BaseModel, ConfigDict

# The one content entitlement until M5a (design §2.3 rule 1, §7.3).
ALL_EMPLOYEES = "all-employees"


class Chunk(BaseModel):
    """One line of `corpus.jsonl`: the index fields of design §13.4 without the vector."""

    model_config = ConfigDict(frozen=True)

    id: str
    source_id: str
    title: str
    section: str | None
    page: int | None
    content: str
    source_url: str | None
    source_file: str
    access: tuple[str, ...]
    corpus_commit: str
