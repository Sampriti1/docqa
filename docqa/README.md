# DocQA — AI-Powered Document & Multimedia Q&A

A full-stack web application that lets you upload PDFs, audio, and video files, then chat with an AI that answers questions based on the content — with citations and playable timestamps.

---

## Features

- **PDF Q&A** — Upload PDFs; the AI answers questions with page-level citations
- **Audio/Video Q&A** — Transcribed via OpenAI Whisper; answers include clickable timestamps
- **Streaming chat** — Real-time token-by-token responses via Server-Sent Events
- **Semantic search** — FAISS vector index for accurate retrieval (not just keyword matching)
- **Summaries** — Auto-generated document summaries and key topics
- **Timestamp extraction** — Topics with start times extracted from audio/video
- **Multi-user auth** — JWT-based authentication with bcrypt password hashing
- **Rate limiting** — Redis-backed per-user rate limiting
- **Response caching** — Redis caching for repeated queries
- **95%+ test coverage** — pytest with mongomock + fakeredis

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, TypeScript, TailwindCSS, Zustand |
| Backend | Python 3.11, FastAPI, Uvicorn |
| AI / LLM | OpenAI GPT-4o-mini, Whisper API, FAISS |
| Database | MongoDB (Motor async driver) |
| Cache | Redis |
| File processing | PyMuPDF (PDF), moviepy (video→audio) |
| Auth | JWT (python-jose), bcrypt (passlib) |
| Container | Docker, Docker Compose |
| CI/CD | GitHub Actions |

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- An OpenAI API key

### 1. Clone the repository

```bash
git clone https://github.com/your-username/docqa.git
cd docqa
```

### 2. Configure environment variables

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
nano .env
```

### 3. Start with Docker Compose

```bash
docker compose up --build
```

The app will be available at **http://localhost**

---

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Ensure MongoDB and Redis are running locally
cp .env.example .env             # fill in your keys

uvicorn app.main:app --reload --port 8000
```

API docs available at: http://localhost:8000/api/docs

### Frontend

```bash
cd frontend
npm install
npm run dev                      # starts on http://localhost:3000
```

The Vite dev server proxies `/api` requests to the backend automatically.

---

## Running Tests

### Backend (Python — targets 95%+ coverage)

```bash
cd backend
pip install -r requirements.txt

# Run all tests with coverage report
pytest tests/ --cov=app --cov-report=term-missing -v

# Run with HTML coverage report
pytest tests/ --cov=app --cov-report=html
open htmlcov/index.html
```

### Frontend (Vitest)

```bash
cd frontend
npm test            # watch mode
npm test -- --run   # single run with coverage
```

---

## API Documentation

Interactive docs are at **http://localhost:8000/api/docs** when the backend is running.

### Auth Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Register new user |
| POST | `/api/v1/auth/login` | Login and receive JWT |
| GET | `/api/v1/auth/me` | Get current user profile |

### Document Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/documents/upload` | Upload PDF/audio/video |
| GET | `/api/v1/documents/` | List user's documents |
| GET | `/api/v1/documents/{id}` | Get document details + status |
| DELETE | `/api/v1/documents/{id}` | Delete document |
| GET | `/api/v1/documents/{id}/summary` | Get AI-generated summary |
| GET | `/api/v1/documents/{id}/timestamps` | Get topic timestamps (audio/video) |
| GET | `/api/v1/documents/{id}/file` | Stream raw file for playback |

### Chat Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/chat/` | Ask a question (JSON response) |
| POST | `/api/v1/chat/stream` | Ask a question (SSE streaming) |
| GET | `/api/v1/chat/sessions` | List conversation sessions |
| DELETE | `/api/v1/chat/sessions/{id}` | Delete a session |

### Example: Upload & Ask

```bash
# 1. Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","username":"you","password":"password123"}'

# 2. Get token from response, then upload a PDF
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@report.pdf"

# 3. Ask a question
curl -X POST http://localhost:8000/api/v1/chat/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the main findings?"}'
```

---

## Architecture

```
User → React Frontend (Vite + TailwindCSS)
         ↓ HTTP / SSE
       FastAPI Backend
         ├── Auth (JWT + bcrypt)
         ├── File ingestion
         │     ├── PyMuPDF  → PDF text extraction
         │     └── Whisper  → Audio/video transcription
         ├── AI pipeline
         │     ├── OpenAI Embeddings → FAISS index (per document)
         │     └── GPT-4o-mini + RAG → answer with citations
         ├── MongoDB  → documents, users, chat sessions
         └── Redis    → response cache + rate limiting
```

### RAG Pipeline Detail

1. **Upload** → file saved to disk → metadata inserted to MongoDB (status: processing)
2. **Background task** → text extracted (PDF) or transcribed (audio/video via Whisper)
3. **Chunking** → text split into ~1000-char chunks with 200-char overlap (transcript-aware)
4. **Embedding** → OpenAI `text-embedding-3-small` creates 1536-dim vectors
5. **Indexing** → FAISS `IndexFlatIP` (cosine similarity) stored per-document
6. **Query** → question embedded → FAISS search top-5 chunks → LLM generates answer with context

---

## Deployment (AWS)

The CI/CD pipeline (`.github/workflows/ci.yml`) automatically:

1. Runs backend tests (must pass 95%+ coverage)
2. Runs frontend tests and build
3. Builds and pushes Docker images to GitHub Container Registry
4. Deploys to AWS ECS (configure secrets in GitHub repository settings)

**Required GitHub Secrets:**
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`

---

## Project Structure

```
docqa/
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI route handlers
│   │   │   ├── auth.py    # /auth/register, /auth/login
│   │   │   ├── documents.py # /documents/* CRUD + summary + timestamps
│   │   │   └── chat.py    # /chat/* Q&A + SSE streaming
│   │   ├── core/
│   │   │   ├── config.py  # Pydantic settings (reads from .env)
│   │   │   ├── database.py # Motor async MongoDB connection
│   │   │   └── security.py # JWT, bcrypt helpers
│   │   ├── models/
│   │   │   └── schemas.py  # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── ai_service.py       # FAISS + OpenAI RAG pipeline
│   │   │   ├── cache_service.py    # Redis caching + rate limiting
│   │   │   ├── document_service.py # Document lifecycle orchestration
│   │   │   └── file_service.py     # PDF extraction, Whisper ASR, chunking
│   │   └── main.py        # FastAPI app + lifespan hooks
│   ├── tests/
│   │   ├── conftest.py    # Fixtures: mock DB, Redis, OpenAI
│   │   ├── test_auth.py
│   │   ├── test_documents.py
│   │   ├── test_chat.py
│   │   ├── test_file_service.py
│   │   └── test_ai_service.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/
│   ├── src/
│   │   ├── components/    # UploadArea, DocumentList, ChatBox, modals
│   │   ├── pages/         # LoginPage, RegisterPage, DashboardPage
│   │   ├── services/      # api.ts (axios + SSE streaming client)
│   │   ├── store/         # Zustand stores (auth, docs, chat)
│   │   └── test/          # Vitest component tests
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── .github/
│   └── workflows/
│       └── ci.yml         # CI/CD pipeline
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## License

MIT
