
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from typing import Optional, Dict

from pydantic import BaseModel, Field


# ============================================================
# 2. EVALUATION QUESTION
# ============================================================

class EvaluationQuestion(BaseModel):
    """
    Represents one evaluation question and its
    ground-truth relevant document chunk IDs.
    """

    question: str = Field(
        ...,
        min_length=1,
        description="Question to evaluate against the uploaded document."
    )

    relevant_chunk_ids: list[str] = Field(
        ...,
        min_length=1,
        description="Ground-truth chunk IDs containing the expected answer."
    )


# ============================================================
# 3. EVALUATION REQUEST
# ============================================================

class RAGEvaluationRequest(BaseModel):
    """
    Defines the input required to evaluate retrieval quality.
    """

    document_id: Optional[str] = Field(
        default=None,
        description=(
            "Optional document ID. If omitted, "
            "evaluation searches across uploaded documents."
        )
    )

    top_k: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Number of chunks retrieved for each question."
    )

    questions: list[EvaluationQuestion] = Field(
        ...,
        min_length=1,
        max_length=100,
        description=(
            "Evaluation questions with their "
            "ground-truth relevant chunk IDs."
        )
    )


# ============================================================
# 4. RETRIEVED CHUNK DETAILS
# ============================================================

class RetrievedEvaluationChunk(BaseModel):
    """
    Represents one chunk returned by a retrieval method.
    """

    chunk_id: str

    document_id: str

    filename: str

    page_number: Optional[int] = None

    content: str

    similarity_score: Optional[float] = None

    is_relevant: bool = Field(
        description=(
            "Indicates whether the retrieved chunk "
            "matches a ground-truth relevant chunk ID."
        )
    )


# ============================================================
# 5. INDIVIDUAL RETRIEVAL METHOD RESULT
# ============================================================

class RetrievalMethodResult(BaseModel):
    """
    Stores evaluation metrics for one retrieval method.

    Methods:
        - Dense
        - Sparse
        - Hybrid
    """

    retrieved_chunks: int

    retrieved_chunk_ids: list[str]

    retrieved_contents: list[RetrievedEvaluationChunk]

    precision_at_k: float

    recall_at_k: float

    reciprocal_rank: float

    retrieval_latency_ms: float


# ============================================================
# 6. INDIVIDUAL QUESTION EVALUATION RESULT
# ============================================================

class EvaluationQuestionResult(BaseModel):
    """
    Stores the results of all retrieval methods
    for one evaluation question.
    """

    question: str

    expected_relevant_chunks: int

    retrieval_methods: Dict[str, RetrievalMethodResult] = Field(
        ...,
        description=(
            "Comparative results for dense, sparse "
            "and hybrid retrieval."
        )
    )


# ============================================================
# 7. RETRIEVAL METHOD SUMMARY
# ============================================================

class RetrievalMethodSummary(BaseModel):
    """
    Stores average evaluation metrics for one
    retrieval method across all questions.
    """

    average_precision_at_k: float

    average_recall_at_k: float

    mean_reciprocal_rank: float

    average_retrieval_latency_ms: float


# ============================================================
# 8. COMPLETE EVALUATION RESPONSE
# ============================================================

class RAGEvaluationResponse(BaseModel):
    """
    Returns comparative evaluation results for
    dense, sparse and hybrid retrieval.
    """

    success: bool

    evaluation_type: str = Field(
        description=(
            "Comparative evaluation of dense, "
            "sparse and hybrid retrieval."
        )
    )

    total_questions: int

    top_k: int

    comparison: Dict[str, RetrievalMethodSummary] = Field(
        ...,
        description=(
            "Average evaluation metrics for each "
            "retrieval method."
        )
    )

    results: list[EvaluationQuestionResult]


# ============================================================
# 9. DOCUMENT CHUNK INFORMATION
# ============================================================

class EvaluationChunk(BaseModel):
    """
    Represents a stored document chunk available
    for ground-truth evaluation.
    """

    chunk_id: str

    document_id: str

    filename: str

    page_number: Optional[int] = None

    content: str
