import io
from pathlib import Path

from docx import Document

from polbot_corpus.models import Block
from polbot_corpus.parsing.docx import parse_docx
from polbot_corpus.parsing.markdown import parse_markdown
from polbot_corpus.parsing.pdf import parse_pdf
from polbot_corpus.parsing.table import table_lines

FIXTURE_PDF = Path(__file__).parent.parent / "fixtures" / "tables.pdf"


def docx_with_salary_table() -> bytes:
    document = Document()
    document.add_heading("Salarishuis", level=1)
    document.add_paragraph("Bedragen per maand.")
    table = document.add_table(rows=3, cols=3)
    for r, row in enumerate(
        [["Trede", "Schaal 4", "Schaal 5"], ["P1", "3.040", "3.110"], ["P2", "", "3.220"]]
    ):
        for c, text in enumerate(row):
            table.cell(r, c).text = text
    document.add_paragraph("Tekst na de tabel.")
    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()


def table_blocks(blocks: list[Block]) -> list[Block]:
    return [block for block in blocks if block.is_table]


def test_docx_table_rows_carry_column_headers() -> None:
    data = docx_with_salary_table()

    table = table_blocks(parse_docx(data))[0]

    assert table.lines == (
        "Trede: P1 · Schaal 4: 3.040 · Schaal 5: 3.110",
        "Trede: P2 · Schaal 5: 3.220",
    )


def test_docx_table_keeps_document_order() -> None:
    data = docx_with_salary_table()

    blocks = parse_docx(data)

    assert [block.lines[0][:10] for block in blocks] == ["Bedragen p", "Trede: P1 ", "Tekst na d"]
    assert all(block.section == "Salarishuis" for block in blocks)


def test_docx_cell_merged_across_columns_counts_once_per_row() -> None:
    document = Document()
    table = document.add_table(rows=2, cols=3)
    for c, text in enumerate(["Regeling", "Bedrag", "Toelichting"]):
        table.cell(0, c).text = text
    table.cell(1, 0).text = "Lease"
    table.cell(1, 1).merge(table.cell(1, 2)).text = "€ 700 per maand"
    stream = io.BytesIO()
    document.save(stream)

    table_block = table_blocks(parse_docx(stream.getvalue()))[0]

    assert table_block.lines == ("Regeling: Lease · Bedrag: € 700 per maand",)


def test_markdown_table_rows_carry_column_headers() -> None:
    lines = ["# Vergoeding", "", "Per maand:", "", "| Schaal | Bedrag |", "|---|--:|"]
    text = "\n".join([*lines, "| 10 | € 700 |", "| 12 | € 800 |"])

    blocks = parse_markdown(text)

    assert blocks[1] == Block(
        "Vergoeding", ("Schaal: 10 · Bedrag: € 700", "Schaal: 12 · Bedrag: € 800"), is_table=True
    )


def test_pdf_table_rows_carry_column_headers() -> None:
    data = FIXTURE_PDF.read_bytes()

    first_table = table_blocks(parse_pdf(data))[0]

    assert first_table.lines == (
        "Functieschaal: 1 t/m 9 · Bedrag per maand: € 350 · Categorie: Geen",
        "Functieschaal: 10 en 11 · Bedrag per maand: € 700 · Categorie: A",
    )


def test_pdf_text_and_tables_keep_page_order() -> None:
    data = FIXTURE_PDF.read_bytes()

    blocks = parse_pdf(data)

    assert [block.lines[0][:12] for block in blocks[:4]] == [
        "Vergoedingen",
        "De tabel gee",
        "Functieschaa",
        "Tekst tussen",
    ]
    assert blocks[-1].lines == ("Slottekst na de tabel.",)


def test_pdf_page_header_and_page_numbers_are_dropped() -> None:
    data = FIXTURE_PDF.read_bytes()

    lines = [line for block in parse_pdf(data) for line in block.lines]

    assert not [line for line in lines if "MKZ Vergoedingen" in line or "Pagina" in line]


def test_pdf_table_continued_on_next_page_gets_column_headers() -> None:
    data = FIXTURE_PDF.read_bytes()

    continued = [block for block in table_blocks(parse_pdf(data)) if block.page == 2][0]

    assert all(line.startswith("Trede: P") for line in continued.lines)
    assert "· Schaal 1: " in continued.lines[0] and "· Schaal 2: " in continued.lines[0]


def test_empty_cells_are_left_out() -> None:
    rows = [["Trede", "Schaal 1", "Schaal 2"], ["P0", " ", "3.000"]]

    lines = table_lines(rows)

    assert lines == ("Trede: P0 · Schaal 2: 3.000",)


def test_table_of_one_row_gives_its_values() -> None:
    rows = [["Let op", None, "geldt vanaf 2027"]]

    lines = table_lines(rows)

    assert lines == ("Let op · geldt vanaf 2027",)
