from polbot_contracts.index_document import IndexDocument
from polbot_corpus.indexing import index_definition


def test_index_fields_match_the_index_document() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 3072)

    assert sorted(field.name for field in index.fields) == sorted(IndexDocument.model_fields)
