from pathlib import Path

from app.answer import ModelAnswer
from app.database import Database

SAMPLE = Path(__file__).resolve().parents[2] / "sample" / "sample-health-policy.pdf"


def upload(client, content=None, name="mine.pdf"):
    return client.post("/api/documents", files={"file": (name, content or SAMPLE.read_bytes(), "application/pdf")})


def test_sample_policy_is_ready_at_startup(make_client):
    body = make_client().get("/api/documents/sample").json()
    assert body["pages"] == 6
    assert body["clauses"] > 40


def test_upload_ask_and_delete(make_client):
    def reply(prompt):
        assert "cataract surgery" in prompt.to_string()
        text = prompt.to_messages()[1].content
        number = text[: text.index("3.3 Cataract Sub-limit")].count("\n\n[")
        quote = "payable up to Rs. 40,000 per eye"
        return ModelAnswer(found=True, answer="Rs. 40,000 per eye.", citations=[{"source": number, "quote": quote}])

    client = make_client(reply)
    document_id = upload(client).json()["id"]

    result = client.post(f"/api/documents/{document_id}/ask", json={"question": "cataract surgery expenses per eye"})
    assert result.json()["status"] == "answered"
    assert result.json()["clauses"][0]["clause"] == "3.3"
    assert client.get("/api/stats").json()[0]["total"] == 1

    assert client.get(f"/api/documents/{document_id}/file").content == SAMPLE.read_bytes()
    assert client.delete(f"/api/documents/{document_id}").status_code == 204
    assert client.get(f"/api/documents/{document_id}/file").status_code == 404


def test_works_without_a_gemini_key(make_client):
    client = make_client()
    assert client.get("/api/health").json()["written_answers"] is False
    result = client.post("/api/documents/sample/ask", json={"question": "ambulance"}).json()
    assert result["status"] == "search_only"
    assert result["clauses"]


def test_answers_only_use_the_chosen_document(make_client):
    client = make_client()
    mine = upload(client).json()["id"]
    client.delete(f"/api/documents/{mine}")
    assert client.post(f"/api/documents/{mine}/ask", json={"question": "ambulance"}).status_code == 404
    # sample policy has the same text and should still be there
    assert client.post("/api/documents/sample/ask", json={"question": "ambulance"}).json()["clauses"]


def test_bad_uploads_are_rejected(make_client):
    client = make_client(max_upload_mb=1)
    assert upload(client, b"hello").status_code == 415
    assert upload(client, b"%PDF-1.4 broken").status_code == 422
    assert upload(client, b"%PDF" + b"0" * 1024 * 1024).status_code == 413


def test_sample_cannot_be_deleted(make_client):
    assert make_client().delete("/api/documents/sample").status_code == 403


def test_expired_upload_is_gone_and_its_file_deleted(make_client, tmp_path):
    client = make_client()
    document_id = upload(client).json()["id"]
    with Database(tmp_path / "app.db").connect() as db:
        db.execute("UPDATE documents SET created_at = datetime('now', '-25 hours')")
    assert client.get(f"/api/documents/{document_id}").status_code == 404
    assert not (tmp_path / "uploads" / f"{document_id}.pdf").exists()
    assert client.get("/api/documents/sample").status_code == 200


def test_only_old_uploads_expire(tmp_path):
    database = Database(tmp_path / "app.db")
    for name in ("sample", "old", "new"):
        database.add_document(name, "a.pdf", 1, 1)
    with database.connect() as db:
        db.execute("UPDATE documents SET created_at = datetime('now', '-25 hours') WHERE id != 'new'")
    assert database.expired_documents(24) == ["old"]
