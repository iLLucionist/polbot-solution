from pathlib import PurePath

from polbot_contracts.sidecar import Sidecar
from polbot_corpus.discover import FilePair, check_access, check_sidecar, duplicate_ids, pair_files


def test_sidecar_with_id_and_title_is_valid() -> None:
    sidecar, problems = check_sidecar("cao/cao.yml", "id: cao\ntitle: MKZ CAO 2027–2029\n")

    assert problems == []
    assert sidecar == Sidecar(id="cao", title="MKZ CAO 2027–2029")


def test_sidecar_without_title_is_rejected() -> None:
    sidecar, problems = check_sidecar("cao/cao.yml", "id: cao\n")

    assert sidecar is None
    assert problems == ["cao/cao.yml: title: Field required"]


def test_sidecar_id_starting_with_underscore_is_rejected() -> None:
    _, problems = check_sidecar("cao/cao.yml", "id: _cao\ntitle: CAO\n")

    assert problems[0].startswith("cao/cao.yml: id: String should match pattern")


def test_sidecar_id_with_a_space_is_rejected() -> None:
    _, problems = check_sidecar("cao/cao.yml", "id: mkz cao\ntitle: CAO\n")

    assert len(problems) == 1


def test_sidecar_with_unknown_field_is_rejected() -> None:
    _, problems = check_sidecar("cao/cao.yml", "id: cao\ntitle: CAO\nowner: hr\n")

    assert problems == ["cao/cao.yml: owner: Extra inputs are not permitted"]


def test_sidecar_that_is_not_yaml_is_rejected() -> None:
    _, problems = check_sidecar("cao/cao.yml", "id: [cao\n")

    assert problems[0].startswith("cao/cao.yml: not valid YAML")


def test_access_all_employees_is_allowed_in_static_mode() -> None:
    sidecar = Sidecar(id="cao", title="CAO", access=("all-employees",))

    assert check_access("cao/cao.yml", sidecar, "static") == []


def test_duplicate_id_is_rejected() -> None:
    sidecars = [Sidecar(id="cao", title="CAO"), Sidecar(id="cao", title="CAO 2")]

    assert duplicate_ids(sidecars) == ["id cao is used by 2 sidecars"]


def test_source_file_is_paired_with_its_sidecar() -> None:
    paths = [PurePath("cao/cao.docx"), PurePath("cao/cao.yml")]

    pairs, problems = pair_files(paths)

    assert pairs == [FilePair(PurePath("cao/cao.docx"), PurePath("cao/cao.yml"))]
    assert problems == []


def test_unsupported_file_type_is_rejected() -> None:
    paths = [PurePath("cao/cao.doc"), PurePath("cao/cao.yml")]

    _, problems = pair_files(paths)

    assert problems == [
        "cao/cao.doc: unsupported file type",
        "cao/cao.yml: no source file next to the sidecar",
    ]


def test_source_file_without_sidecar_is_rejected() -> None:
    _, problems = pair_files([PurePath("cao/cao.pdf")])

    assert problems == ["cao/cao.pdf: no sidecar cao.yml"]


def test_two_source_files_for_one_sidecar_are_rejected() -> None:
    paths = [PurePath("cao/cao.pdf"), PurePath("cao/cao.docx"), PurePath("cao/cao.yml")]

    _, problems = pair_files(paths)

    assert problems == ["cao/cao: more than one source file for one sidecar"]
