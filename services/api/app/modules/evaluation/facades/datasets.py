"""M06 Dataset facade for the B2 Source upload product surface.

M06 composes M03 public dataset/source services.  It does not import M03 ORM
models and never writes Source rows directly.
"""

from __future__ import annotations

from typing import BinaryIO
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modules.rag.errors import DatasetNotFound
from app.modules.rag.schemas import DatasetDTO, DatasetList, SourceDTO, SourceUploadResult
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.sources import SourceService
from app.modules.rag.storage import LocalSourceStorage
from app.core.config import get_settings


@dataclass(frozen=True)
class DatasetDetail:
    dataset: DatasetDTO
    sources: tuple[SourceDTO, ...]


class DatasetFacade:
    @staticmethod
    def create(
        session: Session, *, name: str, description: str = ""
    ) -> DatasetDTO:
        return DatasetService.create(session, name=name, description=description)

    @staticmethod
    def list(session: Session, *, limit: int = 50, offset: int = 0) -> DatasetList:
        return DatasetService.list(session, limit=limit, offset=offset)

    @staticmethod
    def detail(
        session: Session,
        *,
        dataset_id: str,
        source_service: SourceService,
    ) -> DatasetDetail:
        dataset = DatasetService.get(session, dataset_id)
        if dataset is None:
            raise DatasetNotFound(dataset_id)
        return DatasetDetail(
            dataset=dataset,
            sources=source_service.list(session, dataset_id=dataset_id),
        )

    @staticmethod
    def upload_source(
        session: Session,
        *,
        dataset_id: str,
        original_filename: str,
        media_type: str,
        stream: BinaryIO,
        source_service: SourceService,
    ) -> SourceUploadResult:
        return source_service.upload(
            session,
            dataset_id=dataset_id,
            original_filename=original_filename,
            media_type=media_type,
            stream=stream,
        )


def build_source_service() -> SourceService:
    """M06 factory for the M03 B2 source service.

    This is the composition seam used by the M01 router; M01 and M06 remain
    independent from M03 ORM internals.
    """
    settings = get_settings()
    return SourceService(
        LocalSourceStorage(settings.rag_storage_dir),
        max_source_bytes=settings.rag_max_source_bytes,
    )
