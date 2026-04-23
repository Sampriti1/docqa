from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, EmailStr
from bson import ObjectId


# ── helpers ──────────────────────────────────────────────────────────────────

class PyObjectId(str):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return str(v)


# ── User models ───────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    created_at: datetime

    class Config:
        populate_by_name = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ── Document models ───────────────────────────────────────────────────────────

class DocumentUploadResponse(BaseModel):
    id: str
    filename: str
    file_type: str          # "pdf" | "audio" | "video"
    status: str             # "processing" | "ready" | "error"
    created_at: datetime
    size_bytes: int
    duration_seconds: Optional[float] = None   # for audio/video
    page_count: Optional[int] = None           # for PDF


class DocumentDetail(DocumentUploadResponse):
    summary: Optional[str] = None
    transcript: Optional[str] = None          # for audio/video
    topics: Optional[List[dict]] = None       # [{topic, timestamp, duration}]
    chunk_count: Optional[int] = None
    user_id: Optional[str] = None


class DocumentList(BaseModel):
    documents: List[DocumentDetail]
    total: int


# ── Chat / Q&A models ─────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str           # "user" | "assistant"
    content: str
    sources: Optional[List[dict]] = None      # [{doc_id, chunk, score, timestamp}]
    timestamp: Optional[datetime] = None


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: Optional[List[str]] = None  # None = search all docs
    session_id: Optional[str] = None          # for conversation memory


class ChatResponse(BaseModel):
    answer: str
    sources: List[dict]                        # [{doc_id, filename, chunk_text, score, timestamp}]
    session_id: str
    streaming: bool = False


class SummaryResponse(BaseModel):
    document_id: str
    filename: str
    summary: str
    key_topics: List[str]
    word_count: int


class TimestampEntry(BaseModel):
    topic: str
    timestamp_seconds: float
    timestamp_formatted: str                   # "00:01:23"
    duration_seconds: Optional[float] = None
    excerpt: str


class TimestampsResponse(BaseModel):
    document_id: str
    filename: str
    entries: List[TimestampEntry]
