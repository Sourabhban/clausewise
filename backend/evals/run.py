"""Runs the questions in questions.json and prints the results.

Run from the backend folder:
    python -m evals.run             # search only
    python -m evals.run --answers   # also checks the Gemini answers, needs a key
"""
import argparse
import json
import tempfile
import time
from pathlib import Path

from app.answer import answer_question, make_model
from app.config import Settings
from app.ingest import make_chunks, read_pages
from app.search import ClauseSearch
from evals.keyword import keyword_ranking, merge_rankings

QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text())
ANSWERABLE = [q for q in QUESTIONS if q["clauses"]]


def score(rankings: list[list[str]]) -> str:
    """rankings has one list of clause numbers for each question, best match first"""
    ranks = []
    for question, ranking in zip(ANSWERABLE, rankings):
        hits = [n for n, clause in enumerate(ranking, start=1) if clause in question["clauses"]]
        ranks.append(hits[0] if hits else None)
    total = len(ranks)
    top_1 = sum(r == 1 for r in ranks)
    top_5 = sum(r is not None and r <= 5 for r in ranks)
    mrr = sum(1 / r for r in ranks if r) / total
    return f"right clause first: {top_1}/{total}   in top 5: {top_5}/{total}   MRR: {mrr:.2f}"


def test_search(search: ClauseSearch) -> None:
    chunks = search.all_chunks("sample")
    vector, keyword, hybrid = [], [], []
    for q in ANSWERABLE:
        by_vector = search.ranking(q["question"], "sample", limit=10)
        by_keyword = keyword_ranking(q["question"], chunks)
        for results, ranking in (
            (vector, by_vector),
            (keyword, by_keyword),
            (hybrid, merge_rankings([by_vector, by_keyword])),
        ):
            results.append([chunks[chunk_id].metadata["clause"] for chunk_id in ranking])
        if not set(vector[-1][:5]) & set(q["clauses"]):
            print(f"  missed: {q['question']}  got {vector[-1][:5]}")
    print("Vector (used by the app)", score(vector))
    print("Keyword                 ", score(keyword))
    print("Both merged             ", score(hybrid))


def test_answers(search: ClauseSearch, settings: Settings) -> None:
    model = make_model(settings)
    if model is None:
        raise SystemExit("Set GEMINI_API_KEY in .env to test written answers.")
    correct = refused = failed = 0
    for q in QUESTIONS:
        result = answer_question(q["question"], search.search(q["question"], "sample"), model)
        if result.status == "search_only":
            failed += 1  # API error, not counted as a wrong answer
            continue
        # check the quotes also, the answer can have "10%" where the policy has "10 percent"
        shown = " ".join([result.answer, *(quote for c in result.clauses for quote in c.quotes)]).lower()
        if q["clauses"]:
            good = result.status == "answered" and q["must_contain"].lower() in shown
            correct += good
        else:
            good = result.status != "answered"
            refused += good
        if not good:
            print(f"  wrong: {q['question']}  [{result.status}] {result.answer}")
        time.sleep(6)  # free tier has a limit per minute
    print(f"Answered correctly:       {correct}/{len(ANSWERABLE)}")
    print(f"Refused when it should:   {refused}/{len(QUESTIONS) - len(ANSWERABLE)}")
    print(f"Gemini calls that failed: {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--answers", action="store_true")
    args = parser.parse_args()

    settings = Settings()
    pages = read_pages(settings.sample_policy.read_bytes(), settings.max_pages)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        settings.data_dir = Path(folder)
        clause_search = ClauseSearch(settings)
        clause_search.add(make_chunks(pages, "sample"))
        test_search(clause_search)
        if args.answers:
            test_answers(clause_search, settings)
