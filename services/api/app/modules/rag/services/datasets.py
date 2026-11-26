"""M03 Dataset service."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.rag.errors import PaginationInvalid
from app.modules.rag.models import RagDataset
from app.modules.rag.schemas import DatasetDTO, DatasetList, dataset_dto
from app.modules.rag.services import require_clean_session


def _pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 100:
        raise PaginationInvalid("limit must be between 1 and 100")
    if offset < 0:
        raise PaginationInvalid("offset must be non-negative")


class DatasetService:
    @staticmethod
    def create(session: Session, *, name: str, description: str = "") -> DatasetDTO:
        require_clean_session(session)
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("dataset name is required")
        dataset = RagDataset(name=clean_name, description=description)
        session.add(dataset)
        session.commit()
        session.refresh(dataset)
        return dataset_dto(dataset)

    @staticmethod
    def get(session: Session, dataset_id: str) -> DatasetDTO | None:
        dataset = session.get(RagDataset, dataset_id)
        return dataset_dto(dataset) if dataset is not None else None

    @staticmethod
    def list(session: Session, *, limit: int = 50, offset: int = 0) -> DatasetList:
        _pagination(limit, offset)
        total = int(session.scalar(select(func.count()).select_from(RagDataset)) or 0)
        rows = tuple(
            session.scalars(
                select(RagDataset)
                .order_by(RagDataset.created_at.desc(), RagDataset.id.desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return DatasetList(
            items=tuple(dataset_dto(row) for row in rows),
            total=total,
            limit=limit,
            offset=offset,
        )
