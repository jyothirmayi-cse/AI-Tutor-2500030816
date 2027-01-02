
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from pathlib import Path

from fastapi import UploadFile, HTTPException, status

from app.core.config import settings

from app.services.document_service import (
    upload_document,
    get_document_details,
    get_documents,
    remove_document,
    ask_document_question,
)

from app.services.document_conversation_service import (
    get_document_rag_conversations,
    get_document_rag_conversation_messages,
)

from app.schemas.document_schema import (
    DocumentUploadResponse,
    UploadedFileResult,
    RAGQuestionRequest,
)


# ============================================================
# 2. CENTRAL UPLOAD CONFIGURATION
# ============================================================

MAX_FILES_PER_REQUEST = settings.MAX_FILES_PER_UPLOAD

MAX_FILE_SIZE_BYTES = (
    settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
)

SUPPORTED_EXTENSIONS = settings.supported_extensions


# ============================================================
# 3. UPLOAD AND PROCESS DOCUMENTS
# ============================================================

async def upload_documents_controller(
    files: list[UploadFile],
    course_id: str,
    uploader: dict
):
    """
    Validates and processes multiple uploaded documents.

    Each file is processed independently. Failure in one
    file does not stop processing of the remaining files.
    """

    if not files:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select at least one file."
        )

    if len(files) > MAX_FILES_PER_REQUEST:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"A maximum of {MAX_FILES_PER_REQUEST} "
                "files can be uploaded in one request."
            )
        )

    results = []

    try:

        for file in files:

            filename = file.filename or "unnamed_file"

            try:

                if not file.filename:

                    raise ValueError(
                        "Filename is required."
                    )

                extension = Path(
                    filename.replace("\\", "/")
                ).suffix.lower()

                if extension not in SUPPORTED_EXTENSIONS:

                    raise ValueError(
                        "Unsupported file format. "
                        "Allowed formats: PDF, DOCX, TXT, CSV and XLSX."
                    )

                file_content = await file.read(
                    MAX_FILE_SIZE_BYTES + 1
                )

                if not file_content:

                    raise ValueError(
                        "Uploaded file is empty."
                    )

                if len(file_content) > MAX_FILE_SIZE_BYTES:

                    raise ValueError(
                        f"File size exceeds the "
                        f"{settings.MAX_UPLOAD_SIZE_MB} MB limit."
                    )

                result = upload_document(
                    file_content=file_content,
                    filename=filename,
                    course_id=course_id,
                    uploaded_by=str(uploader["_id"])
                )

                results.append(result)

            except Exception as error:

                results.append(
                    UploadedFileResult(
                        success=False,
                        message=str(error),
                        filename=filename,
                        file_type=(
                            Path(filename).suffix.lower().lstrip(".")
                        )
                    )
                )

            finally:

                await file.close()

    finally:

        for file in files:

            if not file.file.closed:
                await file.close()

    successful_files = sum(
        1
        for result in results
        if result.success
    )

    failed_files = len(results) - successful_files

    return DocumentUploadResponse(
        success=failed_files == 0,

        message=(
            "All files processed successfully."
            if failed_files == 0
            else "Upload batch completed. Check individual file results."
        ),

        total_files=len(results),

        successful_files=successful_files,

        failed_files=failed_files,

        results=results
    )


# ============================================================
# 4. GET DOCUMENT DETAILS
# ============================================================

def get_document_controller(document_id: str, current_user: dict):
    """
    Retrieves one document using its document ID.
    """

    try:

        return get_document_details(
            document_id,
            current_user=current_user
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from error

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error)
        ) from error


# ============================================================
# 5. GET ALL DOCUMENTS
# ============================================================

def get_documents_controller(current_user: dict):
    """
    Retrieves all uploaded document metadata.
    """

    try:

        return get_documents(current_user=current_user)

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error)
        ) from error


# ============================================================
# 6. DELETE DOCUMENT
# ============================================================

def delete_document_controller(document_id: str, current_user: dict):
    """
    Deletes a document and its associated data.
    """

    try:

        return remove_document(
            document_id,
            current_user=current_user
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from error

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error)
        ) from error


# ============================================================
# 7. ASK QUESTIONS USING DOCUMENT RAG
# ============================================================

def ask_document_question_controller(
    request: RAGQuestionRequest,
    current_user: dict
):
    """
    Forwards the learner's question to the document RAG service.
    """

    try:

        return ask_document_question(
            question=request.question,
            user_id=request.user_id,
            conversation_id=request.conversation_id,
            document_id=request.document_id,
            top_k=request.top_k,
            prompt_mode=request.prompt_mode,
            response_format=request.response_format,
            reasoning_mode=request.reasoning_mode,
            course_id=request.course_id,
            enable_llm_judge=request.enable_llm_judge,
            current_user=current_user
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error)
        ) from error


# ============================================================
# 8. GET USER DOCUMENT RAG CONVERSATIONS
# ============================================================

def get_document_rag_conversations_controller(
    user_id: str
):
    """
    Retrieves all Document RAG conversations for a user.
    """

    try:

        return get_document_rag_conversations(
            user_id=user_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve Document RAG conversations."
        ) from error


# ============================================================
# 9. GET DOCUMENT RAG CONVERSATION MESSAGES
# ============================================================

def get_document_rag_messages_controller(
    conversation_id: str,
    user_id: str
):
    """
    Retrieves messages belonging to a Document RAG conversation.
    """

    try:

        return get_document_rag_conversation_messages(
            conversation_id=conversation_id,
            user_id=user_id
        )

    except ValueError as error:

        message = str(error)

        if message == "Conversation not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message
            ) from error

        if message == "Conversation does not belong to this user.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=message
            ) from error

        if message == (
            "The requested conversation is not a Document RAG conversation."
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            ) from error

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        ) from error

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve Document RAG conversation messages."
        ) from error
