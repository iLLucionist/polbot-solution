import ast
from pathlib import Path

PACKAGE = Path("apps/orchestrator/src/polbot")
ENTRANCES = ("channels", "api")
FORBIDDEN = ("polbot.retrieval", "polbot.generation", "polbot.audit")


def imported_modules(source: str) -> set[str]:
    """Return every module a Python source imports, and every name it imports from one."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        if isinstance(node, ast.ImportFrom) and node.module:
            modules |= {node.module} | {f"{node.module}.{alias.name}" for alias in node.names}
    return modules


def test_import_reader_sees_both_forms_of_import() -> None:
    source = (
        "import polbot.audit.sink\nfrom polbot import retrieval\nfrom polbot.auth import access"
    )

    assert imported_modules(source) == {
        "polbot.audit.sink",
        "polbot",
        "polbot.retrieval",
        "polbot.auth",
        "polbot.auth.access",
    }


def test_channels_import_no_retrieval_generation_or_audit() -> None:
    files = [file for folder in ENTRANCES for file in (PACKAGE / folder).rglob("*.py")]

    offending = {
        f"{file.relative_to(PACKAGE)} imports {module}"
        for file in files
        for module in imported_modules(file.read_text(encoding="utf-8"))
        if module.startswith(FORBIDDEN)
    }

    assert len(files) > 5
    assert offending == set()
