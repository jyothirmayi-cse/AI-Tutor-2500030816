"""Startup reconciliation between MongoDB document metadata and ChromaDB chunks."""

import logging

from app.repositories.document_repository import documents_collection
from app.integrations.chroma_integration import get_document_collection

logger = logging.getLogger(__name__)


def reconcile_rag_documents(batch_size: int = 1000) -> dict[str, int]:
    """Remove ChromaDB chunks whose parent document no longer exists in MongoDB.

    Chroma records without a usable document_id are left untouched so this
    cleanup never deletes records whose ownership cannot be established.
    """
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer.")

    # MongoDB is the source of truth for which uploaded documents exist.
    existing_document_ids = {
        str(document_id)
        for document_id in documents_collection.distinct("_id")
    }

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

    result = {
        "mongo_documents": len(existing_document_ids),
        "scanned_chunks": scanned_chunks,
        "orphaned_chunks_found": len(orphaned_chunk_ids),
        "orphaned_chunks_deleted": deleted_chunks,
    }
    logger.info(
        "RAG startup reconciliation completed: MongoDB documents=%s, "
        "ChromaDB chunks scanned=%s, orphaned chunks deleted=%s",
        result["mongo_documents"],
        result["scanned_chunks"],
        result["orphaned_chunks_deleted"],
    )
    return result
