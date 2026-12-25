"""Vector search on the policy clauses using ChromaDB.

Only vector search is used. Hybrid search with BM25 gave slightly lower results on
the test questions, see evals/run.py for the comparison.
"""
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import Settings


class LocalEmbeddings(Embeddings):
    """all-MiniLM-L6-v2 on the CPU, downloads around 80 MB on the first run"""

    def __init__(self) -> None:
        self.model = ONNXMiniLM_L6_V2()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def make_embeddings(settings: Settings) -> Embeddings:
    if settings.embeddings == "gemini":
        return GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model, google_api_key=settings.gemini_api_key
        )
    return LocalEmbeddings()


def with_split_parts(results: list[Document], chunks: dict[str, Document]) -> list[Document]:
    """A clause that continues on the next page is saved as two chunks.
    If only one of them is in the results, add the other one also."""
    by_position = {chunk.metadata["position"]: chunk for chunk in chunks.values()}
    complete: list[Document] = []
    for chunk in results:
        position = chunk.metadata["position"]
        for neighbour in (by_position.get(position + step) for step in (-1, 0, 1)):
            if (
                neighbour
                and neighbour.metadata["clause"] == chunk.metadata["clause"]
                and neighbour not in complete
            ):
                complete.append(neighbour)
    return complete


class ClauseSearch:
    def __init__(self, settings: Settings, embeddings: Embeddings | None = None) -> None:
        self.store = Chroma(
            # vector size depends on the model, so use a separate collection for each
            collection_name=f"clauses-{settings.embeddings}",
            embedding_function=embeddings or make_embeddings(settings),
            persist_directory=str(settings.data_dir / "chroma"),
            collection_metadata={"hnsw:space": "cosine"},
        )

    def add(self, chunks: list[Document]) -> None:
        self.store.add_documents(chunks)

    def delete(self, document_id: str) -> None:
        self.store.delete(where={"document_id": document_id})

    def all_chunks(self, document_id: str) -> dict[str, Document]:
        found = self.store.get(where={"document_id": document_id})
        return {
            chunk_id: Document(id=chunk_id, page_content=text, metadata=metadata)
            for chunk_id, text, metadata in zip(found["ids"], found["documents"], found["metadatas"])
        }

    def ranking(self, question: str, document_id: str, limit: int) -> list[str]:
        """Returns chunk ids, closest first"""
        found = self.store.similarity_search(question, k=limit, filter={"document_id": document_id})
        return [chunk.id for chunk in found]

    def search(self, question: str, document_id: str, limit: int = 5) -> list[Document]:
        chunks = self.all_chunks(document_id)
        best = [chunks[chunk_id] for chunk_id in self.ranking(question, document_id, limit)]
        return with_split_parts(best, chunks)
