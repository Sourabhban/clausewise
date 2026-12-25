import re
import zlib

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.runnables import RunnableLambda

from app.config import Settings
from app.main import create_app


class WordCountEmbeddings(Embeddings):
    """Fake embeddings for the tests, texts with the same words get similar vectors"""

    def embed_query(self, text: str) -> list[float]:
        vector = [0.01] * 512
        for word in re.findall(r"[a-z]{4,}", text.lower()):
            vector[zlib.crc32(word.encode()) % 512] += 1
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


@pytest.fixture
def make_client(tmp_path):
    """Starts the app with a fake Gemini, reply is the function used as the model"""
    clients = []

    def make(reply=None, **changes) -> TestClient:
        settings = Settings(
            _env_file=None, gemini_api_key="", embeddings="local", data_dir=tmp_path, **changes
        )
        model = RunnableLambda(reply) if reply else None
        client = TestClient(create_app(settings, WordCountEmbeddings(), model))
        client.__enter__()  # runs the lifespan code, which loads the sample policy
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)
