
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from typing import List

from fastapi import APIRouter, UploadFile, File, Query

from app.schemas.document_schema import RAGQuestionRequest

from app.controllers.document_controller import (
    upload_documents_controller,
    get_document_controller,
    get_documents_controller,
    delete_document_controller,
    ask_document_question_controller,
    get_document_rag_conversations_controller,
    get_document_rag_messages_controller,
)


# ============================================================
# 2. DOCUMENT ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/documents",
    tags=["Documents and RAG"]
)


# ============================================================
# 3. UPLOAD AND PROCESS DOCUMENTS
# ============================================================

@router.post(
    "/upload",
    summary="Upload and process documents",
    description=(
        "Upload between 1 and 5 documents in one request. "
        "Supported formats: PDF, DOCX, TXT, CSV and XLSX. "
        "Each file is processed independently and receives its own document ID. "
        "The response contains an individual success or failure result for every file."
    )
)
async def upload_documents(
    files: List[UploadFile] = File(
        ...,
        description=(
            "Select between 1 and 5 files. "
            "Supported formats: PDF, DOCX, TXT, CSV and XLSX."
        )
    )
):
    return await upload_documents_controller(files)


# ============================================================
# 4. GET ALL DOCUMENT RAG CONVERSATIONS FOR A USER
# ============================================================

@router.get(
    "/conversations/{user_id}",
    summary="Get Document RAG conversation history",
    description=(
        "Retrieves all Document RAG conversations belonging to "
        "the specified user. Normal AI Tutor chat conversations "
        "are excluded."
    )
)
def get_document_rag_conversations(
    user_id: str
):
    return get_document_rag_conversations_controller(
        user_id=user_id
    )


# ============================================================
# 5. GET MESSAGES FROM A DOCUMENT RAG CONVERSATION
# ============================================================

@router.get(
    "/conversations/{conversation_id}/messages",
    summary="Get Document RAG conversation messages",
    description=(
        "Retrieves all user and assistant messages from a "
        "Document RAG conversation. The user_id query parameter "
        "is required to validate conversation ownership. "
        "Retrieved source references are included in assistant messages."
    )
)
def get_document_rag_messages(
    conversation_id: str,
    user_id: str = Query(
        ...,
        description="User ID who owns the conversation."
    )
):
    return get_document_rag_messages_controller(
        conversation_id=conversation_id,
        user_id=user_id
    )


# ============================================================
# 6. GET ALL UPLOADED DOCUMENTS
# ============================================================

@router.get(
    "/",
    summary="Get all uploaded documents",
    description="Retrieves the metadata of all uploaded documents."
)
def get_all_documents():

    return get_documents_controller()


# ============================================================
# 7. GET DOCUMENT DETAILS
# ============================================================

@router.get(
    "/{document_id}",
    summary="Get document details",
    description="Retrieves details of a document using its document ID."
)
def get_document(document_id: str):

    return get_document_controller(
        document_id
    )


# ============================================================
# 8. DELETE DOCUMENT
# ============================================================

@router.delete(
    "/{document_id}",
    summary="Delete a document",
    description=(
        "Deletes the document, its stored file "
        "and associated vector embeddings."
    )
)
def delete_document(document_id: str):

    return delete_document_controller(
        document_id
    )


# ============================================================
# 9. ASK QUESTIONS USING DOCUMENT RAG
# ============================================================

@router.post(
    "/ask",
    summary="Ask a question using Document RAG",
    description=(
        "Retrieves relevant chunks from uploaded documents "
        "and generates an answer using the configured LLM provider. "
        "The user ID is required. An optional conversation ID "
        "continues an existing Document RAG conversation. "
        "If no conversation ID is supplied, a new conversation is created."
    )
)
def ask_question(
    request: RAGQuestionRequest
):

    return ask_document_question_controller(
        request
    )
