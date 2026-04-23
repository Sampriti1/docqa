import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime
from bson import ObjectId

pytestmark = pytest.mark.asyncio


def _ready_doc(user_id):
    oid = ObjectId()
    return {
        "_id": oid,
        "filename": "knowledge.pdf",
        "file_type": "pdf",
        "file_path": f"/tmp/{oid}.pdf",
        "status": "ready",
        "size_bytes": 2048,
        "user_id": user_id,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "chunk_count": 5,
        "summary": "A summary",
        "transcript": None,
        "annotated_transcript": None,
        "topics": None,
        "duration_seconds": None,
        "page_count": 2,
        "key_topics": [],
    }


MOCK_CHUNKS = [
    {
        "text": "The capital of France is Paris.",
        "chunk_index": 0,
        "score": 0.95,
        "doc_id": "doc123",
        "timestamp_seconds": None,
        "timestamp_formatted": None,
    }
]


# ── Standard chat ─────────────────────────────────────────────────────────────

async def test_chat_returns_answer(auth_client, mock_db):
    client, user = auth_client
    doc = _ready_doc(user["id"])
    await mock_db.documents.insert_one(doc)
    doc_id = str(doc["_id"])

    with patch("app.api.chat.ai_service.search", AsyncMock(return_value=MOCK_CHUNKS)), \
         patch("app.api.chat.ai_service.answer", AsyncMock(return_value="Paris is the capital.")):
        resp = await client.post("/api/v1/chat/", json={
            "question": "What is the capital of France?",
            "document_ids": [doc_id],
        })
    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "Paris is the capital."
    assert "session_id" in data
    assert len(data["sources"]) == 1


async def test_chat_requires_auth(client):
    resp = await client.post("/api/v1/chat/", json={"question": "hi"})
    assert resp.status_code == 403


async def test_chat_no_chunks_found(auth_client):
    client, _ = auth_client
    with patch("app.api.chat.ai_service.search", AsyncMock(return_value=[])):
        resp = await client.post("/api/v1/chat/", json={"question": "random question"})
    assert resp.status_code == 404


async def test_chat_uses_session_id(auth_client, mock_db):
    client, user = auth_client
    session_id = "test-session-001"

    with patch("app.api.chat.ai_service.search", AsyncMock(return_value=MOCK_CHUNKS)), \
         patch("app.api.chat.ai_service.answer", AsyncMock(return_value="Answer")):
        resp = await client.post("/api/v1/chat/", json={
            "question": "Question?",
            "session_id": session_id,
        })
    assert resp.status_code == 200
    assert resp.json()["session_id"] == session_id


async def test_chat_caches_response(auth_client, mock_db):
    client, user = auth_client

    with patch("app.api.chat.ai_service.search", AsyncMock(return_value=MOCK_CHUNKS)) as mock_search, \
         patch("app.api.chat.ai_service.answer", AsyncMock(return_value="Cached answer")) as mock_answer:
        # First call
        await client.post("/api/v1/chat/", json={"question": "Cacheable question?"})
        # Second call — should hit cache, not call AI again
        await client.post("/api/v1/chat/", json={"question": "Cacheable question?"})

    # Answer should only have been called once
    assert mock_answer.call_count == 1


async def test_chat_empty_question(auth_client):
    client, _ = auth_client
    resp = await client.post("/api/v1/chat/", json={"question": ""})
    assert resp.status_code == 422


async def test_chat_question_too_long(auth_client):
    client, _ = auth_client
    resp = await client.post("/api/v1/chat/", json={"question": "x" * 2001})
    assert resp.status_code == 422


async def test_chat_invalid_doc_id(auth_client):
    client, _ = auth_client
    with patch("app.api.chat.document_service.get_document", AsyncMock(return_value=None)):
        resp = await client.post("/api/v1/chat/", json={
            "question": "Question?",
            "document_ids": [str(ObjectId())],
        })
    assert resp.status_code == 404


async def test_chat_processing_doc(auth_client, mock_db):
    client, user = auth_client
    doc = _ready_doc(user["id"])
    doc["status"] = "processing"
    await mock_db.documents.insert_one(doc)

    with patch("app.api.chat.document_service.get_document") as mock_get:
        from app.models.schemas import DocumentDetail
        mock_doc = MagicMock()
        mock_doc.status = "processing"
        mock_get.return_value = mock_doc
        resp = await client.post("/api/v1/chat/", json={
            "question": "Question?",
            "document_ids": [str(doc["_id"])],
        })
    assert resp.status_code == 425


# ── Sessions ──────────────────────────────────────────────────────────────────

async def test_list_sessions_empty(auth_client):
    client, _ = auth_client
    resp = await client.get("/api/v1/chat/sessions")
    assert resp.status_code == 200
    assert resp.json()["sessions"] == []


async def test_list_sessions_after_chat(auth_client, mock_db):
    client, user = auth_client

    with patch("app.api.chat.ai_service.search", AsyncMock(return_value=MOCK_CHUNKS)), \
         patch("app.api.chat.ai_service.answer", AsyncMock(return_value="Answer")):
        await client.post("/api/v1/chat/", json={
            "question": "Hello?",
            "session_id": "sess-001",
        })

    resp = await client.get("/api/v1/chat/sessions")
    assert resp.status_code == 200
    sessions = resp.json()["sessions"]
    assert any(s["session_id"] == "sess-001" for s in sessions)


async def test_delete_session(auth_client, mock_db):
    client, user = auth_client
    await mock_db.sessions.insert_one({
        "_id": "del-session",
        "user_id": user["id"],
        "history": [],
    })
    resp = await client.delete("/api/v1/chat/sessions/del-session")
    assert resp.status_code == 204


async def test_delete_nonexistent_session(auth_client):
    client, _ = auth_client
    resp = await client.delete("/api/v1/chat/sessions/nonexistent")
    assert resp.status_code == 404


# ── Cache service ─────────────────────────────────────────────────────────────

async def test_cache_set_get(mock_redis):
    from app.services.cache_service import CacheService
    cache = CacheService(mock_redis)
    await cache.set("testkey", {"data": 123})
    result = await cache.get("testkey")
    assert result == {"data": 123}


async def test_cache_miss(mock_redis):
    from app.services.cache_service import CacheService
    cache = CacheService(mock_redis)
    result = await cache.get("nonexistent")
    assert result is None


async def test_cache_delete(mock_redis):
    from app.services.cache_service import CacheService
    cache = CacheService(mock_redis)
    await cache.set("todel", "value")
    await cache.delete("todel")
    assert await cache.get("todel") is None


async def test_rate_limit_allows_first(mock_redis):
    from app.services.cache_service import CacheService
    cache = CacheService(mock_redis)
    allowed, remaining = await cache.check_rate_limit("user-rl-test")
    assert allowed is True
    assert remaining >= 0


async def test_rate_limit_blocks_after_max(mock_redis, monkeypatch):
    from app.services import cache_service
    from app.core.config import settings
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS", 2)
    from app.services.cache_service import CacheService
    cache = CacheService(mock_redis)
    await cache.check_rate_limit("flood-user")
    await cache.check_rate_limit("flood-user")
    allowed, _ = await cache.check_rate_limit("flood-user")
    assert allowed is False
