import os
import json
import pickle
import hashlib
from pathlib import Path
from typing import AsyncGenerator, Optional

import faiss
import numpy as np
from openai import AsyncOpenAI

from app.core.config import settings


class AIService:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url="https://api.groq.com/openai/v1"
        )
        self._index_cache: dict[str, faiss.Index] = {}
        self._chunks_cache: dict[str, list] = {}
        os.makedirs(settings.FAISS_INDEX_PATH, exist_ok=True)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        embeddings = []
        for text in texts:
            embedding = []
            for i in range(12):
                chunk = f"{i}:{text}".encode()
                h = hashlib.sha256(chunk).digest()
                for byte in h:
                    embedding.append((byte / 127.5) - 1.0)
            embeddings.append(embedding[:384])
        return embeddings

    def _index_path(self, doc_id: str) -> tuple[str, str]:
        base = os.path.join(settings.FAISS_INDEX_PATH, doc_id)
        return f"{base}.faiss", f"{base}.chunks"

    def _load_index(self, doc_id: str) -> tuple[Optional[faiss.Index], list]:
        if doc_id in self._index_cache:
            return self._index_cache[doc_id], self._chunks_cache[doc_id]
        idx_path, chunks_path = self._index_path(doc_id)
        if not os.path.exists(idx_path):
            return None, []
        index = faiss.read_index(idx_path)
        with open(chunks_path, "rb") as f:
            chunks = pickle.load(f)
        self._index_cache[doc_id] = index
        self._chunks_cache[doc_id] = chunks
        return index, chunks

    def _save_index(self, doc_id: str, index: faiss.Index, chunks: list):
        idx_path, chunks_path = self._index_path(doc_id)
        faiss.write_index(index, idx_path)
        with open(chunks_path, "wb") as f:
            pickle.dump(chunks, f)
        self._index_cache[doc_id] = index
        self._chunks_cache[doc_id] = chunks

    async def embed_and_store(self, doc_id: str, chunks: list[dict]) -> int:
        if not chunks:
            return 0
        texts = [c["text"] for c in chunks]
        embeddings = await self.embed_texts(texts)
        vectors = np.array(embeddings, dtype=np.float32)
        dim = vectors.shape[1]
        faiss.normalize_L2(vectors)
        index = faiss.IndexFlatIP(dim)
        index.add(vectors)
        self._save_index(doc_id, index, chunks)
        return len(chunks)

    async def search(
        self,
        query: str,
        doc_ids: Optional[list[str]] = None,
        top_k: int = None,
    ) -> list[dict]:
        top_k = top_k or settings.TOP_K_RESULTS
        q_emb = await self.embed_texts([query])
        q_vec = np.array(q_emb, dtype=np.float32)
        faiss.normalize_L2(q_vec)
        results = []
        if doc_ids is None:
            doc_ids = [
                p.stem
                for p in Path(settings.FAISS_INDEX_PATH).glob("*.faiss")
            ]
        for doc_id in doc_ids:
            index, chunks = self._load_index(doc_id)
            if index is None or index.ntotal == 0:
                continue
            scores, indices = index.search(q_vec, min(top_k, index.ntotal))
            for score, idx in zip(scores[0], indices[0]):
                if idx >= 0:
                    chunk = chunks[idx].copy()
                    results.append({
                        **chunk,
                        "score": float(score),
                        "doc_id": doc_id,
                    })
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    async def answer(
        self,
        question: str,
        context_chunks: list[dict],
        conversation_history: list[dict] = None,
    ) -> str:
        system_prompt = self._build_system_prompt(context_chunks)
        messages = self._build_messages(system_prompt, question, conversation_history)
        response = await self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=1500,
        )
        return response.choices[0].message.content

    async def answer_stream(
        self,
        question: str,
        context_chunks: list[dict],
        conversation_history: list[dict] = None,
    ) -> AsyncGenerator[str, None]:
        system_prompt = self._build_system_prompt(context_chunks)
        messages = self._build_messages(system_prompt, question, conversation_history)
        stream = await self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=1500,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    def _build_system_prompt(self, context_chunks: list[dict]) -> str:
        context_parts = []
        for i, chunk in enumerate(context_chunks, 1):
            ts = chunk.get("timestamp_formatted")
            ts_note = f" [Timestamp: {ts}]" if ts else ""
            context_parts.append(f"[Source {i}{ts_note}]\n{chunk['text']}")
        context_str = "\n\n---\n\n".join(context_parts)
        return f"""You are a helpful AI assistant that answers questions based on uploaded documents.

Use ONLY the context provided below to answer. If the context does not contain enough information, say so honestly.

Context:
{context_str}

Rules:
- Be concise and accurate
- Always cite the source number [Source N] for key claims
- If asked for a summary, structure it clearly with bullet points"""

    def _build_messages(
        self,
        system_prompt: str,
        question: str,
        history: list[dict] = None,
    ) -> list[dict]:
        messages = [{"role": "system", "content": system_prompt}]
        if history:
            for msg in history[-6:]:
                messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": question})
        return messages

    async def summarize(self, text: str, filename: str) -> dict:
        max_chars = 24000
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[... truncated ...]"
        prompt = f"""Summarize the document titled "{filename}".

Return ONLY a valid JSON object with these exact keys:
{{
  "summary": "2-4 paragraph summary",
  "key_topics": ["topic1", "topic2", "topic3"]
}}

Document:
{text}"""
        response = await self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000,
        )
        content = response.choices[0].message.content
        try:
            import re
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                result = json.loads(match.group())
            else:
                result = {"summary": content, "key_topics": []}
        except Exception:
            result = {"summary": content, "key_topics": []}
        return {
            "summary": result.get("summary", content),
            "key_topics": result.get("key_topics", []),
            "word_count": len(text.split()),
        }

    async def extract_topics(self, annotated_transcript: str, filename: str) -> list[dict]:
        max_chars = 20000
        if len(annotated_transcript) > max_chars:
            annotated_transcript = annotated_transcript[:max_chars]
        prompt = f"""Analyze this transcript and identify main topics with timestamps.

Return ONLY a valid JSON object like:
{{
  "topics": [
    {{
      "topic": "Introduction",
      "timestamp_formatted": "00:00:05",
      "timestamp_seconds": 5.0,
      "excerpt": "brief quote"
    }}
  ]
}}

Transcript:
{annotated_transcript}"""
        response = await self.client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=1500,
        )
        content = response.choices[0].message.content
        try:
            import re
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                parsed = json.loads(match.group())
                return parsed.get("topics", [])
        except Exception:
            pass
        return []


ai_service = AIService()