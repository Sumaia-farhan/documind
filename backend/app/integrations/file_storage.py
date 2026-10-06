"""Private on-disk storage for original uploads. Paths never contain user input."""

import hashlib
import os
import re
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from bson import ObjectId

from app.core.config import get_settings
from app.core.exceptions import AppError, not_found

READ_CHUNK = 1024 * 1024
MAX_DOCX_UNCOMPRESSED = 200 * 1024 * 1024  # zip-bomb guard
MAX_DOCX_ENTRIES = 5000
MIME_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
}


@dataclass
class StagedFile:
    path: Path
    size: int
    sha256: str
    file_type: str
    mime_type: str
    original_name: str


def _root() -> Path:
    root = Path(get_settings().upload_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_filename(name: str | None, ext: str) -> str:
    base = os.path.basename((name or "").replace("\\", "/"))
    base = re.sub(r"[^\w.\- ()]", "_", base).strip(" .")[:200]
    return base or f"document.{ext}"


def _verify_content(path: Path, ext: str) -> None:
    mismatch = AppError(415, "FILE_CONTENT_MISMATCH", f"The file content is not a valid .{ext} file")
    with open(path, "rb") as f:
        head = f.read(8)
    if ext == "pdf":
        if not head.startswith(b"%PDF-"):
            raise mismatch
    elif ext == "docx":
        if not head.startswith(b"PK\x03\x04"):
            raise mismatch
        try:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
        except zipfile.BadZipFile:
            raise mismatch from None
        if "word/document.xml" not in {e.filename for e in entries}:
            raise mismatch
        if len(entries) > MAX_DOCX_ENTRIES or sum(e.file_size for e in entries) > MAX_DOCX_UNCOMPRESSED:
            raise AppError(413, "FILE_TOO_LARGE", "The document expands beyond the allowed size")
    else:
        data = path.read_bytes()
        if b"\x00" in data:
            raise mismatch
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise AppError(415, "FILE_CONTENT_MISMATCH", "Text files must be UTF-8 encoded") from None


def stage_upload(fileobj: BinaryIO, filename: str | None) -> StagedFile:
    """Stream the upload to a private temp file, enforcing size, type and content checks."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext not in MIME_TYPES:
        raise AppError(415, "UNSUPPORTED_FILE_TYPE", "Only PDF, DOCX and TXT files are supported")

    limit = get_settings().max_upload_bytes
    tmp_dir = _root() / ".tmp"
    tmp_dir.mkdir(exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=tmp_dir)
    tmp = Path(tmp_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := fileobj.read(READ_CHUNK):
                size += len(chunk)
                if size > limit:
                    raise AppError(413, "FILE_TOO_LARGE", f"Files must be {limit // (1024 * 1024)} MB or smaller")
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise AppError(422, "EMPTY_FILE", "The file is empty")
        _verify_content(tmp, ext)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return StagedFile(tmp, size, digest.hexdigest(), ext, MIME_TYPES[ext], sanitize_filename(filename, ext))


def discard(staged: StagedFile) -> None:
    staged.path.unlink(missing_ok=True)


def commit(staged: StagedFile, workspace_id: ObjectId) -> str:
    object_key = f"{workspace_id}/{uuid.uuid4().hex}.{staged.file_type}"
    dest = _root() / object_key
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(staged.path, dest)
    return object_key


def path_for(object_key: str) -> Path:
    root = _root()
    path = (root / object_key).resolve()
    if root not in path.parents or not path.is_file():
        raise not_found("File not found")
    return path


def remove(object_key: str) -> None:
    try:
        path_for(object_key).unlink(missing_ok=True)
    except AppError:
        pass
