"""Startup reconciliation between MongoDB document metadata and ChromaDB chunks."""

import logging
from pathlib import Path

from app.core.config import settings

from app.repositories.document_repository import documents_collection
from app.integrations.chroma_integration import get_document_collection

BACKEND_DIR = Path(__file__).resolve().parents[2]
RAG_DOCUMENTS_DIR = BACKEND_DIR / settings.RAG_DOCUMENTS_DIR

logger = logging.getLogger(__name__)


def reconcile_rag_documents(batch_size: int = 1000) -> dict[str, int]:
    """Remove ChromaDB chunks whose parent document no longer exists in MongoDB.

    Chroma records without a usable document_id are left untouched so this
    cleanup never deletes records whose ownership cannot be established.
    """
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer.")

    # MongoDB is the source of truth for which uploaded documents exist.
    mongo_documents = list(documents_collection.find({}, {"_id": 1, "file_path": 1}))
    existing_document_ids = {str(document["_id"]) for document in mongo_documents}
    referenced_files = set()
    for document in mongo_documents:
        relative_path = document.get("file_path")
        if not relative_path:
            continue
        stored_path = (BACKEND_DIR / relative_path).resolve()
        if stored_path.is_relative_to(RAG_DOCUMENTS_DIR.resolve()):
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
        result = collection.get(
            limit=batch_size,
            offset=offset,
            include=["metadatas"],
        )
        ids = result.get("ids") or []
        metadatas = result.get("metadatas") or []

        if not ids:
            break

        scanned_chunks += len(ids)
        for chunk_id, metadata in zip(ids, metadatas):
            metadata = metadata or {}
            document_id = metadata.get("document_id")
            if document_id is not None and str(document_id) not in existing_document_ids:
                orphaned_chunk_ids.append(chunk_id)

        offset += len(ids)
        if len(ids) < batch_size:
            break

    # Delete in batches to avoid oversized Chroma requests.
    deleted_chunks = 0
    for start in range(0, len(orphaned_chunk_ids), batch_size):
        chunk_batch = orphaned_chunk_ids[start:start + batch_size]
        collection.delete(ids=chunk_batch)
        deleted_chunks += len(chunk_batch)

    deleted_files = 0
    for stored_path in orphaned_files:
        try:
            stored_path.unlink()
            deleted_files += 1
        except OSError:
            logger.exception("Unable to remove orphaned RAG document file: %s", stored_path)

    result = {
        "mongo_documents": len(existing_document_ids),
        "orphaned_files_found": len(orphaned_files),
        "orphaned_files_deleted": deleted_files,
        "scanned_chunks": scanned_chunks,
        "orphaned_chunks_found": len(orphaned_chunk_ids),
        "orphaned_chunks_deleted": deleted_chunks,
    }
    logger.info(
        "RAG startup reconciliation completed: MongoDB documents=%s, "
        "ChromaDB chunks scanned=%s, orphaned chunks deleted=%s, orphaned files deleted=%s",
        result["mongo_documents"],
        result["scanned_chunks"],
        result["orphaned_chunks_deleted"],
        result["orphaned_files_deleted"],
    )
    return result
