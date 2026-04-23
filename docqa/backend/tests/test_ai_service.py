import os
import pytest
import tempfile
import numpy as np
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.asyncio


@pytest.fixture
def ai_svc(tmp_path, monkeypatch):
    monkeypatch.setenv("FAISS_INDEX_PATH", str(tmp_path))
    from app.core.config import settings
    monkeypatch.setattr(settings, "FAISS_INDEX_PATH", str(tmp_path))

    from app.services.ai_service import AIService
    svc = AIService()
    svc.client = MagicMock()

    # Default embed mock — returns 1536-dim vectors
    def make_emb_response(texts):
        resp = MagicMock()
        resp.data = [MagicMock(embedding=[0.1] * 1536) for _ in texts]
        return resp

    svc.client.embeddings.create = AsyncMock(side_effect=lambda **kw: make_emb_response(kw["input"]))
    return svc


# ── embed_texts ───────────────────────────────────────────────────────────────

async def test_embed_texts_returns_correct_count(ai_svc):
    texts = ["hello", "world", "foo"]
    embeddings = await ai_svc.embed_texts(texts)
    assert len(embeddings) == 3
    assert len(embeddings[0]) == 1536


async def test_embed_texts_batches_large_input(ai_svc):
    texts = [f"text {i}" for i in range(150)]
    embeddings = await ai_svc.embed_texts(texts)
    assert len(embeddings) == 150
    assert ai_svc.client.embeddings.create.call_count == 2  # 100 + 50


# ── embed_and_store / search ──────────────────────────────────────────────────

async def test_embed_and_store(ai_svc):
    chunks = [
        {"text": "The sky is blue", "chunk_index": 0, "timestamp_seconds": None, "timestamp_formatted": None},
        {"text": "Water is wet", "chunk_index": 1, "timestamp_seconds": None, "timestamp_formatted": None},
    ]
    count = await ai_svc.embed_and_store("doc001", chunks)
    assert count == 2

    # Index files should exist
    idx_path = os.path.join(ai_svc.client.__class__.__name__, "doc001.faiss")
    from app.core.config import settings
    assert os.path.exists(os.path.join(settings.FAISS_INDEX_PATH, "doc001.faiss"))
    assert os.path.exists(os.path.join(settings.FAISS_INDEX_PATH, "doc001.chunks"))


async def test_search_returns_results(ai_svc):
    chunks = [{"text": f"content {i}", "chunk_index": i,
                "timestamp_seconds": i * 10.0, "timestamp_formatted": f"00:00:{i*10:02d}"}
               for i in range(5)]
    await ai_svc.embed_and_store("doc002", chunks)
    results = await ai_svc.search("content", doc_ids=["doc002"], top_k=3)
    assert len(results) <= 3
    assert all("score" in r for r in results)
    assert all("doc_id" in r for r in results)


async def test_search_no_index_returns_empty(ai_svc):
    results = await ai_svc.search("anything", doc_ids=["nonexistent"])
    assert results == []


async def test_search_across_multiple_docs(ai_svc):
    for i, doc_id in enumerate(["dA", "dB"]):
        chunks = [{"text": f"doc {doc_id} chunk", "chunk_index": 0,
                    "timestamp_seconds": None, "timestamp_formatted": None}]
        await ai_svc.embed_and_store(doc_id, chunks)
    results = await ai_svc.search("doc", doc_ids=["dA", "dB"], top_k=5)
    doc_ids_found = {r["doc_id"] for r in results}
    assert "dA" in doc_ids_found
    assert "dB" in doc_ids_found


# ── answer ────────────────────────────────────────────────────────────────────

async def test_answer_returns_string(ai_svc):
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content="The answer is 42"))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    chunks = [{"text": "context text", "timestamp_formatted": None}]
    result = await ai_svc.answer("What is the answer?", chunks)
    assert result == "The answer is 42"


async def test_answer_includes_history(ai_svc):
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content="Yes, as I said before"))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    history = [
        {"role": "user", "content": "Previous question"},
        {"role": "assistant", "content": "Previous answer"},
    ]
    chunks = [{"text": "context", "timestamp_formatted": None}]
    await ai_svc.answer("Follow-up question", chunks, history)

    call_args = ai_svc.client.chat.completions.create.call_args
    messages = call_args.kwargs["messages"]
    roles = [m["role"] for m in messages]
    assert "user" in roles
    assert "assistant" in roles


# ── answer_stream ─────────────────────────────────────────────────────────────

async def test_answer_stream_yields_tokens(ai_svc):
    mock_chunk_1 = MagicMock()
    mock_chunk_1.choices = [MagicMock(delta=MagicMock(content="Hello "))]
    mock_chunk_2 = MagicMock()
    mock_chunk_2.choices = [MagicMock(delta=MagicMock(content="world"))]
    mock_chunk_empty = MagicMock()
    mock_chunk_empty.choices = [MagicMock(delta=MagicMock(content=None))]

    async def mock_stream(*args, **kwargs):
        for c in [mock_chunk_1, mock_chunk_2, mock_chunk_empty]:
            yield c

    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_stream())

    chunks = [{"text": "context", "timestamp_formatted": None}]
    tokens = []
    async for token in ai_svc.answer_stream("question", chunks):
        tokens.append(token)
    assert "Hello " in tokens
    assert "world" in tokens


# ── summarize ─────────────────────────────────────────────────────────────────

async def test_summarize_returns_dict(ai_svc):
    import json
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({
        "summary": "This document discusses AI.",
        "key_topics": ["AI", "ML", "NLP"],
    })))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    result = await ai_svc.summarize("Some long document text here " * 100, "test.pdf")
    assert "summary" in result
    assert "key_topics" in result
    assert "word_count" in result
    assert result["summary"] == "This document discusses AI."
    assert "AI" in result["key_topics"]


async def test_summarize_truncates_long_text(ai_svc):
    import json
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({
        "summary": "summary", "key_topics": []
    })))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    long_text = "word " * 10000
    await ai_svc.summarize(long_text, "big.pdf")
    call_args = ai_svc.client.chat.completions.create.call_args
    prompt = call_args.kwargs["messages"][0]["content"]
    assert len(prompt) < 30000  # truncated


# ── extract_topics ────────────────────────────────────────────────────────────

async def test_extract_topics_returns_list(ai_svc):
    import json
    topics = [
        {"topic": "Intro", "timestamp_formatted": "00:00:05",
         "timestamp_seconds": 5.0, "excerpt": "Welcome everyone"},
        {"topic": "Main", "timestamp_formatted": "00:05:00",
         "timestamp_seconds": 300.0, "excerpt": "Today we discuss"},
    ]
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({"topics": topics})))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    result = await ai_svc.extract_topics("[00:00:05] Welcome everyone\n[00:05:00] Today we discuss", "talk.mp3")
    assert isinstance(result, list)
    assert result[0]["topic"] == "Intro"


async def test_extract_topics_handles_array_response(ai_svc):
    import json
    topics = [{"topic": "T", "timestamp_formatted": "00:00:01",
               "timestamp_seconds": 1.0, "excerpt": "text"}]
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps(topics)))]
    ai_svc.client.chat.completions.create = AsyncMock(return_value=mock_resp)

    result = await ai_svc.extract_topics("transcript text", "audio.mp3")
    assert len(result) == 1
