from fastapi import APIRouter, Depends, Query
from app.core.security import get_current_admin
from app.schemas.evaluation_schema import RAGEvaluationRequest
from app.schemas.golden_set_schema import GoldenQuestionCreate, GoldenQuestionUpdate, GoldenSetRunRequest
from app.controllers.evaluation_controller import run_rag_evaluation_controller, get_evaluation_chunks_controller
from app.controllers import golden_set_controller

router = APIRouter(prefix="/evaluation")

@router.get("/chunks/{document_id}", summary="Get document chunks for evaluation", tags=["Admin - RAG Evaluation"])
def get_document_chunks(document_id: str, _admin=Depends(get_current_admin)):
    return get_evaluation_chunks_controller(document_id)

@router.post("/run", summary="Run comparative RAG retrieval evaluation", tags=["Admin - RAG Evaluation"])
def run_evaluation(request: RAGEvaluationRequest, _admin=Depends(get_current_admin)):
    return run_rag_evaluation_controller(request)

@router.get("/golden-set", summary="List CO4 DSA Golden Set questions", tags=["Admin - Golden Set"])
def list_golden_questions(topic: str | None = None, active_only: bool = True, _admin=Depends(get_current_admin)):
    return golden_set_controller.list_questions(topic, active_only)

@router.post("/golden-set", summary="Add a CO4 Golden Set question", tags=["Admin - Golden Set"], status_code=201)
def create_golden_question(request: GoldenQuestionCreate, _admin=Depends(get_current_admin)):
    return golden_set_controller.create_question(request)

@router.patch("/golden-set/{question_id}", summary="Update a CO4 Golden Set question", tags=["Admin - Golden Set"])
def update_golden_question(question_id: str, request: GoldenQuestionUpdate, _admin=Depends(get_current_admin)):
    return golden_set_controller.update_question(question_id, request)

@router.delete("/golden-set/{question_id}", summary="Delete a CO4 Golden Set question", tags=["Admin - Golden Set"])
def delete_golden_question(question_id: str, _admin=Depends(get_current_admin)):
    return golden_set_controller.delete_question(question_id)

@router.post("/golden-set/run", summary="Compare CO4 prompt modes against the DSA Golden Set", tags=["Admin - Golden Set"])
def run_golden_evaluation(request: GoldenSetRunRequest, _admin=Depends(get_current_admin)):
    return golden_set_controller.run_evaluation(request)

@router.get("/golden-set/runs", summary="List previous Golden Set evaluation runs", tags=["Admin - Golden Set"])
def list_golden_runs(limit: int = Query(default=20, ge=1, le=100), _admin=Depends(get_current_admin)):
    return golden_set_controller.list_runs(limit)
