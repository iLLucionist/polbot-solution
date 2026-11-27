"""Find the documents: pair source files with sidecars and validate them (design §13.2, §2.3)."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath

import yaml
from pydantic import ValidationError

from polbot_contracts.chunk import ALL_EMPLOYEES
from polbot_contracts.sidecar import Sidecar

SOURCE_SUFFIXES = (".pdf", ".docx", ".md")
SIDECAR_SUFFIX = ".yml"


@dataclass(frozen=True)
class FilePair:
    """A source file and its sidecar, as paths relative to `documents/`."""

    source: PurePath
    sidecar: PurePath


def list_files(root: Path) -> list[PurePath]:
    """Return every file under `root` relative to it, hidden files such as .DS_Store left out."""
    return sorted(
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_file() and not path.name.startswith(".")
    )


def pair_files(paths: Sequence[PurePath]) -> tuple[list[FilePair], list[str]]:
    """Pair each source file with the sidecar of the same name in the same folder.

    Returns:
        The pairs, and one problem per file that has no partner or an unsupported type.
    """
    supported = (*SOURCE_SUFFIXES, SIDECAR_SUFFIX)
    problems = [f"{path}: unsupported file type" for path in paths if path.suffix not in supported]
    stems = sorted({path.with_suffix("") for path in paths if path.suffix in supported})

    # One source file and one sidecar per name; anything else is a problem.
    pairs: list[FilePair] = []
    for stem in stems:
        sources = [p for p in paths if p.with_suffix("") == stem and p.suffix in SOURCE_SUFFIXES]
        sidecar = stem.with_suffix(SIDECAR_SUFFIX)
        if not sources:
            problems.append(f"{sidecar}: no source file next to the sidecar")
        elif len(sources) > 1:
            problems.append(f"{stem}: more than one source file for one sidecar")
        elif sidecar not in paths:
            problems.append(f"{sources[0]}: no sidecar {sidecar.name}")
        else:
            pairs.append(FilePair(sources[0], sidecar))
    return pairs, problems


class CorpusError(Exception):
    """The corpus cannot be validated or built; carries every problem found."""

    def __init__(self, problems: Sequence[str]) -> None:
        """Keep the problems, one message each."""
        super().__init__("; ".join(problems))
        self.problems = list(problems)


@dataclass(frozen=True)
class SourceDocument:
    """A valid source document: its sidecar and where its file is."""

    sidecar: Sidecar
    path: Path
    source_file: str


def check_sidecar(name: str, text: str) -> tuple[Sidecar | None, list[str]]:
    """Read one sidecar and check it against the sidecar model.

    Returns:
        The sidecar, or None with one problem per field that is wrong.
    """
    try:
        return Sidecar.model_validate(yaml.safe_load(text)), []
    except yaml.YAMLError as error:
        return None, [f"{name}: not valid YAML: {error}"]
    except ValidationError as error:
        problems = [f"{name}: {_field(e['loc'])}: {e['msg']}" for e in error.errors()]
        return None, problems


def _field(location: tuple[int | str, ...]) -> str:
    """Return the field a validation error is about, or the whole sidecar."""
    return ".".join(str(part) for part in location) or "sidecar"


def check_access(name: str, sidecar: Sidecar, authorization_mode: str) -> list[str]:
    """Return a problem if the sidecar sets an access other than all-employees in static mode.

    Until M5a the corpus holds content for all employees only (design §2.3 rule 1, §7.3).
    """
    if authorization_mode != "static" or sidecar.access is None:
        return []
    if set(sidecar.access) == {ALL_EMPLOYEES}:
        return []
    return [f"{name}: access must be {ALL_EMPLOYEES} while authorizationMode is static"]


def duplicate_ids(sidecars: Sequence[Sidecar]) -> list[str]:
    """Return one problem per id that more than one sidecar uses."""
    counts = Counter(sidecar.id for sidecar in sidecars)
    return [f"id {id_} is used by {count} sidecars" for id_, count in counts.items() if count > 1]


def load_documents(root: Path, authorization_mode: str) -> list[SourceDocument]:
    """Read and validate every document under `root`.

    Raises:
        CorpusError: with every problem found, if there is at least one.
    """
    # Pair the files, then check each sidecar on its own.
    pairs, problems = pair_files(list_files(root))
    documents: list[SourceDocument] = []
    for pair in pairs:
        sidecar, sidecar_problems = check_sidecar(
            str(pair.sidecar), (root / pair.sidecar).read_text(encoding="utf-8")
        )
        problems += sidecar_problems
        if sidecar is not None:
            problems += check_access(str(pair.sidecar), sidecar, authorization_mode)
            documents.append(SourceDocument(sidecar, root / pair.source, pair.source.as_posix()))

    # Then the checks across sidecars.
    problems += duplicate_ids([document.sidecar for document in documents])
    if not documents and not problems:
        problems.append(f"{root}: no documents found")
    if problems:
        raise CorpusError(problems)
    return documents
