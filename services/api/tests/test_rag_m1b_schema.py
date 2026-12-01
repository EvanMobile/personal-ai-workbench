"""B1 schema, constraint, and single-migration contracts."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.db import engine
from app.modules.evaluation.models import RagDossier, RagDossierDataset
from app.modules.rag.models import (
    RagDataset,
    RagDocument,
    RagDocumentBlock,
    RagDocumentPage,
    RagDocumentSet,
    RagSource,
)

B1_TABLES = {
    "rag_datasets",
    "rag_sources",
    "rag_document_sets",
    "rag_documents",
    "rag_document_blocks",
    "rag_dossier_datasets",
}

B3_A2_REVISION = "b3a2d7c41e09"


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _make_dataset_source_document(db):
    dataset = RagDataset(id=_id("rdst"), name="schema-test")
    db.add(dataset)
    db.flush()
    source = RagSource(
        id=_id("rsrc"),
        dataset_id=dataset.id,
        original_filename="book.txt",
        storage_key="sources/book.txt",
        media_type="text/plain",
        size_bytes=12,
        sha256="a" * 64,
    )
    db.add(source)
    db.flush()
    document_set = RagDocumentSet(
        id=_id("rdset"),
        dataset_id=dataset.id,
        parser_config={},
        config_hash="b" * 64,
        source_set_hash="c" * 64,
    )
    db.add(document_set)
    db.flush()
    document = RagDocument(
        id=_id("rdoc"),
        document_set_id=document_set.id,
        dataset_id=dataset.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
        char_count=5,
    )
    db.add(document)
    db.commit()
    return dataset, source, document_set, document


def test_b1_six_tables_exist_and_m05_deferred() -> None:
    tables = set(inspect(engine).get_table_names())
    assert B1_TABLES <= tables
    assert "execution_artifacts" not in tables
    assert "execution_verifications" not in tables


def test_b1_has_exactly_one_migration_after_m1a() -> None:
    cfg = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    cfg.set_main_option(
        "script_location", str(Path(__file__).parent.parent / "migrations")
    )
    script = ScriptDirectory.from_config(cfg)
    revisions = list(script.walk_revisions("base", "heads"))
    b1 = [rev for rev in revisions if rev.down_revision == "acfc2ed0fc2e"]
    assert len(b1) == 1
    assert b1[0].revision == "8e66bec94618"

    b3_a2 = [
        rev for rev in revisions if rev.down_revision == "8e66bec94618"
    ]
    assert len(b3_a2) == 1
    assert b3_a2[0].revision == B3_A2_REVISION
    assert script.get_current_head() == B3_A2_REVISION


def test_key_unique_constraints() -> None:
    inspector = inspect(engine)

    def uniques(table: str) -> set[tuple[str, ...]]:
        return {
            tuple(item["column_names"])
            for item in inspector.get_unique_constraints(table)
        }

    assert ("dataset_id", "sha256") in uniques("rag_sources")
    assert ("storage_key",) in uniques("rag_sources")
    assert ("document_set_id", "source_id") in uniques("rag_documents")
    assert ("document_id", "ordinal") in uniques("rag_document_blocks")


def test_foreign_keys_and_restrict_actions() -> None:
    inspector = inspect(engine)

    def fks(table: str) -> dict[tuple[str, ...], dict]:
        return {
            tuple(item["constrained_columns"]): item
            for item in inspector.get_foreign_keys(table)
        }

    source_fk = fks("rag_sources")[("dataset_id",)]
    assert source_fk["referred_table"] == "rag_datasets"
    assert source_fk["options"].get("ondelete") == "RESTRICT"

    doc_fks = fks("rag_documents")
    assert doc_fks[("source_id", "dataset_id")]["referred_table"] == "rag_sources"
    assert (
        doc_fks[("document_set_id", "dataset_id")]["referred_table"]
        == "rag_document_sets"
    )

    join_fks = fks("rag_dossier_datasets")
    assert join_fks[("dossier_id",)]["options"].get("ondelete") == "CASCADE"
    assert join_fks[("dataset_id",)]["options"].get("ondelete") == "RESTRICT"


def test_source_sha_and_storage_key_are_scoped_correctly(db) -> None:
    dataset_a = RagDataset(id=_id("rdst"), name="a")
    dataset_b = RagDataset(id=_id("rdst"), name="b")
    db.add_all([dataset_a, dataset_b])
    db.flush()

    db.add(
        RagSource(
            id=_id("rsrc"),
            dataset_id=dataset_a.id,
            original_filename="a.txt",
            storage_key="sources/shared-a",
            media_type="text/plain",
            size_bytes=1,
            sha256="d" * 64,
        )
    )
    db.commit()

    with pytest.raises(IntegrityError):
        db.add(
            RagSource(
                id=_id("rsrc"),
                dataset_id=dataset_a.id,
                original_filename="a-dup.txt",
                storage_key="sources/shared-a-dup",
                media_type="text/plain",
                size_bytes=1,
                sha256="d" * 64,
            )
        )
        db.commit()
    db.rollback()

    # Same SHA256 and same storage_key across datasets: SHA is allowed, key is not.
    db.add(
        RagSource(
            id=_id("rsrc"),
            dataset_id=dataset_b.id,
            original_filename="b.txt",
            storage_key="sources/b",
            media_type="text/plain",
            size_bytes=1,
            sha256="d" * 64,
        )
    )
    db.commit()

    with pytest.raises(IntegrityError):
        db.add(
            RagSource(
                id=_id("rsrc"),
                dataset_id=dataset_b.id,
                original_filename="b2.txt",
                storage_key="sources/shared-a",
                media_type="text/plain",
                size_bytes=1,
                sha256="e" * 64,
            )
        )
        db.commit()
    db.rollback()


def test_document_one_source_per_document_set(db) -> None:
    dataset, source, document_set, _ = _make_dataset_source_document(db)
    with pytest.raises(IntegrityError):
        db.add(
            RagDocument(
                id=_id("rdoc"),
                document_set_id=document_set.id,
                dataset_id=dataset.id,
                source_id=source.id,
                ordinal=2,
                text="duplicate",
                char_count=9,
            )
        )
        db.commit()
    db.rollback()


def test_block_constraints_and_offset_text(db) -> None:
    dataset, source, document_set, document = _make_dataset_source_document(db)
    db.add(
        RagDocumentPage(
            id=_id("rdpg"),
            document_id=document.id,
            page_no=1,
            char_start=0,
            char_end=5,
            parse_status="succeeded",
            warnings=[],
            metadata_json={},
        )
    )
    db.commit()

    with pytest.raises(IntegrityError):
        db.add(
            RagDocumentBlock(
                id=_id("rblk"),
                document_id=document.id,
                ordinal=1,
                block_type="bogus",
                text="hello",
                page_no=1,
                char_start=0,
                char_end=5,
            )
        )
        db.commit()
    db.rollback()

    with pytest.raises(IntegrityError):
        db.add(
            RagDocumentBlock(
                id=_id("rblk"),
                document_id=document.id,
                ordinal=1,
                block_type="text",
                text="hello",
                page_no=1,
                char_start=5,
                char_end=3,
            )
        )
        db.commit()
    db.rollback()

    block = RagDocumentBlock(
        id=_id("rblk"),
        document_id=document.id,
        ordinal=1,
        block_type="text",
        text="hello",
        page_no=1,
        char_start=0,
        char_end=5,
    )
    db.add(block)
    db.commit()
    assert db.get(RagDocumentBlock, block.id) is not None


def test_dossier_join_cascade_keeps_dataset(db) -> None:
    dataset = RagDataset(id=_id("rdst"), name="dossier-join")
    dossier = RagDossier(id=_id("rdos"), title="dossier")
    db.add_all([dataset, dossier])
    db.flush()
    db.add(RagDossierDataset(dossier_id=dossier.id, dataset_id=dataset.id))
    db.commit()

    db.delete(dossier)
    db.commit()

    assert db.get(RagDataset, dataset.id) is not None
    assert db.get(RagDossierDataset, (dossier.id, dataset.id)) is None


def test_b1_alembic_head_is_current() -> None:
    with engine.connect() as connection:
        version = connection.scalar(text("SELECT version_num FROM alembic_version"))
    assert version == B3_A2_REVISION
