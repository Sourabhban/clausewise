"""FastAPI routes

Run: uvicorn app.main:create_app --factory --reload
"""
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.embeddings import Embeddings
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field

from app.answer import AnswerResult, answer_question, make_model
from app.config import Settings
from app.database import Database
from app.ingest import BadPdf, make_chunks, read_pages
from app.search import ClauseSearch


class DocumentInfo(BaseModel):
    id: str
    filename: str
    pages: int
    clauses: int


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


def create_app(
    settings: Settings | None = None,
    embeddings: Embeddings | None = None,
    model: Runnable | None = None,
) -> FastAPI:
    """embeddings and model are passed only in the tests"""
    settings = settings or Settings()
    uploads = settings.data_dir / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)

    database = Database(settings.data_dir / "app.db")
    search = ClauseSearch(settings, embeddings)
    model = model or make_model(settings)

    def pdf_path(document_id: str) -> Path:
        return uploads / f"{document_id}.pdf"

    def add_document(document_id: str, filename: str, content: bytes) -> dict:
        pages = read_pages(content, settings.max_pages)
        chunks = make_chunks(pages, document_id)
        search.add(chunks)
        pdf_path(document_id).write_bytes(content)
        database.add_document(document_id, filename, len(pages), len(chunks))
        return database.get_document(document_id)

    def remove_document(document_id: str) -> None:
        search.delete(document_id)
        pdf_path(document_id).unlink(missing_ok=True)
        database.delete_document(document_id)

    def remove_expired() -> None:
        for old_id in database.expired_documents(settings.keep_uploads_hours):
            remove_document(old_id)

    def find_document(document_id: str) -> dict:
        remove_expired()
        document = database.get_document(document_id)
        if document is None:
            raise HTTPException(404, "This document was not found. Uploads are deleted after a day.")
        return document

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # add the sample policy again on every start, in case the embedding model was changed
        remove_document("sample")
        add_document("sample", settings.sample_policy.name, settings.sample_policy.read_bytes())
        yield

    app = FastAPI(title="ClauseWise", lifespan=lifespan)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "written_answers": model is not None}

    @app.get("/api/stats")
    def stats() -> list[dict]:
        return database.stats()

    # no route to list all documents, because there is no login and
    # anyone would be able to see the files uploaded by others
    @app.post("/api/documents", status_code=201)
    def upload(file: UploadFile) -> DocumentInfo:
        remove_expired()
        limit = settings.max_upload_mb * 1024 * 1024
        content = file.file.read(limit + 1)
        if len(content) > limit:
            raise HTTPException(413, f"The file is larger than {settings.max_upload_mb} MB.")
        if not content.startswith(b"%PDF"):
            raise HTTPException(415, "Only PDF files are supported.")
        try:
            return add_document(uuid.uuid4().hex, file.filename or "policy.pdf", content)
        except BadPdf as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/documents/{document_id}")
    def get_document(document_id: str) -> DocumentInfo:
        return find_document(document_id)

    @app.get("/api/documents/{document_id}/file")
    def get_file(document_id: str) -> FileResponse:
        find_document(document_id)
        return FileResponse(
            pdf_path(document_id), media_type="application/pdf", content_disposition_type="inline"
        )

    @app.delete("/api/documents/{document_id}", status_code=204)
    def delete_document(document_id: str) -> None:
        if document_id == "sample":
            raise HTTPException(403, "The sample policy can't be deleted.")
        find_document(document_id)
        remove_document(document_id)

    @app.post("/api/documents/{document_id}/ask")
    def ask(document_id: str, body: Question) -> AnswerResult:
        find_document(document_id)
        started = time.perf_counter()
        chunks = search.search(body.question, document_id)
        result = answer_question(body.question, chunks, model)
        database.log_ask(result.status, round((time.perf_counter() - started) * 1000))
        return result

    # serve the React build if it exists (used in Docker)
    if settings.frontend_dir.exists():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True))

    return app
