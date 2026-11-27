"""The sidecar of a source document (design §13.4)."""

from pydantic import BaseModel, ConfigDict, Field


class Sidecar(BaseModel):
    """Metadata of one source document, read from its `<name>.yml`.

    Mirrors `schemas/document-metadata.schema.json` in the corpus repository.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The id becomes part of the Search document key, which may not start with an underscore.
    id: str = Field(pattern=r"^[A-Za-z0-9-][A-Za-z0-9_-]*$")
    title: str = Field(min_length=1)
    source_url: str | None = Field(default=None, pattern=r"^https?://\S+$")
    access: tuple[str, ...] | None = None
