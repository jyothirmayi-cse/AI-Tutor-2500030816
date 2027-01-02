from fastapi import APIRouter, Depends

from app.core.security import get_current_admin
from app.schemas.evaluation_schema import RAGEvaluationRequest
from app.controllers.evaluation_controller import (
    run_rag_evaluation_controller,
    get_evaluation_chunks_controller
)

router = APIRouter(prefix="/evaluation")


@router.get(
    "/chunks/{document_id}",
    summary="Get document chunks for evaluation",
    description="Provide a completed document ID to retrieve its stored chunks. Use the returned chunk IDs as relevant_chunk_ids when preparing evaluation questions. Admin access is required.",
        tags=["Admin - RAG Evaluation"])
def get_document_chunks(
    document_id: str,
    _admin=Depends(get_current_admin)
):
    return get_evaluation_chunks_controller(document_id)


@router.post(
    "/run",
    summary="Run comparative RAG retrieval evaluation",
    description="Submit evaluation questions with relevant chunk IDs to compare dense, BM25 sparse and hybrid RRF retrieval using Precision@K, Recall@K, reciprocal rank and latency. Admin access is required.",
        tags=["Admin - RAG Evaluation"])
def run_evaluation(
    request: RAGEvaluationRequest,
    _admin=Depends(get_current_admin)
):
    return run_rag_evaluation_controller(request)
