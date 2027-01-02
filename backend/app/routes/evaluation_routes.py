
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from fastapi import APIRouter

from app.schemas.evaluation_schema import (
    RAGEvaluationRequest
)

from app.controllers.evaluation_controller import (
    run_rag_evaluation_controller,
    get_evaluation_chunks_controller
)


# ============================================================
# 2. EVALUATION ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/evaluation",
    tags=["RAG Evaluation"]
)


# ============================================================
# 3. GET DOCUMENT CHUNKS
# ============================================================

@router.get(
    "/chunks/{document_id}",
    summary="Get document chunks for evaluation",
    description=(
        "Returns stored chunk IDs, content, filename and page number "
        "for a document. Use these chunk IDs to identify ground-truth "
        "relevant chunks before running retrieval evaluation."
    )
)
def get_document_chunks(document_id: str):

    return get_evaluation_chunks_controller(
        document_id
    )


# ============================================================
# 4. RUN COMPARATIVE RAG EVALUATION
# ============================================================

@router.post(
    "/run",
    summary="Run comparative RAG retrieval evaluation",
    description=(
        "Compares three retrieval approaches: "
        "Dense Retrieval using ChromaDB, "
        "Sparse Retrieval using BM25 and "
        "Hybrid Retrieval using Reciprocal Rank Fusion (RRF). "
        "Evaluation metrics include Precision@K, Recall@K, "
        "Mean Reciprocal Rank (MRR) and retrieval latency. "
        "Provide each question with its ground-truth relevant chunk IDs."
    )
)
def run_evaluation(request: RAGEvaluationRequest):

    return run_rag_evaluation_controller(
        request
    )
