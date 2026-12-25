import pytest
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.answer import ModelAnswer, answer_question, quote_is_real

CLAUSE = Document(
    page_content="3.3 Cataract Sub-limit\nCataract surgery is payable up to\nRs. 40,000 per eye.",
    metadata={"clause": "3.3", "title": "Cataract Sub-limit", "page": 3},
)


def ask(found=True, answer="Up to Rs. 40,000 per eye.", citations=()):
    reply = ModelAnswer(found=found, answer=answer, citations=list(citations))
    return answer_question("cataract limit?", [CLAUSE], RunnableLambda(lambda _: reply))


@pytest.mark.parametrize(
    "quote, expected",
    [
        ("payable up to Rs. 40,000 per eye", True),  # line break in between
        ("PAYABLE UP TO rs. 40,000", True),
        ("payable up to Rs. 90,000 per eye", False),  # wrong amount
        ("per eye", False),  # too short
        ("", False),
    ],
)
def test_quote_check(quote, expected):
    assert quote_is_real(quote, CLAUSE.page_content) is expected


def test_answer_with_a_real_quote_is_shown():
    result = ask(citations=[{"source": 1, "quote": "payable up to Rs. 40,000 per eye"}])
    assert result.status == "answered"
    assert (result.clauses[0].clause, result.clauses[0].page) == ("3.3", 3)


def test_two_quotes_from_one_clause_share_a_card():
    result = ask(citations=[{"source": 1, "quote": "Cataract surgery is payable"}, {"source": 1, "quote": "Rs. 40,000 per eye"}])
    assert [c.quotes for c in result.clauses] == [["Cataract surgery is payable", "Rs. 40,000 per eye"]]


def test_made_up_quote_is_dropped_but_the_real_one_stays():
    result = ask(citations=[{"source": 1, "quote": "no limit at all"}, {"source": 1, "quote": "Rs. 40,000 per eye"}])
    assert result.clauses[0].quotes == ["Rs. 40,000 per eye"]


def test_answer_with_a_made_up_quote_is_hidden():
    result = ask(answer="No limit at all.", citations=[{"source": 1, "quote": "there is no limit for cataract"}])
    assert result.status == "unverified"
    assert result.answer == ""


@pytest.mark.parametrize("source", [0, 2, -1])
def test_citing_a_clause_that_was_not_given_is_rejected(source):
    assert ask(citations=[{"source": source, "quote": "payable up to Rs. 40,000 per eye"}]).status == "unverified"


def test_model_can_say_it_does_not_know():
    assert ask(found=False, answer="").status == "not_found"


def test_search_results_are_shown_when_gemini_fails():
    def broken(_):
        raise RuntimeError("quota exceeded")

    result = answer_question("cataract limit?", [CLAUSE], RunnableLambda(broken))
    assert result.status == "search_only"
    assert result.clauses[0].clause == "3.3"
