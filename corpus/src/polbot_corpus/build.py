"""Build the corpus: parse → normalize → chunk → `corpus.jsonl` and `manifest.json` (§13.2)."""

import json
import logging
import subprocess
from collections.abc import Sequence
from pathlib import Path

from polbot_contracts.chunk import ALL_EMPLOYEES, Chunk
from polbot_corpus.chunking import ChunkText, CountTokens, chunk_blocks
from polbot_corpus.discover import CorpusError, SourceDocument, load_documents
from polbot_corpus.normalize import normalize_blocks
from polbot_corpus.parsing import parse_document
from polbot_corpus.settings import CorpusSettings

logger = logging.getLogger(__name__)


def document_chunks(
    document: SourceDocument, texts: Sequence[ChunkText], corpus_commit: str
) -> list[Chunk]:
    """Turn the chunk texts of one document into chunks with IDs `<source_id>-<number>`."""
    sidecar = document.sidecar
    return [
        Chunk(
            id=f"{sidecar.id}-{number}",
            source_id=sidecar.id,
            title=sidecar.title,
            section=text.section,
            page=text.page,
            content=text.content,
            source_url=sidecar.source_url,
            source_file=document.source_file,
            access=(ALL_EMPLOYEES,),
            corpus_commit=corpus_commit,
        )
        for number, text in enumerate(texts, start=1)
    ]


def manifest(
    corpus_commit: str,
    settings: CorpusSettings,
    documents: Sequence[SourceDocument],
    chunks: Sequence[Chunk],
) -> dict[str, object]:
    """Return what a build made: corpus commit, chunk settings and chunks per document."""
    per_document = [
        {
            "source_id": document.sidecar.id,
            "source_file": document.source_file,
            "chunks": sum(1 for chunk in chunks if chunk.source_id == document.sidecar.id),
        }
        for document in documents
    ]
    return {
        "corpus_commit": corpus_commit,
        "chunk_size_tokens": settings.chunk_size_tokens,
        "chunk_overlap_tokens": settings.chunk_overlap_tokens,
        "chunks": len(chunks),
        "documents": per_document,
    }


def read_corpus_commit(source: Path) -> str:
    """Return the commit the corpus repository is at.

    Raises:
        CorpusError: if `source` is not inside a Git repository.
    """
    result = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise CorpusError([f"{source}: no Git commit found: {result.stderr.strip()}"])
    return result.stdout.strip()


def build_corpus(
    source: Path, out: Path, settings: CorpusSettings, count_tokens: CountTokens
) -> list[Chunk]:
    """Validate, parse and chunk every document under `source` and write the result to `out`."""
    documents = load_documents(source, settings.authorization_mode)
    corpus_commit = read_corpus_commit(source)

    # Each document on its own: parse, normalize, chunk.
    chunks: list[Chunk] = []
    for document in documents:
        blocks = normalize_blocks(parse_document(document.path.suffix, document.path.read_bytes()))
        texts = chunk_blocks(
            blocks, settings.chunk_size_tokens, settings.chunk_overlap_tokens, count_tokens
        )
        chunks += document_chunks(document, texts, corpus_commit)
        logger.info("%s: %d blocks, %d chunks", document.sidecar.id, len(blocks), len(texts))

    # One JSON line per chunk, and the manifest next to it.
    out.mkdir(parents=True, exist_ok=True)
    lines = (chunk.model_dump_json() + "\n" for chunk in chunks)
    (out / "corpus.jsonl").write_text("".join(lines), encoding="utf-8")
    summary = json.dumps(
        manifest(corpus_commit, settings, documents, chunks), indent=2, ensure_ascii=False
    )
    (out / "manifest.json").write_text(summary + "\n", encoding="utf-8")
    return chunks
