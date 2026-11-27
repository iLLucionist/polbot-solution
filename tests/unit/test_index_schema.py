from azure.search.documents.indexes.models import SearchField, SearchIndex

from polbot_corpus.indexing import index_definition


def field(index: SearchIndex, name: str) -> SearchField:
    return next(field for field in index.fields if field.name == name)


def test_index_has_the_fields_of_design_13_4() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 3072)

    assert [field.name for field in index.fields] == [
        "id",
        "source_id",
        "title",
        "section",
        "page",
        "content",
        "content_vector",
        "source_url",
        "source_file",
        "access",
        "corpus_commit",
    ]


def test_index_takes_its_name_from_the_argument() -> None:
    index = index_definition("made-up-index", "nl.microsoft", 3072)

    assert index.name == "made-up-index"


def test_id_is_the_key() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 3072)

    assert [field.name for field in index.fields if field.key] == ["id"]


def test_content_and_title_use_the_configured_analyzer() -> None:
    index = index_definition("polbot-corpus", "nl.lucene", 3072)

    searchable = {field.name: field.analyzer_name for field in index.fields if field.searchable}
    assert searchable == {"title": "nl.lucene", "content": "nl.lucene", "content_vector": None}


def test_vector_dimensions_come_from_config() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 1536)

    vector = field(index, "content_vector")
    assert vector.type == "Collection(Edm.Single)"
    assert vector.vector_search_dimensions == 1536


def test_vector_field_uses_the_one_vector_profile() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 3072)

    assert index.vector_search is not None
    profiles = index.vector_search.profiles or []
    assert [profile.name for profile in profiles] == [
        field(index, "content_vector").vector_search_profile_name
    ]


def test_access_is_the_only_filterable_field_and_a_string_collection() -> None:
    index = index_definition("polbot-corpus", "nl.microsoft", 3072)

    assert [field.name for field in index.fields if field.filterable] == ["access"]
    assert field(index, "access").type == "Collection(Edm.String)"
