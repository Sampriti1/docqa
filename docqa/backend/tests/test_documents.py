import io
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime
from bson import ObjectId

pytestmark = pytest.mark.asyncio


def _make_doc(doc_id=None, user_id="user1", status="ready", file_type="pdf"):
    oid = ObjectId(doc_id) if doc_id else ObjectId()
    return {
        "_id": oid,
        "filename": "test.pdf",
        "file_type": file_type,
        "file_path": f"/tmp/{oid}.pdf",
        "status": status,
        "size_bytes": 1024,
        "user_id": user_id,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "chunk_count": 5,
        "summary": "A test summary.",
        "transcript": "Hello world.",
        "annotated_transcript": "[00:00:01] Hello world.",
        "topics": [{"topic": "Intro", "timestamp_formatted": "00:00:01",
                     "timestamp_seconds": 1.0, "excerpt": "Hello"}],
        "duration_seconds": 60.0,
        "page_count": 3,
        "key_topics": ["AI", "ML"],
    }


# ── Upload ────────────────────────────────────────────────────────────────────

async def test_upload_pdf(auth_client):
    client, user = auth_client
    with patch("app.api.documents.document_service.upload_and_process",
               new_callable=AsyncMock) as mock_upload:
        from datetime import datetime
        mock_upload.return_value = MagicMock(
            id="abc123", filename="report.pdf", file_type="pdf",
            status="processing", created_at=datetime.utcnow(),
            size_bytes=2048, summary=None, transcript=None,
            topics=None, chunk_count=0, duration_seconds=None,
            page_count=None, user_id=user["id"],
            model_dump=lambda: {}
        )
        resp = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("report.pdf", b"fake pdf content", "application/pdf")},
        )
    assert resp.status_code == 202


async def test_upload_requires_auth(client):
    resp = await client.post(
        "/api/v1/documents/upload",
        files={"file": ("test.pdf", b"content", "application/pdf")},
    )
    assert resp.status_code == 403


async def test_upload_invalid_type(auth_client):
    client, _ = auth_client
    with patch("app.api.documents.document_service.upload_and_process",
               side_effect=ValueError("File type .exe not supported")):
        resp = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("malware.exe", b"bad content", "application/octet-stream")},
        )
    assert resp.status_code == 400


# ── List ──────────────────────────────────────────────────────────────────────

async def test_list_documents(auth_client, mock_db):
    client, user = auth_client
    await mock_db.documents.insert_many([
        _make_doc(user_id=user["id"]) for _ in range(3)
    ])
    resp = await client.get("/api/v1/documents/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["documents"]) == 3


async def test_list_documents_empty(auth_client):
    client, _ = auth_client
    resp = await client.get("/api/v1/documents/")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


async def test_list_documents_pagination(auth_client, mock_db):
    client, user = auth_client
    await mock_db.documents.insert_many([
        _make_doc(user_id=user["id"]) for _ in range(10)
    ])
    resp = await client.get("/api/v1/documents/?page=1&limit=5")
    assert resp.status_code == 200
    assert len(resp.json()["documents"]) == 5


# ── Get single ────────────────────────────────────────────────────────────────

async def test_get_document_found(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"])
    await mock_db.documents.insert_one(doc)
    doc_id = str(doc["_id"])

    resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == doc_id


async def test_get_document_not_found(auth_client):
    client, _ = auth_client
    resp = await client.get(f"/api/v1/documents/{ObjectId()}")
    assert resp.status_code == 404


async def test_get_document_wrong_user(auth_client, mock_db):
    client, _ = auth_client
    doc = _make_doc(user_id="other_user")
    await mock_db.documents.insert_one(doc)
    resp = await client.get(f"/api/v1/documents/{doc['_id']}")
    assert resp.status_code == 404


# ── Delete ────────────────────────────────────────────────────────────────────

async def test_delete_document(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"])
    await mock_db.documents.insert_one(doc)
    doc_id = str(doc["_id"])

    with patch("app.services.document_service.shutil") as mock_shutil, \
         patch("os.path.exists", return_value=False):
        resp = await client.delete(f"/api/v1/documents/{doc_id}")
    assert resp.status_code == 204


async def test_delete_document_not_found(auth_client):
    client, _ = auth_client
    resp = await client.delete(f"/api/v1/documents/{ObjectId()}")
    assert resp.status_code == 404


# ── Summary ───────────────────────────────────────────────────────────────────

async def test_get_summary_ready(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"], status="ready")
    await mock_db.documents.insert_one(doc)
    doc_id = str(doc["_id"])

    resp = await client.get(f"/api/v1/documents/{doc_id}/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["summary"] == "A test summary."
    assert data["document_id"] == doc_id


async def test_get_summary_still_processing(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"], status="processing")
    await mock_db.documents.insert_one(doc)
    resp = await client.get(f"/api/v1/documents/{str(doc['_id'])}/summary")
    assert resp.status_code == 425


# ── Timestamps ────────────────────────────────────────────────────────────────

async def test_get_timestamps_audio(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"], status="ready", file_type="audio")
    await mock_db.documents.insert_one(doc)
    resp = await client.get(f"/api/v1/documents/{str(doc['_id'])}/timestamps")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["entries"]) == 1
    assert data["entries"][0]["topic"] == "Intro"


async def test_get_timestamps_pdf_fails(auth_client, mock_db):
    client, user = auth_client
    doc = _make_doc(user_id=user["id"], status="ready", file_type="pdf")
    await mock_db.documents.insert_one(doc)
    resp = await client.get(f"/api/v1/documents/{str(doc['_id'])}/timestamps")
    assert resp.status_code == 400
