from typing import List

from fastapi import APIRouter, UploadFile, File, Query, Depends, Form, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.schemas.document_schema import RAGQuestionRequest
from app.services.rag_sync_service import (\n    RAGIndexConflict,\n    audit_rag_indexing,\n    reindex_rag_document,\n    reconcile_rag_documents,\n)
from app.controllers.document_controller import (
    upload_documents_controller,
    get_document_controller,
    get_documents_controller,
    delete_document_controller,
    ask_document_question_controller,
    get_document_rag_conversations_controller,
    get_document_rag_messages_controller,
)

router = APIRouter(prefix="/documents")


@router.get(
    "/admin/indexing/audit",
    summary="Audit RAG document indexing",
    description="Administrator-only, read-only audit of retained source files and exact expected ChromaDB chunk IDs. Supports pagination and status filtering.",
    tags=["Admin - RAG Indexing"],
)
def audit_document_indexing(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user=Depends(get_current_admin),
):
    try:
        return audit_rag_indexing(limit=limit, offset=offset, status_filter=status_filter)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.post(
    "/admin/indexing/reconcile",
    summary="Preview or clean orphaned RAG data",
    description="Administrator-only reconciliation. Defaults to dry-run; set dry_run=false to delete orphaned ChromaDB chunks and unreferenced retained files.",
    tags=["Admin - RAG Indexing"],
)
def reconcile_document_indexing(
    dry_run: bool = Query(default=True),
    current_user=Depends(get_current_admin),
):
    try:
        return reconcile_rag_documents(dry_run=dry_run)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="RAG reconciliation failed. Check backend logs.") from error


@router.post(
    "/admin/indexing/{document_id}/reindex",
    summary="Rebuild a document's RAG index",
    description="Administrator-only recovery operation. Re-extracts the retained source file, regenerates embeddings and upserts stable ChromaDB chunk IDs. Concurrent processing of the same document is rejected.",
    tags=["Admin - RAG Indexing"],
)
def reindex_document(document_id: str, current_user=Depends(get_current_admin)):
    try:
        return reindex_rag_document(document_id)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Document reindexing failed. Check backend logs and document error_message.") from error


@router.post("/upload", summary="Upload and process documents", description="Upload supported PDF, DOCX, TXT, CSV or XLSX files. The backend extracts text, creates chunks, generates embeddings and stores them for course-scoped RAG. Admins and instructors assigned to the course can upload.",
    tags=["Instructor - Documents and RAG"])
async def upload_documents(
    files: List[UploadFile] = File(...),
    course_id: str = Form(...),
    current_user=Depends(get_current_user)
):
    if current_user.get("role") not in {"admin", "instructor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin or instructor access is required.")
    return await upload_documents_controller(files, course_id=course_id, uploader=current_user)


@router.get("/conversations/{user_id}", summary="Get Document RAG conversation history", description="Provide a user ID to list that user's Document RAG conversations. Users can view their own history; admins can view any user's history.",
    tags=["Learner - Documents and RAG"])
def get_document_rag_conversations(
    user_id: str,
    current_user=Depends(get_current_user)
):
    authenticated_user_id = str(current_user["_id"])
    if user_id != authenticated_user_id and current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot access another user's conversations.")
    return get_document_rag_conversations_controller(user_id=user_id)


@router.get("/conversations/{conversation_id}/messages", summary="Get Document RAG conversation messages", description="Provide the conversation ID and its owner's user ID to retrieve messages and source references. Users can view their own conversation; admins can view any user's conversation.",
    tags=["Learner - Documents and RAG"])
def get_document_rag_messages(
    conversation_id: str,
    user_id: str = Query(...),
    current_user=Depends(get_current_user)
):
    authenticated_user_id = str(current_user["_id"])
    if user_id != authenticated_user_id and current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot access another user's conversation.")
    return get_document_rag_messages_controller(
        conversation_id=conversation_id,
        user_id=user_id
    )


@router.get("/", summary="List manageable course documents", description="Admins see all documents and processing states. Instructors see documents in their assigned courses, including failed or incomplete uploads.",
    tags=["Instructor - Documents and RAG"])
def get_all_documents(current_user=Depends(get_current_user)):
    if current_user.get("role") not in {"admin", "instructor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin or instructor access is required.")
    return get_documents_controller(current_user=current_user)


@router.get("/{document_id}", summary="Get accessible document details", description="Admins and assigned instructors can view document metadata for documents they are permitted to manage.",
    tags=["Instructor - Documents and RAG"])
def get_document(document_id: str, current_user=Depends(get_current_user)):
    if current_user.get("role") not in {"admin", "instructor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin or instructor access is required.")
    return get_document_controller(document_id, current_user=current_user)


@router.post("/ask", summary="Ask a question using Document RAG", description="Ask using completed materials in the selected course. Admins can query all materials; instructors can query assigned courses; learners can query enrolled courses only. Optionally provide document_id and conversation_id. Requires a Bearer access token.",
    tags=["Learner - Documents and RAG"])
def ask_question(
    request: RAGQuestionRequest,
    current_user=Depends(get_current_user)
):
    authenticated_request = request.model_copy(
        update={"user_id": str(current_user["_id"])}
    )
    return ask_document_question_controller(
        authenticated_request,
        current_user=current_user
    )
