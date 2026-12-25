"""BM25 keyword search and rank fusion, used only for comparing with vector search"""
import re

from langchain_core.documents import Document
from rank_bm25 import BM25Plus

STOP_WORDS = set(
    "a an and are as at be by can do does for from how i if in is it me my of on or "
    "the there this to under was what when which will with you your".split()
)


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP_WORDS]


def keyword_ranking(question: str, chunks: dict[str, Document], limit: int = 10) -> list[str]:
    question_words = words(question)
    chunk_words = {chunk_id: words(chunk.page_content) for chunk_id, chunk in chunks.items()}
    # skip chunks that have no word in common with the question
    matching = {i for i, w in chunk_words.items() if set(w) & set(question_words)}
    if not matching:
        return []
    scores = dict(zip(chunk_words, BM25Plus(list(chunk_words.values())).get_scores(question_words)))
    return sorted(matching, key=lambda i: scores[i], reverse=True)[:limit]


def merge_rankings(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal rank fusion, score = sum of 1 / (k + rank) over the lists.

    The rank is used because BM25 scores and vector distances are on different
    scales and cannot be added directly.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)
