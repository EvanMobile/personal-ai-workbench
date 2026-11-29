"""B2 source upload/storage integration tests with real files and temp storage."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.modules.evaluation.facades.datasets import build_source_service
from app.modules.rag.errors import (
    DatasetNotWritable,
    SourceEmpty,
    SourceFileMissing,
    SourceHashMismatch,
    SourcePersistenceError,
    SourceStorageError,
    SourceTooLarge,
    SourceUnsupportedType,
)
from app.modules.rag.models import RagDataset, RagSource
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.sources import SourceService
from app.modules.rag.storage import LocalSourceStorage

PDF_BYTES = b"%PDF-1.4\n% B2 fixture\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
TXT_BYTES = "第一章\r\n\r\n正文\r\n".encode("utf-8")


def _upload(client, dataset_id: str, name: str, data: bytes, media: str):
    return client.post(
        f"/api/v1/rag/datasets/{dataset_id}/sources",
        files={"file": (name, data, media)},
    )


@pytest.fixture(autouse=True)
def source_storage(tmp_path: Path):
    storage = LocalSourceStorage(tmp_path / "rag-storage")
    service = SourceService(storage, max_source_bytes=1024)
    app.dependency_overrides[build_source_service] = lambda: service
    try:
        yield service
    finally:
        app.dependency_overrides.pop(build_source_service, None)


def _create_dataset(client) -> str:
    response = client.post("/api/v1/rag/datasets", json={"name": "B2 source test"})
    assert response.status_code == 201
    return response.json()["id"]


def test_txt_and_pdf_upload_and_real_file_readback(client, source_storage) -> None:
    dataset_id = _create_dataset(client)

    txt = _upload(client, dataset_id, "book.txt", TXT_BYTES, "text/plain")
    assert txt.status_code == 201, txt.text
    txt_source = txt.json()["source"]
    assert txt_source["original_filename"] == "book.txt"
    assert txt_source["media_type"] == "text/plain"
    assert txt_source["size_bytes"] == len(TXT_BYTES)
    assert txt_source["sha256"] == hashlib.sha256(TXT_BYTES).hexdigest()
    assert txt_source["upload_status"] == "stored"
    assert txt_source["parse_status"] == "not_started"

    pdf = _upload(client, dataset_id, "book.pdf", PDF_BYTES, "application/pdf")
    assert pdf.status_code == 201, pdf.text
    pdf_source = pdf.json()["source"]
    assert pdf_source["media_type"] == "application/pdf"

    from app.core.db import SessionLocal

    with SessionLocal() as session:
        assert source_storage.read_verified(session, txt_source["id"]) == TXT_BYTES
        assert source_storage.read_verified(session, pdf_source["id"]) == PDF_BYTES

    detail = client.get(f"/api/v1/rag/datasets/{dataset_id}")
    assert detail.status_code == 200
    sources = detail.json()["sources"]
    assert {item["sha256"] for item in sources} == {
        hashlib.sha256(TXT_BYTES).hexdigest(),
        hashlib.sha256(PDF_BYTES).hexdigest(),
    }


def test_same_dataset_duplicate_returns_existing_source(client, source_storage) -> None:
    dataset_id = _create_dataset(client)
    first = _upload(client, dataset_id, "book.txt", TXT_BYTES, "text/plain")
    second = _upload(client, dataset_id, "book-copy.txt", TXT_BYTES, "text/plain")

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["created"] is False
    assert second.json()["source"]["id"] == first.json()["source"]["id"]

    detail = client.get(f"/api/v1/rag/datasets/{dataset_id}")
    assert len(detail.json()["sources"]) == 1


def test_different_dataset_same_bytes_creates_new_source(client, source_storage) -> None:
    first_dataset = _create_dataset(client)
    second_dataset = _create_dataset(client)
    first = _upload(client, first_dataset, "book.txt", TXT_BYTES, "text/plain")
    second = _upload(client, second_dataset, "book.txt", TXT_BYTES, "text/plain")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["source"]["id"] != second.json()["source"]["id"]


def test_empty_unsupported_and_too_large(client) -> None:
    dataset_id = _create_dataset(client)

    empty = _upload(client, dataset_id, "empty.txt", b"", "text/plain")
    assert empty.status_code == 422
    assert empty.json()["code"] == "RAG_SOURCE_EMPTY"

    unsupported = _upload(client, dataset_id, "notes.md", b"# notes", "text/markdown")
    assert unsupported.status_code == 415
    assert unsupported.json()["code"] == "RAG_SOURCE_UNSUPPORTED_TYPE"

    too_large = _upload(client, dataset_id, "large.txt", b"x" * 1025, "text/plain")
    assert too_large.status_code == 413
    assert too_large.json()["code"] == "RAG_SOURCE_TOO_LARGE"


def test_dataset_missing_and_not_writable(client, db, source_storage) -> None:
    missing = _upload(client, "rdst_missing", "book.txt", TXT_BYTES, "text/plain")
    assert missing.status_code == 404
    assert missing.json()["code"] == "RAG_DATASET_NOT_FOUND"

    dataset = DatasetService.create(db, name="closed")
    db_dataset = db.get(RagDataset, dataset.id)
    assert db_dataset is not None
    db_dataset.status = "ready"
    db.commit()

    response = _upload(client, dataset.id, "book.txt", TXT_BYTES, "text/plain")
    assert response.status_code == 409
    assert response.json()["code"] == "RAG_DATASET_NOT_WRITABLE"


def test_source_file_missing_and_hash_mismatch(db, tmp_path) -> None:
    dataset = DatasetService.create(db, name="readback")
    service = SourceService(
        LocalSourceStorage(tmp_path / "rag-readback"), max_source_bytes=1024
    )
    from io import BytesIO

    uploaded = service.upload(
        db,
        dataset_id=dataset.id,
        original_filename="readback.txt",
        media_type="text/plain",
        stream=BytesIO(TXT_BYTES),
    )
    source = db.get(RagSource, uploaded.source.id)
    assert source is not None

    service.storage.delete(source.storage_key)
    with pytest.raises(SourceFileMissing):
        service.read_verified(db, source.id)

    # Recreate the row content with a mismatching file.
    service.storage._path(source.storage_key).parent.mkdir(parents=True, exist_ok=True)
    service.storage._path(source.storage_key).write_bytes(b"corrupt")
    with pytest.raises(SourceHashMismatch):
        service.read_verified(db, source.id)


class _FailingStageStorage(LocalSourceStorage):
    def stage_stream(self, stream, *, max_bytes):  # type: ignore[no-untyped-def]
        raise SourceStorageError("simulated storage failure")


def test_storage_write_failure_leaves_no_source(db, tmp_path) -> None:
    dataset = DatasetService.create(db, name="storage-fail")
    service = SourceService(_FailingStageStorage(tmp_path / "rag-fail"), max_source_bytes=1024)
    from io import BytesIO

    with pytest.raises(SourceStorageError):
        service.upload(
            db,
            dataset_id=dataset.id,
            original_filename="book.txt",
            media_type="text/plain",
            stream=BytesIO(TXT_BYTES),
        )
    assert db.query(RagSource).filter_by(dataset_id=dataset.id).count() == 0


def test_db_failure_compensates_stored_file(db, tmp_path, monkeypatch) -> None:
    dataset = DatasetService.create(db, name="db-fail")
    storage = LocalSourceStorage(tmp_path / "rag-db-fail")
    service = SourceService(storage, max_source_bytes=1024)
    from io import BytesIO

    original_commit = db.commit

    def failing_commit():
        raise IntegrityError("simulated db failure", {}, Exception("db failure"))

    monkeypatch.setattr(db, "commit", failing_commit)
    with pytest.raises(SourcePersistenceError):
        service.upload(
            db,
            dataset_id=dataset.id,
            original_filename="book.txt",
            media_type="text/plain",
            stream=BytesIO(TXT_BYTES),
        )
    assert list(storage.root.rglob("*")) == [storage.root / ".tmp"] or not any(
        path.is_file() for path in storage.root.rglob("*")
    )
    monkeypatch.setattr(db, "commit", original_commit)


def test_unsupported_media_type_is_rejected_without_storage(db) -> None:
    dataset = DatasetService.create(db, name="type")
    service = SourceService(LocalSourceStorage.__new__(LocalSourceStorage), max_source_bytes=1024)
    from io import BytesIO

    with pytest.raises(SourceUnsupportedType):
        service.upload(
            db,
            dataset_id=dataset.id,
            original_filename="file.md",
            media_type="text/markdown",
            stream=BytesIO(b"data"),
        )


def test_duplicate_revalidates_existing_file_integrity(db, tmp_path) -> None:
    dataset = DatasetService.create(db, name="duplicate-integrity")
    service = SourceService(LocalSourceStorage(tmp_path / "rag-dup"), max_source_bytes=1024)
    from io import BytesIO

    first = service.upload(
        db,
        dataset_id=dataset.id,
        original_filename="book.txt",
        media_type="text/plain",
        stream=BytesIO(TXT_BYTES),
    )
    source = db.get(RagSource, first.source.id)
    assert source is not None
    service.storage._path(source.storage_key).write_bytes(b"corrupt")
    with pytest.raises(SourceHashMismatch):
        service.upload(
            db,
            dataset_id=dataset.id,
            original_filename="book-copy.txt",
            media_type="text/plain",
            stream=BytesIO(TXT_BYTES),
        )
    assert db.query(RagSource).filter_by(dataset_id=dataset.id).count() == 1
    assert db.get(RagSource, source.id) is not None


def test_content_signature_validation(client) -> None:
    dataset_id = _create_dataset(client)
    bad_pdf = _upload(client, dataset_id, "bad.pdf", b"not a pdf", "application/pdf")
    assert bad_pdf.status_code == 422
    assert bad_pdf.json()["code"] == "RAG_SOURCE_CONTENT_INVALID"

    bad_txt = _upload(client, dataset_id, "bad.txt", b"binary\x00text", "text/plain")
    assert bad_txt.status_code == 422
    assert bad_txt.json()["code"] == "RAG_SOURCE_CONTENT_INVALID"


def test_commit_success_does_not_require_refresh(db, tmp_path, monkeypatch) -> None:
    dataset = DatasetService.create(db, name="no-refresh")
    service = SourceService(LocalSourceStorage(tmp_path / "rag-refresh"), max_source_bytes=1024)
    from io import BytesIO

    def fail_refresh(*_args, **_kwargs):
        raise RuntimeError("refresh should not be required after commit")

    monkeypatch.setattr(db, "refresh", fail_refresh)
    result = service.upload(
        db,
        dataset_id=dataset.id,
        original_filename="book.txt",
        media_type="text/plain",
        stream=BytesIO(TXT_BYTES),
    )
    assert result.created is True
    assert db.get(RagSource, result.source.id) is not None


def test_storage_commit_cleans_final_file_on_directory_fsync_failure(db, tmp_path, monkeypatch) -> None:
    import os

    storage = LocalSourceStorage(tmp_path / "rag-fsync")
    from io import BytesIO

    staged = storage.stage_stream(BytesIO(TXT_BYTES), max_bytes=1024)
    key = "datasets/rdst_test/sources/rsrc_test.txt"

    def fail_fsync(_fd):
        raise OSError("simulated directory fsync failure")

    monkeypatch.setattr(os, "fsync", fail_fsync)
    with pytest.raises(SourceStorageError):
        storage.commit(staged, key)

    assert not storage._path(key).exists()
    assert not staged.temp_path.exists()
    assert not any(path.is_file() for path in storage.root.rglob("*"))
