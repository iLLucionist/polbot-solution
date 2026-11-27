from pathlib import Path

import pytest

from polbot_corpus.discover import CorpusError, load_documents


def write_document(root: Path, sidecar: str) -> None:
    folder = root / "verzuim"
    folder.mkdir(parents=True)
    (folder / "verzuimbeleid.md").write_text("# Verzuim\n\nMeld je ziek.\n", encoding="utf-8")
    (folder / "verzuimbeleid.yml").write_text(sidecar, encoding="utf-8")


def test_validate_rejects_access_other_than_all_employees(tmp_path: Path) -> None:
    write_document(tmp_path, "id: verzuimbeleid\ntitle: Verzuimbeleid\naccess: [hr]\n")

    with pytest.raises(CorpusError) as raised:
        load_documents(tmp_path, authorization_mode="static")

    assert raised.value.problems == [
        "verzuim/verzuimbeleid.yml: access must be all-employees while authorizationMode is static"
    ]


def test_validate_accepts_a_document_without_access(tmp_path: Path) -> None:
    write_document(tmp_path, "id: verzuimbeleid\ntitle: Verzuimbeleid\n")

    documents = load_documents(tmp_path, authorization_mode="static")

    assert [document.source_file for document in documents] == ["verzuim/verzuimbeleid.md"]
