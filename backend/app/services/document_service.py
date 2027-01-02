
# ============================================================
# 1. IMPORT REQUIRED LIBRARIES
# ============================================================

import csv
import io
import re
import time
import logging
import math
import threading

from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from docx import Document as DocxDocument
from openpyxl import load_workbook
from bson import ObjectId

from app.core.config import settings

from app.repositories import course_repository, user_repository

from app.repositories.document_repository import (
    documents_collection,
    create_document,
    get_document_by_id,
    get_all_documents,
    update_document_status,
    delete_document,
)

from app.repositories.conversation_repository import (
    create_conversation,
    find_conversation_by_id,
    update_conversation,
)

from app.repositories.message_repository import (
    create_message,
    update_message_status,
)

from app.repositories.usage_repository import (
    create_usage_record,
)

from app.models.conversation_model import (
    create_conversation_document,
)

from app.models.message_model import (
    create_message_document,
)

from app.models.usage_model import (
    create_usage_document,
)

from app.integrations.embedding_integration import (
    generate_embeddings,
    generate_query_embedding,
)

from app.integrations.chroma_integration import (
    add_document_chunks,
    search_similar_chunks,
    delete_document_vectors,
    get_document_chunks,
)

from app.services.llm_service import generate_response
from app.prompts.tutor_prompts import build_course_prompt
from app.services.prompt_quality_service import validate_structured_output, evaluate_answer_checklist, judge_answer
import json

from app.schemas.document_schema import (
    UploadedFileResult,
    DocumentResponse,
    DocumentListResponse,
    RAGQuestionResponse,
    RetrievedSource,
)


logger = logging.getLogger(__name__)

# Process-local BM25 corpus cache. The cache is refreshed whenever the
# completed-document metadata signature changes (upload, status update,
# or deletion). Each worker maintains its own cache and checks MongoDB
# metadata on every retrieval, avoiding cross-worker stale indexes.
_BM25_CACHE_LOCK = threading.RLock()
_BM25_CORPUS_CACHE = {
    "signature": None,
    "chunks": [],
    "tokens": [],
    "document_frequencies": {},
    "average_document_length": 0.0,
}


# ============================================================
# 2. CENTRAL DOCUMENT CONFIGURATION
# ============================================================

CHUNK_SIZE = settings.RAG_CHUNK_SIZE
CHUNK_OVERLAP = settings.RAG_CHUNK_OVERLAP
DEFAULT_TOP_K = settings.RAG_DEFAULT_TOP_K

BACKEND_DIR = Path(__file__).resolve().parents[2]

RAG_DOCUMENTS_DIR = (
    BACKEND_DIR / settings.RAG_DOCUMENTS_DIR
)

RAG_DOCUMENTS_DIR.mkdir(
    parents=True,
    exist_ok=True
)

SUPPORTED_EXTENSIONS = settings.supported_extensions


# ============================================================
# 3. PDF DOCUMENT TEXT EXTRACTION
# ============================================================

def extract_pdf_units(file_content: bytes):
    """
    Extracts readable text from every PDF page.
    Page numbers are preserved for source references.
    """

    units = []

    try:

        with pymupdf.open(
            stream=file_content,
            filetype="pdf"
        ) as pdf:

            if pdf.is_encrypted:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            if pdf.page_count == 0:
                raise ValueError(
                    "PDF contains no pages."
                )

            total_pages = pdf.page_count

            for page_index, page in enumerate(pdf):

                page_text = page.get_text("text").strip()

                # Scanned pages often contain no text layer. PyMuPDF's
                # OCR integration requires the Tesseract engine installed
                # on the host operating system.
                if not page_text:
                    try:
                        text_page = page.get_textpage_ocr(
                            language="eng",
                            dpi=300,
                            full=True
                        )
                        page_text = page.get_text(
                            "text",
                            textpage=text_page
                        ).strip()
                    except Exception as ocr_error:
                        logger.warning(
                            "OCR unavailable for PDF page %s: %s",
                            page_index + 1,
                            ocr_error
                        )

                if page_text:
                    units.append({
                        "text": page_text,
                        "page_number": page_index + 1
                    })

        if not units:
            raise ValueError(
                "No readable text found in PDF. "
                "Scanned PDFs require OCR."
            )

        return units, total_pages

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            f"PDF extraction failed: {error}"
        ) from error


# ============================================================
# 4. DOCX DOCUMENT TEXT EXTRACTION
# ============================================================

def extract_docx_units(file_content: bytes):
    """
    Extracts paragraphs and table rows from DOCX files.
    """

    try:

        document = DocxDocument(
            io.BytesIO(file_content)
        )

        units = []

        for index, paragraph in enumerate(
            document.paragraphs,
            start=1
        ):

            text = paragraph.text.strip()

            if text:

                units.append({
                    "text": text,
                    "source_location": f"Paragraph {index}"
                })

        # Extract section headers and footers so important document
        # context is not silently omitted from the RAG corpus.
        for section_index, section in enumerate(document.sections, start=1):
            for header_type, header in (
                ("Header", section.header),
                ("Footer", section.footer)
            ):
                for paragraph_index, paragraph in enumerate(
                    header.paragraphs, start=1
                ):
                    text = paragraph.text.strip()
                    if text:
                        units.append({
                            "text": text,
                            "source_location": (
                                f"Section {section_index} {header_type}, "
                                f"Paragraph {paragraph_index}"
                            )
                        })

                for table_index, table in enumerate(header.tables, start=1):
                    for row_index, row in enumerate(table.rows, start=1):
                        row_text = " | ".join(
                            cell.text.strip()
                            for cell in row.cells
                            if cell.text.strip()
                        )
                        if row_text:
                            units.append({
                                "text": row_text,
                                "source_location": (
                                    f"Section {section_index} {header_type}, "
                                    f"Table {table_index}, Row {row_index}"
                                )
                            })

        for table_index, table in enumerate(
            document.tables,
            start=1
        ):

            for row_index, row in enumerate(
                table.rows,
                start=1
            ):

                values = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                row_text = " | ".join(
                    value for value in values if value
                )

                if row_text:

                    units.append({
                        "text": row_text,
                        "source_location": (
                            f"Table {table_index}, Row {row_index}"
                        ),
                        "row_number": row_index
                    })

        if not units:
            raise ValueError(
                "No readable text found in DOCX file."
            )

        return units, 0

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            f"DOCX extraction failed: {error}"
        ) from error


# ============================================================
# 5. TXT DOCUMENT TEXT EXTRACTION
# ============================================================

def extract_txt_units(file_content: bytes):
    """
    Extracts text from a TXT file and preserves line numbers.
    """

    try:

        text = file_content.decode(
            "utf-8-sig"
        ).strip()

        if not text:
            raise ValueError(
                "TXT file contains no readable text."
            )

        units = []

        for index, line in enumerate(
            text.splitlines(),
            start=1
        ):

            line = line.strip()

            if line:

                units.append({
                    "text": line,
                    "source_location": f"Line {index}"
                })

        return units, 0

    except UnicodeDecodeError:

        raise ValueError(
            "TXT file must use UTF-8 encoding."
        )


# ============================================================
# 6. CSV DOCUMENT TEXT EXTRACTION
# ============================================================

def extract_csv_units(file_content: bytes):
    """
    Extracts CSV rows and preserves column names and row numbers.
    """

    try:

        text = file_content.decode("utf-8-sig")

        if not text.strip():
            raise ValueError(
                "CSV file is empty."
            )

        reader = csv.DictReader(
            io.StringIO(text)
        )

        if not reader.fieldnames:
            raise ValueError(
                "CSV file must contain column headers."
            )

        units = []

        for row_number, row in enumerate(
            reader,
            start=2
        ):

            values = []

            for key, value in row.items():

                if key is not None and value is not None:

                    values.append(
                        f"{key}: {value}"
                    )

            row_text = " | ".join(values).strip()

            if row_text:

                units.append({
                    "text": row_text,
                    "row_number": row_number,
                    "source_location": f"CSV Row {row_number}"
                })

        if not units:
            raise ValueError(
                "CSV file contains no data rows."
            )

        return units, 0

    except UnicodeDecodeError:

        raise ValueError(
            "CSV file must use UTF-8 encoding."
        )

    except csv.Error as error:

        raise ValueError(
            f"CSV extraction failed: {error}"
        ) from error


# ============================================================
# 7. XLSX DOCUMENT TEXT EXTRACTION
# ============================================================

def extract_xlsx_units(file_content: bytes):
    """
    Extracts worksheet data from Excel files.
    The first row is treated as the column header.
    """

    try:

        # Load formula expressions and cached results separately. OpenPyXL
        # does not calculate formulas; cached results may be absent or stale.
        formula_workbook = load_workbook(
            io.BytesIO(file_content),
            read_only=True,
            data_only=False
        )
        value_workbook = load_workbook(
            io.BytesIO(file_content),
            read_only=True,
            data_only=True
        )

        units = []

        try:
            for formula_sheet, value_sheet in zip(
                formula_workbook.worksheets,
                value_workbook.worksheets
            ):
                formula_rows = formula_sheet.iter_rows(values_only=True)
                value_rows = value_sheet.iter_rows(values_only=True)

                formula_headers = next(formula_rows, None)
                value_headers = next(value_rows, None)

                if not formula_headers:
                    continue

                headers = [
                    str(value).strip() if value is not None
                    else f"Column_{index + 1}"
                    for index, value in enumerate(formula_headers)
                ]

                for row_number, (formula_row, value_row) in enumerate(
                    zip(formula_rows, value_rows),
                    start=2
                ):
                    values = []

                    for index, formula_value in enumerate(formula_row):
                        cached_value = (
                            value_row[index] if index < len(value_row) else None
                        )
                        header = (
                            headers[index] if index < len(headers)
                            else f"Column_{index + 1}"
                        )

                        if isinstance(formula_value, str) and formula_value.startswith("="):
                            if cached_value is not None:
                                display_value = (
                                    f"{cached_value} (formula: {formula_value})"
                                )
                            else:
                                display_value = (
                                    f"Formula: {formula_value} "
                                    "(cached result unavailable)"
                                )
                        else:
                            display_value = formula_value

                        if display_value is not None:
                            values.append(f"{header}: {display_value}")

                    row_text = " | ".join(values).strip()
                    if row_text:
                        units.append({
                            "text": row_text,
                            "sheet_name": formula_sheet.title,
                            "row_number": row_number,
                            "source_location": (
                                f"Sheet {formula_sheet.title}, Row {row_number}"
                            )
                        })
        finally:
            formula_workbook.close()
            value_workbook.close()

        if not units:
            raise ValueError(
                "XLSX file contains no readable worksheet data."
            )

        return units, 0

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            f"XLSX extraction failed: {error}"
        ) from error


# ============================================================
# 8. GENERIC DOCUMENT EXTRACTION
# ============================================================

def extract_document_units(
    file_content: bytes,
    filename: str
):
    """
    Identifies the document format and calls the appropriate
    extraction function.
    """

    extension = Path(filename).suffix.lower()

    extractors = {
        ".pdf": extract_pdf_units,
        ".docx": extract_docx_units,
        ".txt": extract_txt_units,
        ".csv": extract_csv_units,
        ".xlsx": extract_xlsx_units,
    }

    extractor = extractors.get(extension)

    if not extractor:

        raise ValueError(
            "Unsupported file format. "
            "Allowed formats: PDF, DOCX, TXT, CSV and XLSX."
        )

    return extractor(file_content)


# ============================================================
# 9. DOCUMENT TEXT CHUNKING
# ============================================================

def create_text_chunks(units, file_type: str):
    """
    Creates context-preserving chunks using a strategy selected
    for the uploaded file type.

    PDF: keeps page boundaries and splits long pages.
    DOCX/TXT: combines adjacent paragraphs or lines before splitting.
    CSV/XLSX: groups complete rows so table headers and row context
    stay together. A single oversized row is split safely.
    """

    strategies = {
        "pdf": {"chunk_size": 1200, "overlap": 150, "group_units": False},
        "docx": {"chunk_size": 1200, "overlap": 100, "group_units": True},
        "txt": {"chunk_size": 1200, "overlap": 100, "group_units": True},
        "csv": {"chunk_size": 2000, "overlap": 0, "group_units": True},
        "xlsx": {"chunk_size": 2000, "overlap": 0, "group_units": True},
    }

    strategy = strategies.get(file_type.lower())

    if not strategy:
        raise ValueError(f"Unsupported chunking file type: {file_type}")

    chunk_size = strategy["chunk_size"]
    overlap = strategy["overlap"]
    step = chunk_size - overlap

    chunks = []
    grouped_units = []

    if strategy["group_units"]:
        current_text = []
        current_metadata = []
        current_length = 0

        for unit in units:
            unit_text = unit.get("text", "").strip()
            if not unit_text:
                continue

            separator = "\n"
            added_length = len(unit_text) + (len(separator) if current_text else 0)

            if current_text and current_length + added_length > chunk_size:
                grouped_units.append({
                    "text": "\n".join(current_text),
                    "metadata": current_metadata
                })
                current_text = []
                current_metadata = []
                current_length = 0

            current_text.append(unit_text)
            current_metadata.append({
                key: value for key, value in unit.items() if key != "text"
            })
            current_length += len(unit_text) + (1 if len(current_text) > 1 else 0)

        if current_text:
            grouped_units.append({
                "text": "\n".join(current_text),
                "metadata": current_metadata
            })

    else:
        grouped_units = [
            {
                "text": unit.get("text", "").strip(),
                "metadata": [
                    {key: value for key, value in unit.items() if key != "text"}
                ]
            }
            for unit in units
            if unit.get("text", "").strip()
        ]

    for group in grouped_units:
        text = group["text"]
        source_metadata = group["metadata"]

        if not text:
            continue

        # Preserve the original metadata for a single source unit.
        metadata = dict(source_metadata[0]) if len(source_metadata) == 1 else {}

        if len(source_metadata) > 1:
            first = source_metadata[0]
            last = source_metadata[-1]

            for field in ("sheet_name", "page_number"):
                if first.get(field) is not None and first.get(field) == last.get(field):
                    metadata[field] = first[field]

            row_numbers = [
                item["row_number"]
                for item in source_metadata
                if item.get("row_number") is not None
            ]
            if row_numbers:
                metadata["row_number"] = row_numbers[0]
                metadata["source_location"] = (
                    f"Rows {row_numbers[0]}-{row_numbers[-1]}"
                )
            else:
                locations = [
                    item["source_location"]
                    for item in source_metadata
                    if item.get("source_location")
                ]
                if locations:
                    metadata["source_location"] = (
                        f"{locations[0]} - {locations[-1]}"
                    )

        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append({
                    "content": chunk_text,
                    "metadata": metadata.copy()
                })

            if end == len(text):
                break

            start += step

    return chunks

# ============================================================
# 10. UPLOAD AND PROCESS DOCUMENT
# ============================================================

def upload_document(
    file_content: bytes,
    filename: str,
    course_id: str = None,
    uploaded_by: str = None
):
    """
    Processes uploaded documents.

    Workflow:
        1. Validate file.
        2. Extract text.
        3. Create chunks.
        4. Save document metadata.
        5. Save original document.
        6. Generate embeddings.
        7. Store vectors in ChromaDB.
        8. Update processing status.
    """

    if not filename:
        raise ValueError(
            "Filename is required."
        )

    safe_filename = Path(
        filename.replace("\\", "/")
    ).name

    extension = Path(
        safe_filename
    ).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file format."
        )

    if not file_content:
        raise ValueError(
            "Uploaded file is empty."
        )

    maximum_size = (
        settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    )

    if len(file_content) > maximum_size:

        raise ValueError(
            f"File size exceeds the "
            f"{settings.MAX_UPLOAD_SIZE_MB} MB limit."
        )

    if not course_id:
        raise ValueError("A course ID is required for course material uploads.")

    course = course_repository.get_course(course_id)
    if not course or not course.get("is_active", True):
        raise ValueError("Active course not found.")

    uploader = user_repository.find_user_by_id(uploaded_by) if uploaded_by else None
    if not uploader or not uploader.get("is_active", False):
        raise ValueError("Active uploader account not found.")

    if uploader.get("role") != "admin":
        assigned_instructor_ids = {
            str(instructor_id)
            for instructor_id in course.get("instructor_ids", [])
        }

        # Keep compatibility with courses created before multi-instructor support.
        legacy_instructor_id = course.get("instructor_id")
        if legacy_instructor_id:
            assigned_instructor_ids.add(str(legacy_instructor_id))

        if (
            uploader.get("role") != "instructor"
            or str(uploaded_by) not in assigned_instructor_ids
        ):
            raise ValueError(
                "Instructors can upload materials only to their assigned courses."
            )

    document_id = None
    saved_file_path = None
    vectors_attempted = False

    try:

        units, total_pages = extract_document_units(
            file_content,
            safe_filename
        )

        chunks = create_text_chunks(units, extension.lstrip("."))

        if not chunks:
            raise ValueError(
                "No text chunks generated."
            )

        document_id = create_document({
            "filename": safe_filename,
            "file_type": extension.lstrip("."),
            "file_path": None,
            "total_pages": total_pages,
            "total_chunks": 0,
            "status": "processing",
            "course_id": course_id,
            "uploaded_by": uploaded_by
        })

        stored_filename = (
            f"{document_id}_{safe_filename}"
        )

        saved_file_path = (
            RAG_DOCUMENTS_DIR / stored_filename
        )

        saved_file_path.write_bytes(
            file_content
        )

        relative_file_path = (
            saved_file_path
            .relative_to(BACKEND_DIR)
            .as_posix()
        )

        update_result = documents_collection.update_one(
            {"_id": ObjectId(document_id)},
            {"$set": {"file_path": relative_file_path}}
        )

        if update_result.matched_count == 0:

            raise RuntimeError(
                "Failed to save document path in MongoDB."
            )

        chunk_texts = [
            chunk["content"]
            for chunk in chunks
        ]

        chunk_metadata = []

        for chunk in chunks:

            metadata = dict(
                chunk["metadata"]
            )

            metadata["file_type"] = (
                extension.lstrip(".")
            )
            metadata["course_id"] = course_id or ""
            metadata["uploaded_by"] = uploaded_by or ""

            chunk_metadata.append(metadata)

        embeddings = generate_embeddings(
            chunk_texts
        )

        vectors_attempted = True

        add_document_chunks(
            document_id=document_id,
            filename=safe_filename,
            chunks=chunk_texts,
            embeddings=embeddings,
            chunk_metadata=chunk_metadata
        )

        updated = update_document_status(
            document_id=document_id,
            status="completed",
            total_chunks=len(chunks),
            total_pages=total_pages
        )

        if not updated:

            raise RuntimeError(
                "Failed to update document processing status."
            )

        return UploadedFileResult(
            success=True,
            message="Document uploaded and processed successfully.",
            document_id=document_id,
            filename=safe_filename,
            file_type=extension.lstrip("."),
            total_pages=total_pages,
            total_chunks=len(chunks)
        )

    except Exception as error:

        if document_id and vectors_attempted:

            try:
                delete_document_vectors(document_id)
            except Exception:
                logger.exception(
                    "Unable to roll back document vectors."
                )

        if document_id:

            try:
                update_document_status(
                    document_id=document_id,
                    status="failed",
                    error_message=str(error)
                )
            except Exception:
                logger.exception(
                    "Unable to update failed document status."
                )

        if saved_file_path and saved_file_path.exists():

            try:
                saved_file_path.unlink()
            except OSError:
                logger.exception(
                    "Unable to remove failed uploaded file."
                )

        raise RuntimeError(
            f"Document processing failed: {error}"
        ) from error


# ============================================================
# 11. DOCUMENT RESPONSE MAPPING
# ============================================================

def _to_document_response(document):
    """
    Converts MongoDB document metadata into DocumentResponse.
    """

    created_at = document.get("created_at")

    return DocumentResponse(
        document_id=document["document_id"],
        filename=document["filename"],
        file_type=document.get("file_type"),
        total_pages=document.get("total_pages", 0),
        total_chunks=document.get("total_chunks", 0),
        status=document.get("status", "unknown"),
        created_at=(
            created_at.isoformat()
            if isinstance(created_at, datetime)
            else str(created_at or "")
        )
    )


# ============================================================
# 12. GET DOCUMENT DETAILS
# ============================================================

def get_manageable_document_ids(current_user: dict) -> set[str]:
    """Resolve documents an Admin or assigned Instructor can manage, regardless of processing status."""
    role = current_user.get("role")
    user_id = str(current_user.get("_id", ""))
    documents = [
        item for item in get_all_documents()
        if item.get("document_id")
    ]

    if role == "admin":
        return {item["document_id"] for item in documents}

    if role != "instructor":
        return set()

    assigned_course_ids = {
        course["course_id"]
        for course in course_repository.list_courses()
        if course.get("is_active", True)
        and user_id in {
            str(value)
            for value in (
                course.get("instructor_ids")
                if course.get("instructor_ids") is not None
                else ([course["instructor_id"]] if course.get("instructor_id") else [])
            )
        }
    }
    return {
        item["document_id"] for item in documents
        if item.get("course_id") in assigned_course_ids
    }


def get_document_details(document_id: str, current_user: dict):
    """Retrieve document metadata when the current role can manage it."""
    manageable_ids = get_manageable_document_ids(current_user)
    if document_id not in manageable_ids:
        raise ValueError("Document not found or access denied.")

    document = get_document_by_id(document_id)
    if not document:
        raise ValueError("Document not found or access denied.")
    return _to_document_response(document)


# ============================================================
# 13. GET ALL DOCUMENTS
# ============================================================

def get_documents(current_user: dict):
    """List all documents manageable by the current Admin or Instructor, including failed processing states."""
    manageable_ids = get_manageable_document_ids(current_user)
    documents = [
        document for document in get_all_documents()
        if document.get("document_id") in manageable_ids
    ]

    document_list = [
        _to_document_response(document)
        for document in documents
    ]

    return DocumentListResponse(
        success=True,
        total_documents=len(document_list),
        documents=document_list
    )


# ============================================================
# 14. DELETE DOCUMENT
# ============================================================

def remove_document(document_id: str, current_user: dict):
    """Delete any document manageable by Admin or its assigned Instructor, including failed or partially deleted records."""
    manageable_ids = get_manageable_document_ids(current_user)
    if document_id not in manageable_ids:
        raise ValueError("Document not found or access denied.")

    document = get_document_by_id(document_id)
    if not document:
        raise ValueError("Document not found or access denied.")

    relative_path = document.get("file_path")

    if relative_path:

        stored_path = (
            BACKEND_DIR / relative_path
        ).resolve()

        if not stored_path.is_relative_to(
            RAG_DOCUMENTS_DIR.resolve()
        ):

            raise ValueError(
                "Invalid document file path."
            )

    else:
        stored_path = None

    # Mark the document as unavailable before cleanup. If any cleanup
    # step fails, a later delete request can safely retry the operation.
    marked_for_deletion = update_document_status(
        document_id=document_id,
        status="deleting"
    )

    if not marked_for_deletion:
        raise RuntimeError(
            "Unable to mark document for deletion."
        )

    # These operations are intentionally idempotent so a retry can
    # finish cleanup after a partial failure.
    delete_document_vectors(
        document_id
    )

    if stored_path and stored_path.is_file():
        stored_path.unlink()

    deleted = delete_document(
        document_id
    )

    if not deleted:

        raise RuntimeError(
            "Document metadata deletion failed."
        )

    return {
        "success": True,
        "message": "Document and its stored file deleted successfully.",
        "document_id": document_id
    }


# ============================================================
# 15. TEXT NORMALISATION AND KEYWORD RETRIEVAL
# ============================================================

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else",
    "when", "where", "what", "which", "who", "whom", "whose", "why",
    "how", "is", "am", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "have", "has", "had", "can", "could",
    "will", "would", "shall", "should", "may", "might", "must",
    "of", "to", "in", "on", "at", "by", "for", "from", "with",
    "about", "into", "through", "this", "that", "these", "those",
    "it", "its", "as", "than", "also", "all", "any", "each",
    "find", "search", "show", "give", "provide", "tell", "get",
    "record", "records", "containing", "contains", "exact",
    "value", "values", "details", "available", "information", "please",
}


def normalize_text(value: str):
    """Normalises text and whitespace."""

    value = str(value).casefold().strip()

    return re.sub(
        r"\s+",
        " ",
        value
    )


def tokenize_text(value: str):
    """Extracts alphanumeric terms, including identifiers."""

    # Unicode-aware tokenization preserves words from non-Latin scripts
    # while continuing to split identifiers on punctuation and underscores.
    return re.findall(
        r"[^\\W_]+",
        normalize_text(value),
        flags=re.UNICODE
    )


def extract_exact_terms(question: str):
    """
    Extracts quoted phrases and likely literal identifiers.
    """

    terms = []

    for match in re.findall(
        r'["\']([^"\']{1,100})["\']',
        question
    ):

        phrase = normalize_text(match)

        if phrase:
            terms.append(phrase)

    for token in tokenize_text(question):

        if len(token) >= 4 and any(
            character.isdigit()
            for character in token
        ):

            terms.append(token)

    return list(
        dict.fromkeys(terms)
    )


def contains_exact_term(
    content: str,
    term: str
):
    """
    Matches literal phrases and terms using boundaries.
    """

    normalized_content = normalize_text(content)

    if " " in term:
        return term in normalized_content

    pattern = (
        rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
    )

    return re.search(
        pattern,
        normalized_content
    ) is not None


# ============================================================
# 16. KEYWORD RELEVANCE SCORING
# ============================================================

def calculate_keyword_score(
    question: str,
    content: str
):
    """
    Calculates lexical relevance using query term coverage
    and matching term frequency.

    This is the existing keyword scoring method, not BM25.
    """

    question_tokens = tokenize_text(question)
    content_tokens = tokenize_text(content)

    query_terms = {
        token
        for token in question_tokens
        if token not in STOP_WORDS and len(token) > 1
    }

    content_terms = set(content_tokens)

    if not query_terms or not content_terms:
        return 0.0

    matched = query_terms.intersection(
        content_terms
    )

    coverage = (
        len(matched) / len(query_terms)
    )

    frequency_score = sum(
        min(content_tokens.count(term), 2) / 2
        for term in matched
    ) / len(query_terms)

    return round(
        min(
            1.0,
            0.75 * coverage + 0.25 * frequency_score
        ),
        4
    )


# ============================================================
# 17. BM25 KEYWORD-BASED DOCUMENT RETRIEVAL
# ============================================================

def calculate_bm25_scores(
    question: str,
    chunks: list[dict],
    k1: float = 1.5,
    b: float = 0.75,
    tokenized_documents: list[list[str]] = None,
    document_frequencies: dict = None,
    average_document_length: float = None
):
    """
    Calculates BM25 scores. Corpus tokenization and statistics can be
    supplied from the metadata-versioned cache to avoid rebuilding them
    for every question.
    """

    if not chunks:
        return []

    if k1 <= 0 or not 0 <= b <= 1:
        raise ValueError("BM25 requires k1 > 0 and b between 0 and 1.")

    query_terms = [
        token for token in tokenize_text(question)
        if token not in STOP_WORDS and len(token) > 1
    ]
    if not query_terms:
        return [0.0] * len(chunks)

    if tokenized_documents is None:
        tokenized_documents = [
            [
                token for token in tokenize_text(chunk.get("content", ""))
                if token not in STOP_WORDS and len(token) > 1
            ]
            for chunk in chunks
        ]

    document_count = len(tokenized_documents)
    document_lengths = [len(tokens) for tokens in tokenized_documents]

    if average_document_length is None:
        average_document_length = (
            sum(document_lengths) / document_count if document_count else 0.0
        )

    if average_document_length == 0:
        return [0.0] * document_count

    if document_frequencies is None:
        document_frequencies = {}
        for tokens in tokenized_documents:
            for term in set(tokens):
                document_frequencies[term] = (
                    document_frequencies.get(term, 0) + 1
                )

    query_term_frequencies = {}
    for term in query_terms:
        query_term_frequencies[term] = (
            query_term_frequencies.get(term, 0) + 1
        )

    scores = []
    for tokens, document_length in zip(tokenized_documents, document_lengths):
        term_frequencies = {}
        for term in tokens:
            term_frequencies[term] = term_frequencies.get(term, 0) + 1

        score = 0.0
        for term, query_frequency in query_term_frequencies.items():
            frequency = term_frequencies.get(term, 0)
            if frequency == 0:
                continue

            document_frequency = document_frequencies.get(term, 0)
            inverse_document_frequency = math.log(
                1.0 + (
                    document_count - document_frequency + 0.5
                ) / (document_frequency + 0.5)
            )
            length_normalisation = frequency + k1 * (
                1.0 - b
                + b * document_length / average_document_length
            )
            score += (
                inverse_document_frequency
                * (frequency * (k1 + 1.0))
                / length_normalisation
            ) * query_frequency

        scores.append(round(score, 6))

    return scores


def retrieve_keyword_matches(
    question: str,
    document_id: str = None,
    top_k: int = DEFAULT_TOP_K,
    allowed_document_ids: set[str] | None = None
):
    """
    Retrieves keyword-relevant chunks from ChromaDB and ranks
    them using BM25 while retaining exact-term matching.
    """

    if top_k < 1:
        raise ValueError(
            "top_k must be greater than zero."
        )

    exact_terms = extract_exact_terms(question)

    documents = get_all_documents()
    completed_documents = {
        item.get("document_id"): item
        for item in documents
        if item.get("status") == "completed" and item.get("document_id")
    }

    if allowed_document_ids is not None:
        allowed_ids = set(allowed_document_ids)
        completed_documents = {
            current_id: item
            for current_id, item in completed_documents.items()
            if current_id in allowed_ids
        }

    if document_id:
        completed_documents = {
            current_id: item
            for current_id, item in completed_documents.items()
            if current_id == document_id
        }

    if not completed_documents:
        return []

    # Use the full completed-corpus signature so all workers can detect
    # uploads, completed processing, and deletions on their next query.
    signature = tuple(sorted(
        (
            current_id,
            str(item.get("updated_at", "")),
            int(item.get("total_chunks", 0) or 0)
        )
        for current_id, item in completed_documents.items()
    ))

    with _BM25_CACHE_LOCK:
        if _BM25_CORPUS_CACHE["signature"] != signature:
            stored_chunks = get_document_chunks()
            eligible_chunks = []

            all_completed_documents = {
                item.get("document_id"): item
                for item in documents
                if item.get("status") == "completed"
                and item.get("document_id")
            }

            for chunk in stored_chunks:
                source_document = all_completed_documents.get(
                    chunk.get("document_id")
                )
                content = chunk.get("content") or ""
                if not source_document or not content.strip():
                    continue

                chunk["filename"] = (
                    chunk.get("filename")
                    or source_document.get("filename", "")
                )
                eligible_chunks.append(chunk)

            tokenized_documents = [
                [
                    token for token in tokenize_text(chunk.get("content", ""))
                    if token not in STOP_WORDS and len(token) > 1
                ]
                for chunk in eligible_chunks
            ]

            document_frequencies = {}
            document_lengths = []
            for tokens in tokenized_documents:
                document_lengths.append(len(tokens))
                for term in set(tokens):
                    document_frequencies[term] = (
                        document_frequencies.get(term, 0) + 1
                    )

            average_document_length = (
                sum(document_lengths) / len(document_lengths)
                if document_lengths else 0.0
            )

            _BM25_CORPUS_CACHE.update({
                "signature": signature,
                "chunks": eligible_chunks,
                "tokens": tokenized_documents,
                "document_frequencies": document_frequencies,
                "average_document_length": average_document_length
            })

        cached_chunks = _BM25_CORPUS_CACHE["chunks"]
        cached_tokens = _BM25_CORPUS_CACHE["tokens"]
        cached_frequencies = _BM25_CORPUS_CACHE["document_frequencies"]
        cached_average_length = _BM25_CORPUS_CACHE["average_document_length"]

        indexed_items = [
            (chunk, tokens)
            for chunk, tokens in zip(cached_chunks, cached_tokens)
            if chunk.get("document_id") in completed_documents
        ]

    if not indexed_items:
        return []

    eligible_chunks = [item[0] for item in indexed_items]
    tokenized_documents = [item[1] for item in indexed_items]

    # Recompute document frequencies for a document-scoped query, but
    # reuse cached tokenization. Full-corpus queries reuse all cached stats.
    if document_id:
        document_frequencies = {}
        lengths = []
        for tokens in tokenized_documents:
            lengths.append(len(tokens))
            for term in set(tokens):
                document_frequencies[term] = (
                    document_frequencies.get(term, 0) + 1
                )
        average_document_length = (
            sum(lengths) / len(lengths) if lengths else 0.0
        )
    else:
        document_frequencies = cached_frequencies
        average_document_length = cached_average_length

    bm25_scores = calculate_bm25_scores(
        question=question,
        chunks=eligible_chunks,
        tokenized_documents=tokenized_documents,
        document_frequencies=document_frequencies,
        average_document_length=average_document_length
    )

    maximum_bm25_score = max(
        bm25_scores,
        default=0.0
    )

    candidates = []

    for chunk, bm25_score in zip(
        eligible_chunks,
        bm25_scores
    ):

        content = chunk["content"]

        exact_matches = [
            term
            for term in exact_terms
            if contains_exact_term(content, term)
        ]

        if not exact_matches and bm25_score <= 0:
            continue

        # Normalise BM25 for compatibility with the existing
        # hybrid retrieval score fields.
        normalized_bm25_score = (
            bm25_score / maximum_bm25_score
            if maximum_bm25_score > 0
            else 0.0
        )

        candidates.append({

            "document_id": chunk.get("document_id"),

            "filename": chunk.get("filename", ""),

            "chunk_id": chunk.get("chunk_id"),

            "content": content,

            "page_number": chunk.get("page_number"),

            "sheet_name": chunk.get("sheet_name"),

            "row_number": chunk.get("row_number"),

            "source_location": chunk.get("source_location"),

            "similarity_score": (
                1.0
                if exact_matches
                else round(normalized_bm25_score, 4)
            ),

            "exact_match_count": len(exact_matches),

            "exact_matches": exact_matches,

            "lexical_score": round(
                normalized_bm25_score,
                4
            ),

            "bm25_score": bm25_score,

            "semantic_score": 0.0,

            "retrieval_type": (
                "exact" if exact_matches else "bm25"
            )
        })

    candidates.sort(
        key=lambda item: (
            item["exact_match_count"],
            item["bm25_score"]
        ),
        reverse=True
    )

    return candidates[:top_k]


# ============================================================
# 18. COMBINE SEMANTIC AND KEYWORD RETRIEVAL
# ============================================================

def retrieve_relevant_chunks(
    question: str,
    document_id: str = None,
    top_k: int = DEFAULT_TOP_K,
    allowed_document_ids: set[str] | None = None
):
    """
    Combines semantic and BM25 retrieval using Reciprocal Rank
    Fusion (RRF). Exact literal matches receive priority.

    RRF combines ranked result lists without directly comparing
    raw cosine similarity and BM25 score scales.
    """

    if top_k < 1:
        raise ValueError(
            "top_k must be greater than zero."
        )

    query_embedding = generate_query_embedding(
        question
    )

    # Over-fetch before applying completed-document eligibility.
    # This avoids losing valid results when stale or failed document
    # vectors are present near the top of the semantic ranking.
    semantic_results = search_similar_chunks(
        query_embedding=query_embedding,
        top_k=min(top_k * 5, 50),
        document_id=document_id,
        allowed_document_ids=(
            list(allowed_document_ids)
            if allowed_document_ids is not None else None
        )
    )

    # Apply the same completed-document eligibility rule to semantic
    # results as keyword retrieval. This prevents stale or orphaned
    # ChromaDB vectors from being supplied to the language model.
    completed_document_ids = {
        document.get("document_id")
        for document in get_all_documents()
        if document.get("status") == "completed"
        and document.get("document_id")
    }

    if allowed_document_ids is not None:
        completed_document_ids.intersection_update(allowed_document_ids)

    semantic_results = [
        chunk
        for chunk in semantic_results
        if chunk.get("document_id") in completed_document_ids
        and (not document_id or chunk.get("document_id") == document_id)
        and chunk.get("chunk_id")
        and isinstance(chunk.get("content"), str)
        and chunk.get("content").strip()
    ][:top_k]

    keyword_results = retrieve_keyword_matches(
        question=question,
        document_id=document_id,
        top_k=top_k,
        allowed_document_ids=allowed_document_ids
    )

    # Keep only chunks with the identifiers and text required for
    # reliable source references and answer generation.
    keyword_results = [
        chunk
        for chunk in keyword_results
        if chunk.get("document_id")
        and chunk.get("chunk_id")
        and isinstance(chunk.get("content"), str)
        and chunk.get("content").strip()
    ]

    # RRF constant reduces the influence of small rank differences.
    rrf_constant = 60

    merged = {}

    def get_chunk_key(chunk):
        return (
            chunk.get("document_id"),
            chunk.get("chunk_id")
        )

    def ensure_candidate(chunk):
        key = get_chunk_key(chunk)

        if key not in merged:
            merged[key] = {
                **chunk,
                "semantic_score": 0.0,
                "lexical_score": 0.0,
                "bm25_score": 0.0,
                "exact_match_count": 0,
                "exact_matches": [],
                "semantic_rank": None,
                "keyword_rank": None,
                "rrf_score": 0.0,
                "retrieval_type": "unknown"
            }

        return merged[key]

    # Add semantic ranks and preserve the original cosine score.
    for rank, chunk in enumerate(
        semantic_results,
        start=1
    ):

        candidate = ensure_candidate(chunk)

        candidate["semantic_score"] = float(
            chunk.get("semantic_score")
            or chunk.get("similarity_score")
            or 0.0
        )

        candidate["semantic_rank"] = rank

        candidate["rrf_score"] += (
            1.0 / (rrf_constant + rank)
        )

    # Add BM25 ranks and exact-match information.
    for rank, chunk in enumerate(
        keyword_results,
        start=1
    ):

        candidate = ensure_candidate(chunk)

        candidate["lexical_score"] = float(
            chunk.get("lexical_score") or 0.0
        )

        candidate["bm25_score"] = float(
            chunk.get("bm25_score") or 0.0
        )

        candidate["exact_match_count"] = int(
            chunk.get("exact_match_count") or 0
        )

        candidate["exact_matches"] = (
            chunk.get("exact_matches") or []
        )

        candidate["keyword_rank"] = rank

        candidate["rrf_score"] += (
            1.0 / (rrf_constant + rank)
        )

    results = list(
        merged.values()
    )

    for candidate in results:

        has_semantic = (
            candidate["semantic_rank"] is not None
        )

        has_keyword = (
            candidate["keyword_rank"] is not None
        )

        if candidate["exact_match_count"] > 0:
            candidate["retrieval_type"] = "exact"

        elif has_semantic and has_keyword:
            candidate["retrieval_type"] = "hybrid"

        elif has_keyword:
            candidate["retrieval_type"] = "bm25"

        else:
            candidate["retrieval_type"] = "semantic"

        # Exact matches are prioritised. Remaining candidates
        # are ranked by fused retrieval score.
        candidate["similarity_score"] = (
            1.0
            if candidate["exact_match_count"] > 0
            else round(candidate["rrf_score"], 6)
        )

    results.sort(
        key=lambda item: (
            item.get("exact_match_count", 0) > 0,
            item.get("exact_match_count", 0),
            item.get("rrf_score", 0.0),
            item.get("semantic_score", 0.0),
            item.get("bm25_score", 0.0)
        ),
        reverse=True
    )

    return results[:top_k]


# ============================================================
# 19. BUILD RAG CONTEXT
# ============================================================

def build_rag_context(retrieved_chunks):
    """
    Combines retrieved chunks into one context string.
    Source information is retained for document references.
    """

    context_parts = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        location_parts = []

        if chunk.get("page_number") is not None:

            location_parts.append(
                f"Page: {chunk['page_number']}"
            )

        if chunk.get("sheet_name"):

            location_parts.append(
                f"Sheet: {chunk['sheet_name']}"
            )

        if chunk.get("row_number") is not None:

            location_parts.append(
                f"Row: {chunk['row_number']}"
            )

        if chunk.get("source_location"):

            location_parts.append(
                f"Location: {chunk['source_location']}"
            )

        location = "\n".join(
            location_parts
        )

        context_parts.append(
            f"""
Source {index}
Filename: {chunk.get('filename', 'Unknown')}
{location}

Content:
{chunk.get('content', '')}
"""
        )

    return "\n".join(
        context_parts
    )


# ============================================================
# 20. CALCULATE DOCUMENT RAG TOKEN USAGE AND API COST
# ============================================================

def _calculate_rag_usage(llm_result: dict) -> dict:
    """
    Calculates token usage and estimated Gemini API cost.

    Uses the same pricing configuration and calculation
    as the existing AI Tutor chat service.
    Ollama usage is tracked, but local inference has no
    Gemini API cost.
    """

    input_tokens = llm_result.get("input_tokens", 0) or 0
    output_tokens = llm_result.get("output_tokens", 0) or 0
    thoughts_tokens = llm_result.get("thoughts_tokens", 0) or 0
    tool_use_prompt_tokens = (
        llm_result.get("tool_use_prompt_tokens", 0) or 0
    )
    total_tokens = llm_result.get("total_tokens", 0) or 0

    provider = llm_result.get(
        "provider",
        settings.LLM_PROVIDER
    )

    # Gemini thinking tokens are included in billable output tokens.
    billable_output_tokens = output_tokens + thoughts_tokens

    if provider == "gemini":

        input_cost = (
            input_tokens
            * settings.GEMINI_INPUT_PRICE_PER_MILLION
        ) / 1_000_000

        output_cost = (
            billable_output_tokens
            * settings.GEMINI_OUTPUT_PRICE_PER_MILLION
        ) / 1_000_000

    else:

        input_cost = 0.0
        output_cost = 0.0

    return {
        "model": llm_result["model"],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "thoughts_tokens": thoughts_tokens,
        "tool_use_prompt_tokens": tool_use_prompt_tokens,
        "total_tokens": total_tokens,
        "input_cost_usd": round(input_cost, 8),
        "output_cost_usd": round(output_cost, 8),
        "total_cost_usd": round(input_cost + output_cost, 8),
    }


# ============================================================
# 21. GENERATE RAG ANSWER USING COMMON LLM SERVICE
# ============================================================

def generate_rag_answer(
    question: str,
    context: str,
    prompt_mode: str = "zero_shot",
    user_role: str = "learner",
    response_format: str = "text",
    reasoning_mode: bool = False,
    course_id: str = "dsa",
):
    """
    Generates a RAG answer using the shared CO4 prompt templates.

    The RAG pipeline retrieves and builds the learning context.
    The prompt builder combines that context with the system and
    user prompt templates before sending it to the common LLM service.
    """

    # The public course_id is the MongoDB ObjectId used for access
    # checks and document retrieval. Prompt configurations use stable
    # course keys (for example, "dsa"), so resolve the key separately.
    course = course_repository.get_course(course_id)
    prompt_course_id = course_id
    if course:
        configured_key = course.get("prompt_course_key")
        if configured_key:
            prompt_course_id = configured_key
        else:
            course_title = (course.get("title") or "").strip().casefold()
            for key, config in __import__(
                "app.prompts.course_prompt_configs",
                fromlist=["COURSE_PROMPT_CONFIGS"]
            ).COURSE_PROMPT_CONFIGS.items():
                if (config.get("display_name") or "").strip().casefold() == course_title:
                    prompt_course_id = key
                    break

    prompt = build_course_prompt(
        question=question,
        prompt_mode=prompt_mode,
        conversation_history="",
        learning_context=context,
        difficulty="beginner",
        user_role=user_role,
        reasoning_mode=reasoning_mode,
        course_id=prompt_course_id,
    )

    if response_format == "json":
        prompt += """

STRICT STRUCTURED OUTPUT REQUIREMENTS:
Return exactly one valid JSON object. Do not include Markdown fences, headings,
comments, explanations before or after the JSON, or any additional properties.
Use exactly these five properties, with these value types:
{
  "concept": "string: the topic or concept being explained",
  "explanation": "string: the complete student-friendly explanation",
  "code_example": "string: Java code when relevant, otherwise an empty string",
  "complexity": "string: relevant time/space complexity, otherwise Not applicable",
  "practice_question": "string: one related practice question, or an empty string"
}
All five properties are required. Every value must be a JSON string.
Do not use null, numbers, arrays or nested objects as property values.
Escape quotation marks and newlines correctly so the result is parseable JSON.
"""

    llm_result = generate_response(
        prompt
    )

    answer = llm_result.get("answer")

    if not isinstance(answer, str) or not answer.strip():

        raise RuntimeError(
            "The configured LLM returned an empty response."
        )

    if response_format == "json":
        structured_output = validate_structured_output(answer)
        llm_result["structured_output"] = structured_output
        llm_result["answer"] = json.dumps(structured_output, ensure_ascii=False)

    return llm_result

# ============================================================
# 22. ASK QUESTION USING RAG WITH MONGODB PERSISTENCE
# ============================================================

def get_accessible_document_ids(current_user: dict) -> set[str]:
    """Resolve completed RAG documents visible to the authenticated user."""
    role = current_user.get("role")
    user_id = str(current_user.get("_id", ""))
    documents = [
        item for item in get_all_documents()
        if item.get("status") == "completed" and item.get("document_id")
    ]
    if role == "admin":
        return {item["document_id"] for item in documents}

    courses = course_repository.list_courses()
    if role == "instructor":
        allowed_course_ids = {
            course["course_id"] for course in courses
            if course.get("is_active", True)
            and user_id in {
                str(value)
                for value in (
                    course.get("instructor_ids")
                    if course.get("instructor_ids") is not None
                    else ([course["instructor_id"]] if course.get("instructor_id") else [])
                )
            }
        }
    elif role == "learner":
        allowed_course_ids = {
            course["course_id"] for course in courses
            if course.get("is_active", True)
            and user_id in {str(value) for value in course.get("enrolled_learner_ids", [])}
        }
    else:
        return set()

    # Unassigned legacy documents are intentionally Admin-only.
    return {
        item["document_id"] for item in documents
        if item.get("course_id") in allowed_course_ids
    }


def ask_document_question(
    question: str,
    user_id: str,
    conversation_id: str = None,
    document_id: str = None,
    top_k: int = DEFAULT_TOP_K,
    prompt_mode: str = "zero_shot",
    response_format: str = "text",
    enable_llm_judge: bool = False,
    reasoning_mode: bool = False,
    course_id: str = "dsa",
    current_user: dict | None = None
):
    """
    Executes document-based question answering.

    MongoDB stores:
        1. Document RAG conversations.
        2. User questions.
        3. Assistant answers.
        4. Retrieved source references.
        5. Message processing status.

    ChromaDB continues to store document vectors.
    """

    if not question or not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    if not user_id or not str(user_id).strip():
        raise ValueError(
            "User ID is required."
        )

    if top_k < 1:
        raise ValueError(
            "top_k must be greater than zero."
        )

    question = question.strip()
    user_id = str(user_id).strip()

    # --------------------------------------------------------
    # STEP 1: Enforce role and course-level document access
    # --------------------------------------------------------

    if current_user is None:
        raise ValueError("Authenticated user context is required.")

    allowed_document_ids = get_accessible_document_ids(current_user)
    if not allowed_document_ids:
        raise ValueError("No completed learning materials are available to your account.")

    # Restrict retrieval to the selected course as well as the user's access.
    accessible_documents = [
        item for item in get_all_documents()
        if item.get("document_id") in allowed_document_ids
        and item.get("status") == "completed"
        and str(item.get("course_id", "")) == str(course_id)
    ]
    allowed_document_ids = {
        item["document_id"] for item in accessible_documents
    }
    if not allowed_document_ids:
        raise ValueError("No completed learning materials are available for the selected course.")
    if document_id and document_id not in allowed_document_ids:
        raise ValueError("Document not found or access denied for the selected course.")

    # --------------------------------------------------------
    # STEP 2: Validate selected document
    # --------------------------------------------------------

    if document_id:

        document = get_document_by_id(
            document_id
        )

        if not document:
            raise ValueError(
                "Document not found."
            )

        if document.get("status") != "completed":
            raise ValueError(
                "The selected document is not ready."
            )

    # --------------------------------------------------------
    # STEP 2: Find or create document RAG conversation
    # --------------------------------------------------------

    if conversation_id:

        conversation = find_conversation_by_id(
            conversation_id
        )

        if not conversation:
            raise ValueError(
                "Conversation not found."
            )

        if str(conversation.get("user_id")) != user_id:
            raise ValueError(
                "You are not authorized to access this conversation."
            )

        if conversation.get(
            "conversation_type",
            "chat"
        ) != "document_rag":

            raise ValueError(
                "The provided conversation is not a document RAG conversation."
            )

    else:

        title = question[:60]

        conversation_data = create_conversation_document(
            user_id=user_id,
            title=title,
            conversation_type="document_rag"
        )

        conversation_id = create_conversation(
            conversation_data
        )

    # --------------------------------------------------------
    # STEP 3: Save user question before retrieval
    # --------------------------------------------------------

    user_message_data = create_message_document(
        conversation_id=conversation_id,
        user_id=user_id,
        role="user",
        content=question,
        message_type="document_rag",
        document_ids=(
            [document_id]
            if document_id
            else []
        ),
        status="processing"
    )

    user_message_id = create_message(
        user_message_data
    )

    # --------------------------------------------------------
    # STEP 4: Retrieve relevant document chunks
    # --------------------------------------------------------

    try:

        retrieval_start = time.perf_counter()

        retrieved_chunks = retrieve_relevant_chunks(
            question=question,
            document_id=document_id,
            top_k=top_k,
            allowed_document_ids=allowed_document_ids
        )

        retrieval_latency = round(
            (time.perf_counter() - retrieval_start) * 1000,
            2
        )

        if not retrieved_chunks:
            raise ValueError(
                "No relevant document content was found."
            )

        # ----------------------------------------------------
        # STEP 5: Build document context
        # ----------------------------------------------------

        context = build_rag_context(
            retrieved_chunks
        )

        # ----------------------------------------------------
        # STEP 6: Generate answer using common LLM service
        # ----------------------------------------------------

        inference_start = time.perf_counter()

        llm_result = generate_rag_answer(
            question=question,
            context=context,
            prompt_mode=prompt_mode,
            user_role=current_user.get("role"),
            response_format=response_format,
            reasoning_mode=reasoning_mode,
            course_id=course_id,
        )

        inference_latency = round(
            (time.perf_counter() - inference_start) * 1000,
            2
        )

        answer = llm_result["answer"]
        model_name = llm_result["model"]
        structured_output = llm_result.get("structured_output")
        evaluation = evaluate_answer_checklist(question, answer, retrieved_context=context)
        if enable_llm_judge:
            evaluation["llm_judge"] = judge_answer(question, answer)

        # ----------------------------------------------------
        # STEP 7: Calculate token usage and estimated API cost
        # ----------------------------------------------------

        usage = _calculate_rag_usage(
            llm_result
        )

        # ----------------------------------------------------
        # STEP 8: Prepare retrieved source references
        # ----------------------------------------------------

        sources = []

        for chunk in retrieved_chunks:

            sources.append(
                RetrievedSource(
                    document_id=chunk["document_id"],
                    filename=chunk["filename"],
                    chunk_id=chunk["chunk_id"],
                    page_number=chunk.get("page_number"),
                    sheet_name=chunk.get("sheet_name"),
                    row_number=chunk.get("row_number"),
                    source_location=chunk.get("source_location"),
                    content=chunk["content"],
                    similarity_score=chunk.get("similarity_score")
                )
            )

        # ----------------------------------------------------
        # STEP 9: Save assistant answer in MongoDB
        # ----------------------------------------------------

        source_documents = [
            source.model_dump()
            for source in sources
        ]

        assistant_message_data = create_message_document(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=answer,
            message_type="document_rag",
            document_ids=list({
                chunk["document_id"]
                for chunk in retrieved_chunks
            }),
            sources=source_documents,
            status="completed"
        )

        create_message(
            assistant_message_data
        )

        # The answer is now persisted. Mark the question completed
        # before writing secondary analytics so an analytics failure
        # cannot incorrectly mark a successful answer as failed.
        update_message_status(
            user_message_id,
            "completed"
        )

        # ----------------------------------------------------
        # STEP 10: Save usage and conversation activity metadata
        # ----------------------------------------------------

        try:
            usage_document = create_usage_document(
                user_id=user_id,
                conversation_id=conversation_id,
                model=usage["model"],
                input_tokens=usage["input_tokens"],
                output_tokens=usage["output_tokens"],
                thoughts_tokens=usage["thoughts_tokens"],
                tool_use_prompt_tokens=usage["tool_use_prompt_tokens"],
                total_tokens=usage["total_tokens"],
                input_cost_usd=usage["input_cost_usd"],
                output_cost_usd=usage["output_cost_usd"],
                total_cost_usd=usage["total_cost_usd"]
            )

            create_usage_record(usage_document)

            update_conversation(
                conversation_id,
                {
                    "updated_at": datetime.now(timezone.utc)
                }
            )

        except Exception:
            # Answer and messages are already saved. Keep the successful
            # response intact and record the secondary persistence failure.
            logger.exception(
                "RAG answer saved, but usage or conversation metadata "
                "could not be updated."
            )

        # ----------------------------------------------------
        # STEP 12: Return RAG response
        # ----------------------------------------------------

        return RAGQuestionResponse(
            success=True,
            conversation_id=conversation_id,
            question=question,
            answer=answer,
            retrieved_chunks=len(retrieved_chunks),
            sources=sources,
            model=model_name,
            inference_latency_ms=inference_latency,
            structured_output=structured_output,
            evaluation=evaluation
        )

    except Exception as error:

        # Preserve the user question and mark it as failed.
        try:

            update_message_status(
                user_message_id,
                "failed",
                str(error)
            )

        except Exception:

            logger.exception(
                "Unable to update failed RAG message status."
            )

        logger.exception(
            "Document RAG question processing failed."
        )

        raise