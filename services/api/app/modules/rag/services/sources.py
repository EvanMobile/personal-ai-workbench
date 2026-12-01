"""M03 B2 Source upload and local-storage service."""

from __future__ import annotations

from typing import BinaryIO
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.utils import new_id, utcnow
from app.modules.rag.errors import (
    DatasetNotFound,
    DatasetNotWritable,
    SourceEmpty,
    SourceContentInvalid,
    SourceFileMissing,
    SourceHashMismatch,
    SourceNotFound,
    SourcePersistenceError,
    SourceStorageError,
    SourceTooLarge,
    SourceUnsupportedType,
)
from app.modules.rag.models import RagDataset, RagSource
from app.modules.rag.schemas import SourceDTO, SourceUploadResult, source_dto
from app.modules.rag.services import require_clean_session
from app.modules.rag.snapshot import (
    VerifiedSourceSnapshot,
    verified_snapshot_from_source,
)
from app.modules.rag.storage import LocalSourceStorage

SUPPORTED_SUFFIXES = {".pdf": "application/pdf", ".txt": "text/plain"}
WRITABLE_DATASET_STATUSES = frozenset({"draft", "ingesting"})


class SourceService:
    def __init__(
        self,
        storage: LocalSourceStorage,
        *,
        max_source_bytes: int,
    ) -> None:
        self.storage = storage
        self.max_source_bytes = max_source_bytes

    @staticmethod
    def _suffix(filename: str) -> str:
        return Path(filename).suffix.lower()

    def _source_key(self, dataset_id: str, source_id: str, suffix: str) -> str:
        return f"datasets/{dataset_id}/sources/{source_id}{suffix}"

    def _validate_content(self, staged, suffix: str) -> None:
        with staged.temp_path.open("rb") as handle:
            prefix = handle.read(1024)
        if suffix == ".pdf" and not prefix.startswith(b"%PDF-"):
            raise SourceContentInvalid("PDF header not found")
        if suffix == ".txt" and b"\x00" in prefix:
            raise SourceContentInvalid("TXT contains binary NUL bytes")

    def _verify_stored_source(self, source: RagSource) -> None:
        key = source.storage_key
        if not self.storage.exists(key):
            raise SourceFileMissing(source.id)
        if self.storage.size(key) != source.size_bytes:
            raise SourceHashMismatch(source.id)
        if self.storage.sha256(key) != source.sha256:
            raise SourceHashMismatch(source.id)

    @staticmethod
    def _existing_same_hash(
        session: Session, *, dataset_id: str, sha256: str
    ) -> RagSource | None:
        return session.scalar(
            select(RagSource).where(
                RagSource.dataset_id == dataset_id,
                RagSource.sha256 == sha256,
            )
        )

    def upload(
        self,
        session: Session,
        *,
        dataset_id: str,
        original_filename: str,
        media_type: str,
        stream: BinaryIO,
    ) -> SourceUploadResult:
        require_clean_session(session)
        dataset = session.get(RagDataset, dataset_id)
        if dataset is None:
            raise DatasetNotFound(dataset_id)
        if dataset.status not in WRITABLE_DATASET_STATUSES:
            raise DatasetNotWritable(
                f"Dataset {dataset_id} status {dataset.status!r} does not allow new sources"
            )

        suffix = self._suffix(original_filename)
        expected_media_type = SUPPORTED_SUFFIXES.get(suffix)
        if expected_media_type is None:
            raise SourceUnsupportedType(original_filename)
        normalized_media_type = media_type.split(";", 1)[0].strip().lower()
        if normalized_media_type not in {
            expected_media_type,
            "application/octet-stream",
            "",
        }:
            raise SourceUnsupportedType(media_type)

        staged = self.storage.stage_stream(stream, max_bytes=self.max_source_bytes)
        try:
            if staged.size_bytes == 0:
                raise SourceEmpty(original_filename)
            existing = self._existing_same_hash(
                session, dataset_id=dataset_id, sha256=staged.sha256
            )
            self._validate_content(staged, suffix)
            if existing is not None:
                self._verify_stored_source(existing)
                self.storage.discard(staged)
                return SourceUploadResult(
                    source=source_dto(existing), duplicate=True, created=False
                )

            source_id = new_id("rsrc")
            storage_key = self._source_key(dataset_id, source_id, suffix)
            try:
                self.storage.commit(staged, storage_key)
            except SourceStorageError:
                self.storage.discard(staged)
                raise

            source = RagSource(
                id=source_id,
                dataset_id=dataset_id,
                original_filename=original_filename,
                storage_key=storage_key,
                media_type=expected_media_type,
                size_bytes=staged.size_bytes,
                sha256=staged.sha256,
                upload_status="stored",
                parse_status="not_started",
                metadata_json={"extension": suffix},
                updated_at=utcnow(),
            )
            session.add(source)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                # A concurrent identical upload may have won the unique
                # (dataset_id, sha256) race.  Do not expose a second Source.
                existing = self._existing_same_hash(
                    session, dataset_id=dataset_id, sha256=staged.sha256
                )
                self._delete_if_unreferenced(session, storage_key)
                if existing is not None:
                    return SourceUploadResult(
                        source=source_dto(existing), duplicate=True, created=False
                    )
                raise SourcePersistenceError("failed to persist source metadata") from exc
            except Exception as exc:
                session.rollback()
                self._delete_if_unreferenced(session, storage_key)
                raise SourcePersistenceError("failed to persist source metadata") from exc
            # The row is committed; do not make the request fail by adding a
            # non-essential post-commit refresh.  SourceDTO reads the values
            # populated by the INSERT/defaults.
            return SourceUploadResult(
                source=source_dto(source), duplicate=False, created=True
            )
        except SourceTooLarge:
            self.storage.discard(staged)
            raise
        except Exception:
            self.storage.discard(staged)
            raise

    def _delete_if_unreferenced(self, session: Session, storage_key: str) -> None:
        referenced = session.scalar(
            select(RagSource.id).where(RagSource.storage_key == storage_key)
        )
        if referenced is None:
            try:
                self.storage.delete(storage_key)
            except SourceStorageError:
                # The DB failure remains the primary error.  A leftover file
                # is recoverable by a later storage audit.
                pass

    def get(self, session: Session, source_id: str) -> SourceDTO:
        source = session.get(RagSource, source_id)
        if source is None:
            raise SourceNotFound(source_id)
        return source_dto(source)

    def list(self, session: Session, *, dataset_id: str) -> tuple[SourceDTO, ...]:
        rows = tuple(
            session.scalars(
                select(RagSource)
                .where(RagSource.dataset_id == dataset_id)
                .order_by(RagSource.created_at.desc(), RagSource.id.desc())
            ).all()
        )
        return tuple(source_dto(row) for row in rows)

    def read_verified(self, session: Session, source_id: str) -> bytes:
        source = session.get(RagSource, source_id)
        if source is None:
            raise SourceNotFound(source_id)
        self._verify_stored_source(source)
        return self.storage.read_bytes(source.storage_key)

    def open_verified_snapshot(
        self, session: Session, source_id: str
    ) -> VerifiedSourceSnapshot:
        """Return the verified, immutable bytes the Parser must consume.

        Unlike :meth:`read_verified`, this reads the stored file once and hashes
        those exact bytes, so there is no verify-then-reread TOCTOU window.
        """

        source = session.get(RagSource, source_id)
        if source is None:
            raise SourceNotFound(source_id)
        if source.size_bytes > self.max_source_bytes:
            raise SourceTooLarge(
                f"source exceeds the {self.max_source_bytes} byte snapshot limit"
            )
        return verified_snapshot_from_source(
            source, self.storage, max_bytes=self.max_source_bytes
        )
