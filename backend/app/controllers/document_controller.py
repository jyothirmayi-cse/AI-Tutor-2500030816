
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from pathlib import Path

from fastapi import UploadFile, HTTPException

from app.core.config import settings

from app.services.document_service import (
    upload_document,
    get_document_details,
    get_documents,
    remove_document,
    ask_document_question,
)

from app.schemas.document_schema import (
    DocumentUploadResponse,
    UploadedFileResult,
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
    files: list[UploadFile]
):
    """
    Validates and processes multiple uploaded documents.

    Each file is processed independently. Failure in one
    file does not stop processing of the remaining files.
    """

    if not files:

        raise HTTPException(
            status_code=400,
            detail="Please select at least one file."
        )

    if len(files) > MAX_FILES_PER_REQUEST:

        raise HTTPException(
            status_code=400,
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

                # Validate filename.
                if not file.filename:

                    raise ValueError(
                        "Filename is required."
                    )

                # Validate file extension.
                extension = Path(
                    filename.replace("\\", "/")
                ).suffix.lower()

                if extension not in SUPPORTED_EXTENSIONS:

                    raise ValueError(
                        "Unsupported file format. "
                        "Allowed formats: PDF, DOCX, TXT, CSV and XLSX."
                    )

                # Read at most one byte beyond the configured limit.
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

                # Process the validated document.
                result = upload_document(
                    file_content=file_content,
                    filename=filename
                )

                results.append(result)

            except Exception as error:

                # Record individual file failure.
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

        # Ensure all files are closed even if processing is interrupted.
        for file in files:

            if not file.file.closed:
                await file.close()

    # Calculate batch processing summary.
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

def get_document_controller(document_id: str):
    """
    Retrieves one document using its document ID.
    """

    try:

        return get_document_details(
            document_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ============================================================
# 5. GET ALL DOCUMENTS
# ============================================================

def get_documents_controller():
    """
    Retrieves all uploaded document metadata.
    """

    try:

        return get_documents()

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ============================================================
# 6. DELETE DOCUMENT
# ============================================================

def delete_document_controller(document_id: str):
    """
    Deletes a document and its associated data.
    """

    try:

        return remove_document(
            document_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ============================================================
# 7. ASK QUESTIONS USING RAG
# ============================================================

def ask_document_question_controller(request):
    """
    Forwards the learner's question to the RAG service.
    """

    try:

        return ask_document_question(
            question=request.question,
            document_id=request.document_id,
            top_k=request.top_k
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
