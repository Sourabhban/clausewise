import pytest

from app.config import Settings
from app.ingest import BadPdf, make_chunks, read_pages, remove_repeated_lines
from app.search import with_split_parts


def test_each_clause_becomes_a_chunk_with_its_page():
    pages = ["3.1 Room Rent\nUp to 1 percent per day.\n3.2 Cataract\nUp to Rs. 40,000.", "3.3 Dental\nNot covered."]
    chunks = make_chunks(pages, "doc")
    assert [(c.metadata["clause"], c.metadata["page"]) for c in chunks] == [("3.1", 1), ("3.2", 1), ("3.3", 2)]
    assert "40,000" in chunks[1].page_content


def test_clause_name_carries_over_a_page_break():
    chunks = make_chunks(["4.2 Waiting Period\nNot covered for 24 months", "unless caused by an accident."], "doc")
    assert [(c.metadata["clause"], c.metadata["page"]) for c in chunks] == [("4.2", 1), ("4.2", 2)]


def test_finding_half_a_clause_returns_all_of_it():
    chunks = make_chunks(["4.1 First Rule\nAbc.\n4.2 Waiting Period\nNot covered", "unless there was an accident."], "doc")
    result = with_split_parts([chunks[2]], {c.id: c for c in chunks})
    assert result == [chunks[1], chunks[2]]


def test_amounts_at_the_start_of_a_line_are_not_headings():
    chunks = make_chunks(["3.1 Room Rent\nThe limit is\n30 days from the start.\n2 percent of the total."], "doc")
    assert len(chunks) == 1


def test_document_without_numbered_clauses_still_works():
    chunks = make_chunks(["Some plain text. " * 300], "doc")
    assert len(chunks) > 1


def test_footers_are_removed():
    pages = [f"Clause text {word}\nMy Policy - Page {n}" for n, word in enumerate(["a", "b", "c", "d"])]
    assert remove_repeated_lines(pages) == [["Clause text a"], ["Clause text b"], ["Clause text c"], ["Clause text d"]]


def test_page_limit():
    with pytest.raises(BadPdf, match="more than 2 pages"):
        read_pages(Settings(_env_file=None).sample_policy.read_bytes(), max_pages=2)
