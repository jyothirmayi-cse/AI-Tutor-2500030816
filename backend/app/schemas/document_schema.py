
from typing import Optional, Any, Literal

from pydantic import BaseModel, Field

from app.core.config import settings


class UploadedFileResult(BaseModel):
    success: bool
    message: str
    document_id: Optional[str] = None
    filename: str
    file_type: Optional[str] = None
    total_pages: int = 0
    total_chunks: int = 0


class DocumentUploadResponse(BaseModel):
    success: bool
    message: str
    total_files: int
    successful_files: int
    failed_files: int
    results: list[UploadedFileResult]


class DocumentResponse(BaseModel):
    document_id: str
    filename: str
    file_type: Optional[str] = None
    total_pages: int = 0
    total_chunks: int = 0
    status: str
    created_at: Optional[str] = None


class DocumentListResponse(BaseModel):
    success: bool
    total_documents: int
    documents: list[DocumentResponse]


class RAGQuestionRequest(BaseModel):
    user_id: str = Field(
        ...,
        min_length=1,
        description="User ID is overwritten by the authenticated account; it is not used to select another user."
    )

    conversation_id: Optional[str] = Field(
        default=None,
        description="Existing document RAG conversation ID. "
                    "If omitted, a new conversation will be created."
    )

    course_id: str = Field(..., min_length=1, max_length=100, description="ID of an active registered course accessible to the authenticated user.")

    question: str = Field(
        ...,
        min_length=1,
        description="Question to be answered using uploaded documents."
    )

    document_id: Optional[str] = Field(
        default=None,
        description="Optional document ID to restrict retrieval to one document."
    )

    top_k: int = Field(
        default=settings.RAG_DEFAULT_TOP_K,
        ge=1,
        le=10,
        description="Number of relevant chunks to retrieve (1–10)."
    )

    prompt_mode: Literal["zero_shot", "one_shot", "few_shot"] = Field(
        default="zero_shot",
        description="zero_shot: no inserted examples; one_shot: one course-matched example; few_shot: multiple course-matched examples.",
        examples=["zero_shot", "one_shot", "few_shot"],
    )

    reasoning_mode: bool = Field(default=False, description="Set true to request concise visible solution steps. Hidden chain-of-thought is never returned.", examples=[False, True])
    response_format: Literal["text", "json"] = Field(default="text", description="text returns a normal tutor response; json returns validated structured JSON. The answer field is still a JSON string and clients should render Markdown when displaying text.", examples=["text", "json"])
    enable_llm_judge: bool = Field(default=False, description="Set true to request an advisory second-model review; instructor verification remains required.", examples=[False, True])


class RetrievedSource(BaseModel):
    document_id: str
    filename: str
    chunk_id: str
    page_number: Optional[int] = None
    sheet_name: Optional[str] = None
    row_number: Optional[int] = None
    source_location: Optional[str] = None
    content: str
    similarity_score: Optional[float] = None


class RAGQuestionResponse(BaseModel):
    success: bool
    conversation_id: str
    question: str
    answer: str
    retrieved_chunks: int
    sources: list[RetrievedSource]
    model: str
    inference_latency_ms: float
    structured_output: Optional[dict[str, Any]] = None
    evaluation: Optional[dict[str, Any]] = None
