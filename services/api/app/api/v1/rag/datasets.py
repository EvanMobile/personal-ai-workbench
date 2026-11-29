"""RAG Dataset and Source upload HTTP endpoints (B2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.v1.rag.errors import RagAPIError, to_http_error
from app.api.v1.rag.schemas import (
    DatasetCreateRequest,
    DatasetDetailSchema,
    DatasetListSchema,
    DatasetSchema,
    SourceUploadResponse,
)
from app.core.db import get_session
from app.modules.evaluation.facades.datasets import (
    DatasetFacade,
    build_source_service,
)

router = APIRouter(prefix="/datasets", tags=["rag"])


@router.get("", response_model=DatasetListSchema)
def list_datasets(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> DatasetListSchema:
    try:
        result = DatasetFacade.list(session, limit=limit, offset=offset)
    except Exception as exc:  # noqa: BLE001
        raise to_http_error(exc) from exc
    return DatasetListSchema.model_validate(result)


@router.post("", response_model=DatasetSchema, status_code=201)
def create_dataset(
    payload: DatasetCreateRequest,
    session: Session = Depends(get_session),
) -> DatasetSchema:
    try:
        result = DatasetFacade.create(
            session, name=payload.name, description=payload.description
        )
    except Exception as exc:  # noqa: BLE001
        raise to_http_error(exc) from exc
    return DatasetSchema.model_validate(result)


@router.get("/{dataset_id}", response_model=DatasetDetailSchema)
def get_dataset(
    dataset_id: str,
    session: Session = Depends(get_session),
    source_service=Depends(build_source_service),
) -> DatasetDetailSchema:
    try:
        result = DatasetFacade.detail(
            session, dataset_id=dataset_id, source_service=source_service
        )
    except Exception as exc:  # noqa: BLE001
        raise to_http_error(exc) from exc
    return DatasetDetailSchema.model_validate(result)


@router.post(
    "/{dataset_id}/sources",
    response_model=SourceUploadResponse,
    status_code=201,
)
def upload_source(
    dataset_id: str,
    response: Response,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    source_service=Depends(build_source_service),
) -> SourceUploadResponse:
    if not file.filename:
        raise RagAPIError(
            status_code=422,
            code="RAG_SOURCE_FILENAME_REQUIRED",
            message="The uploaded file must have a filename.",
        )
    try:
        result = DatasetFacade.upload_source(
            session,
            dataset_id=dataset_id,
            original_filename=file.filename,
            media_type=file.content_type or "",
            stream=file.file,
            source_service=source_service,
        )
    except Exception as exc:  # noqa: BLE001
        raise to_http_error(exc) from exc
    finally:
        file.file.close()
    response.status_code = 201 if result.created else 200
    return SourceUploadResponse.model_validate(result)
