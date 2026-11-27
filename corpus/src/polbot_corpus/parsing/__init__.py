"""Parsers: every file type gives the same blocks, paragraphs and tables in document order."""

from polbot_corpus.models import Block
from polbot_corpus.parsing.docx import parse_docx
from polbot_corpus.parsing.markdown import parse_markdown
from polbot_corpus.parsing.pdf import parse_pdf


def parse_document(suffix: str, data: bytes) -> list[Block]:
    """Parse the content of a source file by its suffix (.docx, .pdf or .md)."""
    if suffix == ".docx":
        return parse_docx(data)
    if suffix == ".pdf":
        return parse_pdf(data)
    return parse_markdown(data.decode("utf-8"))
