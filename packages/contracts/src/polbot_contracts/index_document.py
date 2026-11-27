"""The index document: one chunk with its vector, as the Search index holds it (design §13.4)."""

from polbot_contracts.chunk import Chunk


class IndexDocument(Chunk):
    """One document of the Search index: the fields of a chunk and the vector of its content.

    The index definition of the corpus tool has one field per attribute here, and the
    orchestrator reads these names back from Search.
    """

    content_vector: tuple[float, ...]
