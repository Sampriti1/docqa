"""
conftest.py — shared pytest fixtures for all tests.

We mock:
  - MongoDB (mongomock-motor)
  - Redis (fakeredis)
  - OpenAI client (unittest.mock)
  - File system operations
"""
import asyncio
import os
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

# Set test env BEFORE importing the app
os.environ["OPENAI_API_KEY"] = "sk-test-key"
os.environ["MONGODB_URL"] = "mongodb://testhost:27017"
os.environ["REDIS_URL"] = "redis://testhost:6379"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ── MongoDB mock ──────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(autouse=True)
async def mock_db(monkeypatch):
    """Replace motor client with mongomock-motor for all tests."""
    from mongomock_motor import AsyncMongoMockClient

    mock_client = AsyncMongoMockClient()

    import app.core.database as db_module
    monkeypatch.setattr(db_module, "_client", mock_client)
    monkeypatch.setattr(db_module, "get_client", lambda: mock_client)
    monkeypatch.setattr(db_module, "get_database", lambda: mock_client["docqa_test"])
    monkeypatch.setattr(db_module, "connect_db", AsyncMock())
    monkeypatch.setattr(db_module, "close_db", AsyncMock())

    yield mock_client["docqa_test"]


# ── Redis mock ────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(autouse=True)
async def mock_redis(monkeypatch):
    import fakeredis.aioredis as fakeredis
    fake = fakeredis.FakeRedis(decode_responses=True)

    import app.services.cache_service as cache_module
    monkeypatch.setattr(cache_module, "_redis_client", fake)
    monkeypatch.setattr(cache_module, "get_redis", AsyncMock(return_value=fake))
    yield fake


# ── OpenAI mock ───────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def mock_openai(monkeypatch):
    """Mock all OpenAI API calls so tests never hit the network."""
    mock_client = MagicMock()

    # Embeddings
    mock_emb_response = MagicMock()
    mock_emb_response.data = [MagicMock(embedding=[0.1] * 1536)]
    mock_client.embeddings.create = AsyncMock(return_value=mock_emb_response)

    # Chat completions
    mock_chat_response = MagicMock()
    mock_chat_response.choices = [MagicMock(message=MagicMock(content="Test answer"))]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_chat_response)

    # Whisper transcription
    mock_transcription = MagicMock()
    mock_transcription.text = "Hello world"
    mock_transcription.segments = [
        MagicMock(start=0.0, end=5.0, text="Hello world")
    ]
    mock_client.audio.transcriptions.create = AsyncMock(return_value=mock_transcription)

    import app.services.ai_service as ai_module
    monkeypatch.setattr(ai_module, "AsyncOpenAI", MagicMock(return_value=mock_client))
    import app.services.file_service as fs_module
    monkeypatch.setattr(fs_module, "AsyncOpenAI", MagicMock(return_value=mock_client))

    return mock_client


# ── FastAPI test client ───────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client():
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


# ── Convenience: authenticated client with a real user in the test DB ─────────

@pytest_asyncio.fixture
async def auth_client(client, mock_db):
    reg = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "password123",
    })
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client, reg.json()["user"]
