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



def audit_rag_indexing() -> dict:
    """Compare MongoDB document metadata and source files with ChromaDB index counts."""
    documents = list(documents_collection.find({}))
    collection = get_document_collection()
    issues = []
    audited = 0

    for document in documents:
        document_id = str(document["_id"])
        audited += 1
        relative_path = document.get("file_path")
        file_exists = False
        if relative_path:
            source_path = (BACKEND_DIR / relative_path).resolve()
            file_exists = (
                source_path.is_relative_to(RAG_DOCUMENTS_DIR.resolve())
                and source_path.is_file()
            )

        indexed = collection.get(
            where={"document_id": document_id},
            include=[],
        )
        indexed_count = len(indexed.get("ids") or [])
        expected_count = int(document.get("total_chunks") or 0)
        status_value = document.get("status", "unknown")
        reasons = []
        if not file_exists:
            reasons.append("source_file_missing")
        if status_value != "completed":
            reasons.append(f"status_{status_value}")
        if indexed_count != expected_count:
            reasons.append("chunk_count_mismatch")
        if reasons:
            issues.append({
                "document_id": document_id,
                "filename": document.get("filename"),
                "status": status_value,
                "expected_chunks": expected_count,
                "indexed_chunks": indexed_count,
                "source_file_exists": file_exists,
                "issues": reasons,
            })

    return {
        "success": True,
        "documents_audited": audited,
        "documents_with_issues": len(issues),
        "issues": issues,
        "note": "Audit is read-only. Use the reindex endpoint for recoverable documents with an intact source file.",
    }


def reindex_rag_document(document_id: str) -> dict:
    """Rebuild one document's vectors from its retained source file, idempotently."""
    from app.services.document_service import extract_document_units, create_text_chunks
    from app.integrations.embedding_integration import generate_embeddings
    from app.integrations.chroma_integration import add_document_chunks

    document = documents_collection.find_one({"_id": __import__("bson").ObjectId(document_id)})
    if not document:
        raise ValueError("Document not found.")

    relative_path = document.get("file_path")
    if not relative_path:
        raise ValueError("The original source file path is not available; this document cannot be reindexed.")

    source_path = (BACKEND_DIR / relative_path).resolve()
    if not source_path.is_relative_to(RAG_DOCUMENTS_DIR.resolve()) or not source_path.is_file():
        raise ValueError("The original source file is missing or its stored path is invalid.")

    update = documents_collection.update_one(
        {"_id": document["_id"]},
        {"$set": {"status": "processing", "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)}},
    )
    if update.matched_count == 0:
        raise RuntimeError("Unable to mark document for reindexing.")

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

        documents_collection.update_one(
            {"_id": document["_id"]},
            {"$set": {
                "status": "completed",
                "total_chunks": len(texts),
                "total_pages": total_pages,
                "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
                "error_message": None,
            }},
        )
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
            {"_id": document["_id"]},
            {"$set": {
                "status": "failed",
                "error_message": str(error)[:1000],
                "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            }},
        )
        logger.exception("RAG reindex failed for document %s", document_id)
        raise
