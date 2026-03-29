from pathlib import Path
from uuid import uuid4

import aiofiles
from fastapi import UploadFile
from google.cloud import storage

from app.config import settings


_storage_client: storage.Client | None = None


def _get_storage_client() -> storage.Client:
    global _storage_client
    if _storage_client is None:
        _storage_client = storage.Client(project=settings.google_cloud_project)
    return _storage_client


def _upload_bytes_to_gcs(contents: bytes, destination_name: str, content_type: str) -> str:
    if not settings.gcs_bucket_name:
        raise RuntimeError("GCS bucket is not configured")
    bucket = _get_storage_client().bucket(settings.gcs_bucket_name)
    blob = bucket.blob(destination_name)
    blob.upload_from_string(contents, content_type=content_type)
    return f"https://storage.googleapis.com/{settings.gcs_bucket_name}/{destination_name}"


async def save_upload(upload: UploadFile, session_id: int) -> str:
    suffix = Path(upload.filename or "answer.m4a").suffix or ".m4a"
    filename = f"uploads/session_{session_id}_{uuid4().hex}{suffix}"
    file_bytes = await upload.read()
    if settings.use_gcs:
        return _upload_bytes_to_gcs(file_bytes, filename, upload.content_type or "application/octet-stream")

    target = Path(settings.media_dir) / Path(filename).name
    async with aiofiles.open(target, "wb") as outfile:
        await outfile.write(file_bytes)
    return str(target)


def make_placeholder_tts_file(text: str, session_id: int) -> str:
    if not settings.enable_placeholder_tts:
        return ""

    filename = f"tts/session_{session_id}_{uuid4().hex}.txt"
    text_bytes = text.encode("utf-8")
    if settings.use_gcs:
        return _upload_bytes_to_gcs(text_bytes, filename, "text/plain; charset=utf-8")

    target = Path(settings.media_dir) / f"tts_{session_id}_{uuid4().hex}.txt"
    target.write_text(text, encoding="utf-8")
    return f"{settings.api_base_url}/media/{target.name}"
