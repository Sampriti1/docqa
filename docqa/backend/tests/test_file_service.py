import os
import pytest
import tempfile
from unittest.mock import MagicMock, patch, AsyncMock

from app.services.file_service import FileService, _format_ts

pytestmark = pytest.mark.asyncio


# ── _format_ts ────────────────────────────────────────────────────────────────

def test_format_ts_zero():
    assert _format_ts(0) == "00:00:00"

def test_format_ts_seconds():
    assert _format_ts(65) == "00:01:05"

def test_format_ts_hours():
    assert _format_ts(3661) == "01:01:01"

def test_format_ts_large():
    assert _format_ts(7323) == "02:02:03"


# ── validate_file ─────────────────────────────────────────────────────────────

def test_validate_pdf():
    ft, ext = FileService.validate_file("report.pdf", 1024)
    assert ft == "pdf" and ext == "pdf"

def test_validate_mp3():
    ft, ext = FileService.validate_file("audio.mp3", 1024)
    assert ft == "audio" and ext == "mp3"

def test_validate_mp4():
    ft, ext = FileService.validate_file("video.mp4", 1024)
    assert ft == "video" and ext == "mp4"

def test_validate_wav():
    ft, ext = FileService.validate_file("sound.wav", 1024)
    assert ft == "audio" and ext == "wav"

def test_validate_unsupported_ext():
    with pytest.raises(ValueError, match="not supported"):
        FileService.validate_file("doc.docx", 1024)

def test_validate_file_too_large():
    with pytest.raises(ValueError, match="exceeds"):
        FileService.validate_file("big.pdf", 200 * 1024 * 1024)

def test_validate_case_insensitive():
    ft, ext = FileService.validate_file("FILE.PDF", 1024)
    assert ft == "pdf"


# ── extract_pdf ───────────────────────────────────────────────────────────────

def test_extract_pdf():
    # Create a minimal PDF in memory using fitz
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello World Test")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        doc.save(f.name)
        tmp_path = f.name
    doc.close()

    try:
        text, page_count = FileService.extract_pdf(tmp_path)
        assert "Hello World Test" in text
        assert page_count == 1
        assert "[Page 1]" in text
    finally:
        os.unlink(tmp_path)


def test_extract_pdf_multipage():
    import fitz
    doc = fitz.open()
    for i in range(3):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {i+1} content")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        doc.save(f.name)
        tmp_path = f.name
    doc.close()

    try:
        text, page_count = FileService.extract_pdf(tmp_path)
        assert page_count == 3
        assert "[Page 1]" in text
        assert "[Page 3]" in text
    finally:
        os.unlink(tmp_path)


# ── chunk_text ────────────────────────────────────────────────────────────────

def test_chunk_text_basic():
    text = "A" * 3000
    chunks = FileService.chunk_text(text, chunk_size=1000, overlap=100)
    assert len(chunks) > 1
    for c in chunks:
        assert c["text"]
        assert "chunk_index" in c

def test_chunk_text_empty():
    chunks = FileService.chunk_text("")
    assert chunks == []

def test_chunk_text_short():
    text = "Hello world, this is a short document."
    chunks = FileService.chunk_text(text, chunk_size=1000)
    assert len(chunks) == 1
    assert chunks[0]["text"] == text.strip()

def test_chunk_text_transcript():
    transcript = "\n".join([
        f"[00:0{i}:00] Segment {i} content here." for i in range(20)
    ])
    chunks = FileService.chunk_text(transcript, chunk_size=500, overlap=50)
    assert len(chunks) >= 1
    # First chunk should have a timestamp
    assert chunks[0].get("timestamp_formatted") is not None

def test_chunk_transcript_preserves_timestamps():
    transcript = "[00:00:00] Intro text.\n[00:01:00] Main content.\n[00:02:00] Conclusion."
    chunks = FileService.chunk_text(transcript, chunk_size=100, overlap=10)
    ts_values = [c["timestamp_formatted"] for c in chunks if c.get("timestamp_formatted")]
    assert len(ts_values) > 0

def test_chunk_text_overlap():
    text = " ".join([f"word{i}" for i in range(200)])
    chunks = FileService.chunk_text(text, chunk_size=200, overlap=50)
    # Verify overlap: text from end of chunk N should appear in start of chunk N+1
    if len(chunks) >= 2:
        end_words = set(chunks[0]["text"].split()[-5:])
        start_words = set(chunks[1]["text"].split()[:10])
        assert end_words & start_words  # non-empty intersection


# ── save_upload ───────────────────────────────────────────────────────────────

async def test_save_upload():
    from fastapi import UploadFile
    from io import BytesIO
    content = b"fake pdf content"
    upload = UploadFile(filename="test.pdf", file=BytesIO(content))
    with tempfile.TemporaryDirectory() as tmpdir:
        dest = os.path.join(tmpdir, "test.pdf")
        size = await FileService.save_upload(upload, dest)
        assert size == len(content)
        with open(dest, "rb") as f:
            assert f.read() == content
