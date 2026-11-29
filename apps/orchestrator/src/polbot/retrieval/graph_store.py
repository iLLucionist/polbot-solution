"""Read the graph of a corpus build from its `graph.json` (design §13.8)."""

from pathlib import Path

from polbot_contracts.graph import Graph


def load_graph(path: Path) -> Graph:
    """Return the frozen graph the corpus tool wrote to the file.

    Raises:
        OSError: When the file cannot be read.
        pydantic.ValidationError: When the file holds no valid graph.
    """
    return Graph.model_validate_json(path.read_text(encoding="utf-8"))
