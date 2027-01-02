import logging
import threading
import time

import torch
from sentence_transformers import SentenceTransformer

from app.core.config import settings


EMBEDDING_MODEL_NAME = settings.EMBEDDING_MODEL_NAME
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_embedding_model = None
_embedding_model_lock = threading.Lock()
logger = logging.getLogger(__name__)


def get_embedding_model():
    """Load the configured embedding model once and reuse it."""
    global _embedding_model

    if _embedding_model is None:
        with _embedding_model_lock:
            if _embedding_model is None:
                started = time.perf_counter()
                logger.info(
                    "Initialising embedding model %s on %s",
                    EMBEDDING_MODEL_NAME,
                    DEVICE,
                )

                model = SentenceTransformer(
                    EMBEDDING_MODEL_NAME,
                    device=DEVICE,
                    cache_folder=settings.huggingface_cache_path,
                )

                _embedding_model = model
                logger.info(
                    "Embedding model initialised in %.2f ms",
                    (time.perf_counter() - started) * 1000,
                )

    return _embedding_model


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Convert document chunks into normalised vector embeddings."""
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
        model = get_embedding_model()
        embeddings = model.encode(
            texts,
            batch_size=settings.EMBEDDING_BATCH_SIZE,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        logger.info(
            "Generated %s document embeddings in %.2f ms",
            len(texts),
            (time.perf_counter() - started) * 1000,
        )
        return embeddings.tolist()

    except Exception as error:
        raise RuntimeError(
            f"Document embedding generation failed: {error}"
        ) from error


def generate_query_embedding(text: str) -> list[float]:
    """Convert a student question using the same embedding model."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Query text cannot be empty.")

    started = time.perf_counter()

    try:
        model = get_embedding_model()
        embedding = model.encode(
            text,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        logger.info(
            "Generated query embedding in %.2f ms",
            (time.perf_counter() - started) * 1000,
        )
        return embedding.tolist()

    except Exception as error:
        raise RuntimeError(
            f"Query embedding generation failed: {error}"
        ) from error


def get_embedding_model_info():
    """Return metadata from the actual loaded embedding model."""
    model = get_embedding_model()
    return {
        "model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": model.get_sentence_embedding_dimension(),
        "device": DEVICE,
        "normalization": True,
    }
