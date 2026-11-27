from polbot_corpus.models import Block
from polbot_corpus.normalize import normalize_blocks, strip_page_edges


def test_normalize_collapses_whitespace_and_drops_empty_blocks() -> None:
    blocks = [Block("1.1  Partijen", ("1.\tDe  werkgever\n",)), Block("1.1  Partijen", (" ",))]

    normalized = normalize_blocks(blocks)

    assert normalized == [Block("1.1 Partijen", ("1. De werkgever",))]


def test_header_and_numbered_footer_on_every_page_are_dropped() -> None:
    pages = [["MKZ CAO", "Tekst a.", "Pagina 1 van 2"], ["MKZ CAO", "Tekst b.", "Pagina 2 van 2"]]

    stripped = strip_page_edges(pages)

    assert stripped == [["Tekst a."], ["Tekst b."]]


def test_line_at_the_edge_of_one_page_only_is_kept() -> None:
    pages = [["Inleiding", "Tekst a."], ["Tekst b.", "Slot"], ["Tekst c."]]

    stripped = strip_page_edges(pages)

    assert stripped == pages


def test_table_at_the_edge_of_a_page_is_kept() -> None:
    table = [["Trede", "Schaal 1"], ["P0", "2.000"]]
    pages = [["Inleiding", table, "Pagina 1"], [table, "Tekst.", "Pagina 2"]]

    stripped = strip_page_edges(pages)

    assert stripped == [["Inleiding", table], [table, "Tekst."]]


def test_running_header_that_names_the_chapter_is_dropped() -> None:
    pages = [
        ["Hoofdstuk 1 Algemeen", "Tekst a.", "Pagina 1"],
        ["Hoofdstuk 1 Algemeen", "Tekst b.", "Pagina 2"],
        ["Hoofdstuk 2 Salaris", "Tekst c.", "Pagina 3"],
        ["Hoofdstuk 2 Salaris", "Tekst d.", "Pagina 4"],
    ]

    stripped = strip_page_edges(pages)

    assert stripped == [["Tekst a."], ["Tekst b."], ["Tekst c."], ["Tekst d."]]
