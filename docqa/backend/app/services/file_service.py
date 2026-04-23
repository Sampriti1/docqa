import os
import asyncio
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import aiofiles
import fitz

from app.core.config import settings


def _format_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class FileService:

    @staticmethod
    def validate_file(filename: str, size_bytes: int) -> Tuple[str, str]:
        ext = Path(filename).suffix.lower().lstrip(".")
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise ValueError(f"File type .{ext} not supported")
        max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        if size_bytes > max_bytes:
            raise ValueError(f"File exceeds {settings.MAX_FILE_SIZE_MB} MB limit")
        if ext == "pdf":
            file_type = "pdf"
        elif ext in ("mp4", "webm", "mov", "avi"):
            file_type = "video"
        else:
            file_type = "audio"
        return file_type, ext

    @staticmethod
    async def save_upload(upload, dest_path: str) -> int:
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        total = 0
        async with aiofiles.open(dest_path, "wb") as f:
            while chunk := await upload.read(1024 * 1024):
                await f.write(chunk)
                total += len(chunk)
        return total

    @staticmethod
    def extract_pdf(path: str) -> Tuple[str, int]:
        doc = fitz.open(path)
        pages_text = []
        for i, page in enumerate(doc):
            text = page.get_text("text")
            if text.strip():
                pages_text.append(f"[Page {i + 1}]\n{text}")
        page_count = doc.page_count
        doc.close()
        full_text = "\n\n".join(pages_text)
        return full_text, page_count

    @staticmethod
    async def transcribe(path: str, api_key: str) -> dict:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.GROQ_API_KEY,
            base_url="https://api.groq.com/openai/v1"
        )

        file_ext = Path(path).suffix.lower()
        if file_ext in (".mp4", ".webm", ".mov", ".avi"):
            audio_path = await FileService._extract_audio_from_video(path)
        else:
            audio_path = path

        async with aiofiles.open(audio_path, "rb") as audio_file:
            audio_bytes = await audio_file.read()

        with tempfile.NamedTemporaryFile(
            suffix=Path(audio_path).suffix, delete=False
        ) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            with open(tmp_path, "rb") as audio_file:
                response = await client.audio.transcriptions.create(
                    model="whisper-large-v3",
                    file=audio_file,
                    response_format="verbose_json",
                )
        finally:
            os.unlink(tmp_path)
            if audio_path != path:
                os.unlink(audio_path)

        segments = [
            {
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
                "timestamp_formatted": _format_ts(seg.start),
            }
            for seg in response.segments
        ]
        duration = segments[-1]["end"] if segments else 0.0
        full_text = response.text

        annotated_lines = []
        for seg in segments:
            annotated_lines.append(
                f"[{seg['timestamp_formatted']}] {seg['text']}"
            )
        annotated_text = "\n".join(annotated_lines)

        return {
            "text": full_text,
            "annotated_text": annotated_text,
            "segments": segments,
            "duration": duration,
        }

    @staticmethod
    async def _extract_audio_from_video(video_path: str) -> str:
        from moviepy.editor import VideoFileClip
        audio_path = video_path.rsplit(".", 1)[0] + "_audio.mp3"

        def _extract():
            with VideoFileClip(video_path) as clip:
                clip.audio.write_audiofile(audio_path, verbose=False, logger=None)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _extract)
        return audio_path

    @staticmethod
    def chunk_text(text: str, chunk_size: int = None, overlap: int = None) -> list:
        chunk_size = chunk_size or settings.CHUNK_SIZE
        overlap = overlap or settings.CHUNK_OVERLAP
        chunks = []

        if not text.strip():
            return chunks

        import re
        ts_pattern = re.compile(r'\[(\d{2}:\d{2}:\d{2})\]')
        if ts_pattern.search(text):
            return FileService._chunk_transcript(text, chunk_size, overlap)

        start = 0
        idx = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                for sep in ("\n\n", ". ", "\n", " "):
                    pos = text.rfind(sep, start + overlap, end)
                    if pos != -1:
                        end = pos + len(sep)
                        break
            chunks.append({
                "text": text[start:end].strip(),
                "chunk_index": idx,
                "char_start": start,
                "char_end": end,
                "timestamp_seconds": None,
                "timestamp_formatted": None,
            })
            start = end - overlap
            idx += 1

        return [c for c in chunks if c["text"]]

    @staticmethod
    def _chunk_transcript(text: str, chunk_size: int, overlap: int) -> list:
        import re
        ts_pattern = re.compile(r'\[(\d{2}:\d{2}:\d{2})\]')
        lines = text.split("\n")
        chunks = []
        current_lines = []
        current_len = 0
        first_ts = None
        idx = 0

        def _ts_to_seconds(ts: str) -> float:
            h, m, s = ts.split(":")
            return int(h) * 3600 + int(m) * 60 + int(s)

        for line in lines:
            m = ts_pattern.match(line)
            if m and first_ts is None:
                first_ts = m.group(1)

            current_lines.append(line)
            current_len += len(line)

            if current_len >= chunk_size:
                chunk_text = "\n".join(current_lines).strip()
                if chunk_text:
                    chunks.append({
                        "text": chunk_text,
                        "chunk_index": idx,
                        "char_start": 0,
                        "char_end": len(chunk_text),
                        "timestamp_seconds": _ts_to_seconds(first_ts) if first_ts else None,
                        "timestamp_formatted": first_ts,
                    })
                idx += 1
                overlap_lines = []
                overlap_len = 0
                for l in reversed(current_lines):
                    overlap_lines.insert(0, l)
                    overlap_len += len(l)
                    if overlap_len >= overlap:
                        break
                current_lines = overlap_lines
                current_len = overlap_len
                first_ts = None
                for l in current_lines:
                    m = ts_pattern.match(l)
                    if m:
                        first_ts = m.group(1)
                        break

        if current_lines:
            chunk_text = "\n".join(current_lines).strip()
            if chunk_text:
                chunks.append({
                    "text": chunk_text,
                    "chunk_index": idx,
                    "char_start": 0,
                    "char_end": len(chunk_text),
                    "timestamp_seconds": _ts_to_seconds(first_ts) if first_ts else None,
                    "timestamp_formatted": first_ts,
                })

        return chunks
