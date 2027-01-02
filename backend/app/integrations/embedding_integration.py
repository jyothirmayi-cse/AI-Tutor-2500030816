# ============================================================
# 1. IMPORT REQUIRED LIBRARIES
# ============================================================

import logging
import threading
import time

import torch
from sentence_transformers import SentenceTransformer

from app.core.config import settings


# ============================================================
# 2. EMBEDDING MODEL CONFIGURATION
# ============================================================

# Load the embedding model name from central application settings.
# This allows us to change the model through the .env file
# without modifying the Python implementation.

EMBEDDING_MODEL_NAME = settings.EMBEDDING_MODEL_NAME

# all-MiniLM-L6-v2 generates 384-dimensional embeddings.
EMBEDDING_DIMENSION = 384

# Automatically identify whether GPU or CPU is available.
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Maintain one shared model instance throughout the application.
# This avoids repeatedly loading the model for every request.

_embedding_model = None

# Prevent multiple requests from loading the model simultaneously.
_embedding_model_lock = threading.Lock()

logger = logging.getLogger(__name__)


# ============================================================
# 3. LOAD AND REUSE THE EMBEDDING MODEL
# ============================================================

def get_embedding_model():
    """
    Loads the pretrained Sentence Transformer model only once.

    First request:
        Loads the model into memory.

    Subsequent requests:
        Reuses the already-loaded model.

    This reduces repeated model initialisation overhead.
    """

    global _embedding_model

    # Check whether the model has already been loaded.
    if _embedding_model is None:

        # Use a lock to prevent simultaneous model initialisation.
        with _embedding_model_lock:

            # Double-check after acquiring the lock.
            if _embedding_model is None:

                started = time.perf_counter()

                logger.info(
                    "Initialising embedding model %s on %s",
                    EMBEDDING_MODEL_NAME,
                    DEVICE,
                )

                # Load the pretrained model from Hugging Face.
                # The cache folder avoids unnecessary repeated downloads.
                _embedding_model = SentenceTransformer(
                    EMBEDDING_MODEL_NAME,
                    device=DEVICE,
                    cache_folder=settings.huggingface_cache_path,
                )

                elapsed_time = (
                    time.perf_counter() - started
                ) * 1000

                logger.info(
                    "Embedding model initialised in %.2f ms",
                    elapsed_time,
                )

    return _embedding_model


# ============================================================
# 4. GENERATE DOCUMENT EMBEDDINGS
# ============================================================

def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Converts multiple document chunks into vector embeddings.

    AI Tutor usage:
        1. Student uploads a document.
        2. Document is divided into smaller chunks.
        3. This function converts each chunk into an embedding.
        4. Generated embeddings are stored in ChromaDB.

    Returns:
        List of normalised 384-dimensional vectors.
    """

    # Validate the input before processing.
    if not texts:
        raise ValueError("Text list cannot be empty.")

    if not all(
        isinstance(item, str) and item.strip()
        for item in texts
    ):
        raise ValueError(
            "All document chunks must contain non-empty text."
        )

    started = time.perf_counter()

    try:

        # Retrieve the cached embedding model.
        model = get_embedding_model()

        # Generate embeddings in batches.
        # Normalisation makes vector similarity calculations consistent.
        embeddings = model.encode(
            texts,
            batch_size=settings.EMBEDDING_BATCH_SIZE,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        elapsed_time = (
            time.perf_counter() - started
        ) * 1000

        logger.info(
            "Generated %s document embeddings in %.2f ms",
            len(texts),
            elapsed_time,
        )

        return embeddings.tolist()

    except Exception as error:

        raise RuntimeError(
            f"Document embedding generation failed: {error}"
        ) from error


# ============================================================
# 5. GENERATE USER QUERY EMBEDDING
# ============================================================

def generate_query_embedding(text: str) -> list[float]:
    """
    Converts a student's question into a vector embedding.

    AI Tutor usage:
        1. Student submits a question about uploaded material.
        2. This function converts the question into an embedding.
        3. ChromaDB uses the embedding to retrieve similar chunks.

    Important:
        The same embedding model and normalisation settings
        must be used for both document chunks and user queries.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Query text cannot be empty.")

    started = time.perf_counter()

    try:

        # Reuse the same model used for document embeddings.
        model = get_embedding_model()

        embedding = model.encode(
            text,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        elapsed_time = (
            time.perf_counter() - started
        ) * 1000

        logger.info(
            "Generated query embedding in %.2f ms",
            elapsed_time,
        )

        return embedding.tolist()

    except Exception as error:

        raise RuntimeError(
            f"Query embedding generation failed: {error}"
        ) from error


# ============================================================
# 6. GET EMBEDDING MODEL INFORMATION
# ============================================================

def get_embedding_model_info():
    """
    Returns information about the currently configured
    embedding model.

    Useful for checking the model configuration and device.
    """

    return {
        "model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "device": DEVICE,
        "normalization": True,
    }