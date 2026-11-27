from pathlib import Path

from polbot_contracts.sidecar import Sidecar
from polbot_corpus.build import document_chunks
from polbot_corpus.chunking import ChunkText
from polbot_corpus.discover import SourceDocument


def test_chunks_get_numbered_ids_access_source_file_and_commit() -> None:
    document = SourceDocument(
        Sidecar(id="cao", title="CAO"), Path("/x/cao/cao.docx"), "cao/cao.docx"
    )
    texts = [ChunkText("Proeftijd", None, "a"), ChunkText("Opzegging", None, "b")]

    chunks = document_chunks(document, texts, corpus_commit="e781d50")

    assert [chunk.id for chunk in chunks] == ["cao-1", "cao-2"]
    assert all(chunk.access == ("all-employees",) for chunk in chunks)
    assert all(chunk.source_file == "cao/cao.docx" for chunk in chunks)
    assert all(chunk.corpus_commit == "e781d50" for chunk in chunks)
