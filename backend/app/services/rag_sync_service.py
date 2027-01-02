"""RAG index reconciliation, auditing and safe document re-indexing."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId

from app.core.config import settings
from app.repositories.document_repository import documents_collection
from app.integrations.chroma_integration import get_document_collection

BACKEND_DIR = Path(__file__).resolve().parents[2]
RAG_DOCUMENTS_DIR = (BACKEND_DIR / settings.RAG_DOCUMENTS_DIR).resolve()
logger = logging.getLogger(__name__)


class RAGIndexConflict(RuntimeError):
    """Raised when another operation already owns a document index."""


def _safe_source_path(relative_path: str | None) -> Path | None:
    """Resolve a retained source file while preventing paths outside RAG storage."""
    if not relative_path:
        return None
    candidate = (BACKEND_DIR / relative_path).resolve()
    if not candidate.is_relative_to(RAG_DOCUMENTS_DIR):
        return None
    return candidate


def reconcile_rag_documents(batch_size: int = 1000, dry_run: bool = False) -> dict[str, int | bool]:
    """Find orphaned chunks/files and optionally remove them.

    Records without document ownership metadata are deliberately preserved.
    """
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer.")

    mongo_documents = list(documents_collection.find({}, {"_id": 1, "file_path": 1}))
    existing_document_ids = {str(document["_id"]) for document in mongo_documents}
    referenced_files = set()
    for document in mongo_documents:
        stored_path = _safe_source_path(document.get("file_path"))
        if stored_path is not None:
            referenced_files.add(stored_path)

    orphaned_files = []
    if RAG_DOCUMENTS_DIR.exists():
        for stored_path in RAG_DOCUMENTS_DIR.iterdir():
            if stored_path.is_file() and stored_path.resolve() not in referenced_files:
                orphaned_files.append(stored_path)

    collection = get_document_collection()
    offset = 0
    scanned_chunks = 0
    orphaned_chunk_ids: list[str] = []
    while True:
        result = collection.get(limit=batch_size, offset=offset, include=["metadatas"])
        ids = result.get("ids") or []
        metadatas = result.get("metadatas") or []
        if not ids:
            break
        scanned_chunks += len(ids)
        for chunk_id, metadata in zip(ids, metadatas):
            document_id = (metadata or {}).get("document_id")
            if document_id is not None and str(document_id) not in existing_document_ids:
                orphaned_chunk_ids.append(chunk_id)
        offset += len(ids)
        if len(ids) < batch_size:
            break

    deleted_chunks = 0
    deleted_files = 0
    if not dry_run:
        for start in range(0, len(orphaned_chunk_ids), batch_size):
            chunk_batch = orphaned_chunk_ids[start:start + batch_size]
            collection.delete(ids=chunk_batch)
            deleted_chunks += len(chunk_batch)
        for stored_path in orphaned_files:
            try:
                stored_path.unlink()
                deleted_files += 1
            except OSError:
                logger.exception("Unable to remove orphaned RAG document file: %s", stored_path)

    return {
        "success": True,
        "dry_run": dry_run,
        "mongo_documents": len(existing_document_ids),
        "orphaned_files_found": len(orphaned_files),
        "orphaned_files_deleted": deleted_files,
        "scanned_chunks": scanned_chunks,
        "orphaned_chunks_found": len(orphaned_chunk_ids),
        "orphaned_chunks_deleted": deleted_chunks,
    }


def audit_rag_indexing(
    limit: int = 100,
    offset: int = 0,
    status_filter: str | None = None,
) -> dict:
    """Audit source files and exact expected Chroma chunk IDs for a page of documents."""
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    if offset < 0:
        raise ValueError("offset cannot be negative.")

    query = {"status": status_filter} if status_filter else {}
    total_documents = documents_collection.count_documents(query)
    documents = list(
        documents_collection.find(query)
        .sort("_id", 1)
        .skip(offset)
        .limit(limit)
    )
    collection = get_document_collection()
    issues = []

    for document in documents:
        document_id = str(document["_id"])
        source_path = _safe_source_path(document.get("file_path"))
        file_exists = bool(source_path and source_path.is_file())
        indexed = collection.get(
            where={"document_id": document_id},
            include=["metadatas"],
        )
        indexed_ids = set(indexed.get("ids") or [])
        expected_count = max(0, int(document.get("total_chunks") or 0))
        expected_ids = {f"{document_id}_{index}" for index in range(expected_count)}
        missing_ids = sorted(expected_ids - indexed_ids)
        unexpected_ids = sorted(indexed_ids - expected_ids)
        status_value = document.get("status", "unknown")
        reasons = []
        if not file_exists:
            reasons.append("source_file_missing")
        if status_value != "completed":
            reasons.append(f"status_{status_value}")
        if len(indexed_ids) != expected_count:
            reasons.append("chunk_count_mismatch")
        if missing_ids:
            reasons.append("missing_chunk_ids")
        if unexpected_ids:
            reasons.append("unexpected_chunk_ids")
        if reasons:
            issues.append({
                "document_id": document_id,
                "filename": document.get("filename"),
                "status": status_value,
                "expected_chunks": expected_count,
                "indexed_chunks": len(indexed_ids),
                "source_file_exists": file_exists,
                "missing_chunk_ids": missing_ids[:50],
                "unexpected_chunk_ids": unexpected_ids[:50],
                "issues": reasons,
            })

    return {
        "success": True,
        "documents_total": total_documents,
        "documents_audited": len(documents),
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(documents) < total_documents,
        "documents_with_issues": len(issues),
        "issues": issues,
        "note": "Read-only audit. Re-index only documents with a valid retained source file.",
    }


def reindex_rag_document(document_id: str) -> dict:
    """Rebuild one document's vectors, preventing concurrent processing of the same record."""
    if not ObjectId.is_valid(document_id):
        raise ValueError("Invalid document ID.")

    from app.services.document_service import extract_document_units, create_text_chunks
    from app.integrations.embedding_integration import generate_embeddings
    from app.integrations.chroma_integration import add_document_chunks

    object_id = ObjectId(document_id)
    document = documents_collection.find_one({"_id": object_id})
    if not document:
        raise ValueError("Document not found.")

    source_path = _safe_source_path(document.get("file_path"))
    if source_path is None or not source_path.is_file():
        raise ValueError("The original source file is missing or its stored path is invalid.")

    now = datetime.now(timezone.utc)
    claimed = documents_collection.update_one(
        {
            "_id": object_id,
            "status": {"$nin": ["processing", "reindexing", "deleting"]},
        },
        {"$set": {"status": "reindexing", "updated_at": now}},
    )
    if claimed.modified_count != 1:
        raise RAGIndexConflict("Document is already being processed or deleted. Retry after its current operation finishes.")

    try:
        file_content = source_path.read_bytes()
        filename = document.get("filename") or source_path.name
        file_type = (document.get("file_type") or source_path.suffix.lstrip(".")).lower()
        units, total_pages = extract_document_units(file_content, filename)
        chunks = create_text_chunks(units, file_type)
        if not chunks:
            raise ValueError("No readable chunks were generated from the source file.")

        texts = [chunk["content"] for chunk in chunks]
        metadata = []
        for chunk in chunks:
            item = dict(chunk.get("metadata") or {})
            item.update({
                "file_type": file_type,
                "course_id": document.get("course_id"),
                "uploaded_by": document.get("uploaded_by"),
            })
            metadata.append(item)

        embeddings = generate_embeddings(texts)
        if len(embeddings) != len(texts):
            raise RuntimeError("Embedding service returned an unexpected number of vectors.")

        # Stable IDs make the upsert idempotent. Stale IDs are removed only
        # after the complete replacement batch has been stored successfully.
        add_document_chunks(
            document_id=document_id,
            filename=filename,
            chunks=texts,
            embeddings=embeddings,
            chunk_metadata=metadata,
        )

        collection = get_document_collection()
        current = collection.get(where={"document_id": document_id}, include=[])
        current_ids = current.get("ids") or []
        expected_ids = {f"{document_id}_{index}" for index in range(len(texts))}
        stale_ids = [chunk_id for chunk_id in current_ids if chunk_id not in expected_ids]
        if stale_ids:
            collection.delete(ids=stale_ids)

        completed = documents_collection.update_one(
            {"_id": object_id, "status": "reindexing"},
            {"$set": {
                "status": "completed",
                "total_chunks": len(texts),
                "total_pages": total_pages,
                "updated_at": datetime.now(timezone.utc),
                "error_message": None,
            }},
        )
        if completed.modified_count != 1:
            raise RuntimeError("Index was rebuilt but document metadata could not be finalized.")
        return {
            "success": True,
            "document_id": document_id,
            "filename": filename,
            "total_chunks": len(texts),
            "total_pages": total_pages,
            "message": "Document index rebuilt successfully.",
        }
    except Exception as error:
        documents_collection.update_one(
            {"_id": object_id, "status": "reindexing"},
            {"$set": {
                "status": "failed",
                "error_message": str(error)[:1000],
                "updated_at": datetime.now(timezone.utc),
            }},
        )
        logger.exception("RAG reindex failed for document %s", document_id)
        raise
