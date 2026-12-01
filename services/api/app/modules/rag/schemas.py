"""Immutable M03 DTOs used by services and tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.modules.rag.models import (
    PAGE_PARSE_STATUSES,
    PAGE_ROTATIONS,
    RagDataset,
    RagDocument,
    RagDocumentBlock,
    RagDocumentPage,
    RagDocumentSet,
    RagSource,
)


@dataclass(frozen=True)
class DatasetDTO:
    id: str
    name: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class DatasetList:
    items: tuple[DatasetDTO, ...]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class SourceDTO:
    id: str
    dataset_id: str
    original_filename: str
    media_type: str
    size_bytes: int
    sha256: str
    upload_status: str
    parse_status: str
    page_count: int | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class SourceUploadResult:
    source: SourceDTO
    duplicate: bool
    created: bool


@dataclass(frozen=True)
class DocumentSetDTO:
    id: str
    dataset_id: str
    supersedes_document_set_id: str | None
    parse_run_id: str | None
    parser_id: str | None
    parser_version: str | None
    parser_config: dict[str, Any]
    config_hash: str
    source_set_hash: str
    status: str
    source_count: int
    document_count: int
    block_count: int
    failed_source_count: int
    created_at: datetime


@dataclass(frozen=True)
class DocumentDTO:
    id: str
    document_set_id: str
    dataset_id: str
    source_id: str
    ordinal: int
    title: str | None
    text: str
    char_count: int
    page_count: int | None
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class BlockDTO:
    id: str
    document_id: str
    ordinal: int
    block_type: str
    text: str
    page_no: int | None
    char_start: int
    char_end: int
    heading_path: list[str]
    bbox: list[float] | None
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class BlockList:
    items: tuple[BlockDTO, ...]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class PageCreate:
    """Input DTO for one physical PDF page.

    Logical document pages (TXT/Markdown) must never be turned into this DTO:
    ``rag_document_pages`` stores physical pages only.
    """

    page_no: int
    char_start: int
    char_end: int
    parse_status: str
    printed_page_label: str | None = None
    width_pt: Decimal | None = None
    height_pt: Decimal | None = None
    rotation: int = 0
    warnings: list[Any] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.page_no < 1:
            raise ValueError("page_no must be >= 1")
        if self.rotation not in PAGE_ROTATIONS:
            raise ValueError(
                f"rotation must be one of {PAGE_ROTATIONS}, got {self.rotation}"
            )
        if self.char_start < 0:
            raise ValueError("page char_start must be >= 0")
        if self.char_end < self.char_start:
            raise ValueError("page char_end must be >= char_start")
        if self.parse_status not in PAGE_PARSE_STATUSES:
            raise ValueError(
                f"unsupported parse_status: {self.parse_status}"
            )
        if not isinstance(self.warnings, list):
            raise ValueError("page warnings must be a list")
        if not isinstance(self.metadata, dict):
            raise ValueError("page metadata must be a dict")
        if self.width_pt is not None and self.width_pt < 0:
            raise ValueError("width_pt must be >= 0 when present")
        if self.height_pt is not None and self.height_pt < 0:
            raise ValueError("height_pt must be >= 0 when present")


@dataclass(frozen=True)
class PageDTO:
    id: str
    document_id: str
    page_no: int
    printed_page_label: str | None
    width_pt: Decimal | None
    height_pt: Decimal | None
    rotation: int
    char_start: int
    char_end: int
    parse_status: str
    warnings: list[Any]
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class PageList:
    items: tuple[PageDTO, ...]
    total: int
    limit: int
    offset: int


def dataset_dto(model: RagDataset) -> DatasetDTO:
    return DatasetDTO(
        id=model.id,
        name=model.name,
        description=model.description,
        status=model.status,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def source_dto(model: RagSource) -> SourceDTO:
    return SourceDTO(
        id=model.id,
        dataset_id=model.dataset_id,
        original_filename=model.original_filename,
        media_type=model.media_type,
        size_bytes=model.size_bytes,
        sha256=model.sha256,
        upload_status=model.upload_status,
        parse_status=model.parse_status,
        page_count=model.page_count,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def document_set_dto(model: RagDocumentSet) -> DocumentSetDTO:
    return DocumentSetDTO(
        id=model.id,
        dataset_id=model.dataset_id,
        supersedes_document_set_id=model.supersedes_document_set_id,
        parse_run_id=model.parse_run_id,
        parser_id=model.parser_id,
        parser_version=model.parser_version,
        parser_config=model.parser_config,
        config_hash=model.config_hash,
        source_set_hash=model.source_set_hash,
        status=model.status,
        source_count=model.source_count,
        document_count=model.document_count,
        block_count=model.block_count,
        failed_source_count=model.failed_source_count,
        created_at=model.created_at,
    )


def document_dto(model: RagDocument) -> DocumentDTO:
    return DocumentDTO(
        id=model.id,
        document_set_id=model.document_set_id,
        dataset_id=model.dataset_id,
        source_id=model.source_id,
        ordinal=model.ordinal,
        title=model.title,
        text=model.text,
        char_count=model.char_count,
        page_count=model.page_count,
        metadata=model.metadata_json,
        created_at=model.created_at,
    )


def block_dto(model: RagDocumentBlock) -> BlockDTO:
    return BlockDTO(
        id=model.id,
        document_id=model.document_id,
        ordinal=model.ordinal,
        block_type=model.block_type,
        text=model.text,
        page_no=model.page_no,
        char_start=model.char_start,
        char_end=model.char_end,
        heading_path=model.heading_path,
        bbox=model.bbox,
        metadata=model.metadata_json,
        created_at=model.created_at,
    )


def page_dto(model: RagDocumentPage) -> PageDTO:
    return PageDTO(
        id=model.id,
        document_id=model.document_id,
        page_no=model.page_no,
        printed_page_label=model.printed_page_label,
        width_pt=model.width_pt,
        height_pt=model.height_pt,
        rotation=model.rotation,
        char_start=model.char_start,
        char_end=model.char_end,
        parse_status=model.parse_status,
        warnings=list(model.warnings),
        metadata=model.metadata_json,
        created_at=model.created_at,
    )
