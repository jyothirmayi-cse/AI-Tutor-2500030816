
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

import logging

from functools import lru_cache

import chromadb

from chromadb.config import Settings as ChromaSettings

from app.core.config import settings


logger = logging.getLogger(__name__)


# ============================================================
# 2. CHROMADB CONFIGURATION
# ============================================================

CHROMA_DB_PATH = settings.CHROMA_DB_PATH

COLLECTION_NAME = settings.CHROMA_COLLECTION_NAME


# Initialise the persistent ChromaDB client once.
# The same client is reused throughout the application.

chroma_client = chromadb.PersistentClient(
    path=CHROMA_DB_PATH,
    settings=ChromaSettings(
        anonymized_telemetry=False
    )
)


# ============================================================
# 3. GET OR CREATE DOCUMENT COLLECTION
# ============================================================

@lru_cache(maxsize=1)
def get_document_collection():
    """
    Creates or retrieves the persistent document collection.

    The collection is cached to avoid repeatedly requesting
    the same collection object.
    """

    try:

        collection = chroma_client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={
                "description": "AI Tutor document embeddings",
                "hnsw:space": "cosine"
            }
        )

        logger.info(
            "ChromaDB collection ready: %s",
            COLLECTION_NAME
        )

        return collection

    except Exception as error:

        logger.exception(
            "Unable to access ChromaDB collection."
        )

        raise RuntimeError(
            f"Unable to access ChromaDB collection: {error}"
        ) from error


# ============================================================
# 4. STORE DOCUMENT CHUNKS AND EMBEDDINGS
# ============================================================

def add_document_chunks(
    document_id: str,
    filename: str,
    chunks: list[str],
    embeddings: list[list[float]],
    chunk_metadata: list[dict]
):
    """
    Stores document chunks, embeddings and source metadata.

    Each chunk receives a unique ID based on its document ID
    and position within the document.
    """

    if not chunks:

        raise ValueError(
            "Document chunks cannot be empty."
        )

    if not (
        len(chunks) == len(embeddings) == len(chunk_metadata)
    ):

        raise ValueError(
            "Chunks, embeddings and metadata must have equal lengths."
        )

    try:

        collection = get_document_collection()

        # Generate stable chunk identifiers.
        ids = [
            f"{document_id}_{index}"
            for index in range(len(chunks))
        ]

        metadatas = []

        for index, source_metadata in enumerate(
            chunk_metadata
        ):

            metadata = {
                "document_id": document_id,
                "filename": filename,
                "chunk_id": ids[index]
            }

            # Add optional source information.
            optional_fields = [
                "page_number",
                "sheet_name",
                "row_number",
                "source_location",
                "file_type"
            ]

            for field in optional_fields:

                value = source_metadata.get(field)

                if value is not None:
                    metadata[field] = value

            metadatas.append(metadata)

        # Store vectors and their corresponding source data.
        collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas
        )

        logger.info(
            "Stored %s chunks for document %s",
            len(chunks),
            document_id
        )

        return {
            "success": True,
            "document_id": document_id,
            "total_chunks": len(chunks)
        }

    except Exception as error:

        logger.exception(
            "Unable to store document chunks."
        )

        raise RuntimeError(
            f"Unable to store document chunks: {error}"
        ) from error


# ============================================================
# 5. SEARCH SIMILAR DOCUMENT CHUNKS
# ============================================================

def search_similar_chunks(
    query_embedding: list[float],
    top_k: int = 3,
    document_id: str = None
):
    """
    Retrieves semantically relevant document chunks.

    An optional document ID restricts retrieval to one document.

    Performance improvement:
    Removed the preliminary collection.count() operation.

    ChromaDB directly performs similarity retrieval and applies
    the optional document filter through its query operation.
    """

    if top_k < 1:

        raise ValueError(
            "top_k must be greater than zero."
        )

    if not query_embedding:

        raise ValueError(
            "Query embedding cannot be empty."
        )

    try:

        collection = get_document_collection()

        # Build optional document filter.
        where_filter = None

        if document_id:

            where_filter = {
                "document_id": document_id
            }

        # Retrieve relevant chunks directly.
        # ChromaDB returns available matching results without
        # requiring a separate collection.count() operation.
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        retrieved_chunks = []

        documents = results.get(
            "documents", [[]]
        )[0] or []

        metadatas = results.get(
            "metadatas", [[]]
        )[0] or []

        distances = results.get(
            "distances", [[]]
        )[0] or []

        for content, metadata, distance in zip(
            documents,
            metadatas,
            distances
        ):

            # Convert cosine distance into a similarity score.
            similarity_score = round(
                1 - float(distance),
                4
            )

            retrieved_chunks.append({

                "document_id": metadata.get("document_id"),

                "filename": metadata.get("filename"),

                "chunk_id": metadata.get("chunk_id"),

                "page_number": metadata.get("page_number"),

                "sheet_name": metadata.get("sheet_name"),

                "row_number": metadata.get("row_number"),

                "source_location": metadata.get("source_location"),

                "file_type": metadata.get("file_type"),

                "content": content,

                "similarity_score": similarity_score,

                "semantic_score": similarity_score
            })

        return retrieved_chunks

    except Exception as error:

        logger.exception(
            "Document similarity search failed."
        )

        raise RuntimeError(
            f"Document similarity search failed: {error}"
        ) from error


# ============================================================
# 6. DELETE DOCUMENT VECTORS
# ============================================================

def delete_document_vectors(document_id: str):
    """
    Deletes all stored chunks associated with a document ID.
    """

    try:

        collection = get_document_collection()

        collection.delete(
            where={
                "document_id": document_id
            }
        )

        logger.info(
            "Deleted vectors for document %s",
            document_id
        )

        return {
            "success": True,
            "document_id": document_id,
            "message": "Document vectors deleted successfully."
        }

    except Exception as error:

        logger.exception(
            "Unable to delete document vectors."
        )

        raise RuntimeError(
            f"Unable to delete document vectors: {error}"
        ) from error


# ============================================================
# 7. GET COLLECTION INFORMATION
# ============================================================

def get_collection_info():
    """
    Returns basic information about the ChromaDB collection.
    """

    try:

        collection = get_document_collection()

        return {
            "collection_name": COLLECTION_NAME,
            "total_chunks": collection.count(),
            "storage_path": CHROMA_DB_PATH
        }

    except Exception as error:

        raise RuntimeError(
            f"Unable to retrieve collection information: {error}"
        ) from error
