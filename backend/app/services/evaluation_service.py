
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

import math
import re
import time

from collections import Counter

from app.integrations.embedding_integration import (
    generate_query_embedding
)

from app.integrations.chroma_integration import (
    search_similar_chunks,
    get_document_collection
)

from app.schemas.evaluation_schema import (
    EvaluationQuestionResult,
    RetrievalMethodResult,
    RetrievalMethodSummary,
    RAGEvaluationRequest,
    RAGEvaluationResponse,
    EvaluationChunk,
    RetrievedEvaluationChunk
)

from app.repositories.document_repository import (
    get_document_by_id
)


# ============================================================
# 2. BM25 CONFIGURATION
# ============================================================

BM25_K1 = 1.5
BM25_B = 0.75

# Reciprocal Rank Fusion constant.
RRF_K = 60


# ============================================================
# 3. TEXT TOKENIZATION
# ============================================================

def tokenize_text(text: str) -> list[str]:
    """
    Converts text into lowercase alphanumeric tokens.

    BM25 uses these tokens to calculate lexical relevance.
    """

    return re.findall(
        r"[a-z0-9]+",
        text.casefold()
    )


# ============================================================
# 4. PRECISION@K
# ============================================================

def calculate_precision_at_k(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    top_k: int
) -> float:
    """
    Calculates the proportion of retrieved top-K chunks
    that are relevant.
    """

    if top_k <= 0:
        return 0.0

    relevant_retrieved = sum(
        1
        for chunk_id in retrieved_ids[:top_k]
        if chunk_id in relevant_ids
    )

    return round(
        relevant_retrieved / top_k,
        4
    )


# ============================================================
# 5. RECALL@K
# ============================================================

def calculate_recall_at_k(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    top_k: int
) -> float:
    """
    Calculates the proportion of all relevant chunks
    retrieved within the top-K results.
    """

    if not relevant_ids:
        return 0.0

    relevant_retrieved = sum(
        1
        for chunk_id in retrieved_ids[:top_k]
        if chunk_id in relevant_ids
    )

    return round(
        relevant_retrieved / len(relevant_ids),
        4
    )


# ============================================================
# 6. MEAN RECIPROCAL RANK
# ============================================================

def calculate_reciprocal_rank(
    retrieved_ids: list[str],
    relevant_ids: set[str]
) -> float:
    """
    Returns the reciprocal rank of the first relevant chunk.
    """

    for rank, chunk_id in enumerate(
        retrieved_ids,
        start=1
    ):

        if chunk_id in relevant_ids:
            return round(1 / rank, 4)

    return 0.0


# ============================================================
# 7. GET DOCUMENT CHUNKS FOR EVALUATION
# ============================================================

def get_document_chunks_for_evaluation(
    document_id: str
):
    """
    Retrieves stored ChromaDB chunks for a document.

    These chunk IDs can be used to prepare evaluation
    ground-truth data.
    """

    document = get_document_by_id(
        document_id
    )

    if not document:
        raise ValueError(
            "Document not found."
        )

    if document.get("status") != "completed":
        raise ValueError(
            "Document is not ready for evaluation."
        )

    collection = get_document_collection()

    try:

        stored = collection.get(
            where={
                "document_id": document_id
            },
            include=[
                "documents",
                "metadatas"
            ]
        )

        ids = stored.get("ids", []) or []
        contents = stored.get("documents", []) or []
        metadatas = stored.get("metadatas", []) or []

        chunks = []

        for chunk_id, content, metadata in zip(
            ids,
            contents,
            metadatas
        ):

            chunks.append(
                EvaluationChunk(
                    chunk_id=chunk_id,
                    document_id=metadata.get(
                        "document_id",
                        document_id
                    ),
                    filename=metadata.get(
                        "filename",
                        document.get("filename", "")
                    ),
                    page_number=metadata.get(
                        "page_number"
                    ),
                    content=content or ""
                )
            )

        return {
            "success": True,
            "document_id": document_id,
            "total_chunks": len(chunks),
            "chunks": chunks
        }

    except Exception as error:

        raise RuntimeError(
            f"Unable to retrieve document chunks: {error}"
        ) from error


# ============================================================
# 8. LOAD EVALUATION CORPUS
# ============================================================

def load_evaluation_corpus(
    document_id: str = None
):
    """
    Loads document chunks from ChromaDB.

    If document_id is provided, only that document's
    chunks are loaded.

    Otherwise, all stored document chunks are loaded.
    """

    collection = get_document_collection()

    try:

        if document_id:

            stored = collection.get(
                where={
                    "document_id": document_id
                },
                include=[
                    "documents",
                    "metadatas"
                ]
            )

        else:

            stored = collection.get(
                include=[
                    "documents",
                    "metadatas"
                ]
            )

        ids = stored.get("ids", []) or []
        contents = stored.get("documents", []) or []
        metadatas = stored.get("metadatas", []) or []

        corpus = []

        for chunk_id, content, metadata in zip(
            ids,
            contents,
            metadatas
        ):

            corpus.append({
                "chunk_id": chunk_id,
                "document_id": metadata.get("document_id"),
                "filename": metadata.get("filename", ""),
                "page_number": metadata.get("page_number"),
                "content": content or "",
                "metadata": metadata
            })

        return corpus

    except Exception as error:

        raise RuntimeError(
            f"Unable to load evaluation corpus: {error}"
        ) from error


# ============================================================
# 9. VALIDATE GROUND-TRUTH CHUNK IDS
# ============================================================

def validate_relevant_chunk_ids(
    relevant_ids: set[str],
    corpus_ids: set[str],
    question: str
):
    """
    Ensures that every ground-truth chunk ID belongs
    to the selected evaluation corpus.
    """

    invalid_ids = relevant_ids - corpus_ids

    if invalid_ids:

        raise ValueError(
            f"Invalid relevant chunk IDs for question "
            f"'{question}': {sorted(invalid_ids)}"
        )


# ============================================================
# 10. BM25 DOCUMENT FREQUENCY
# ============================================================

def calculate_document_frequency(
    tokenized_documents: list[list[str]]
):
    """
    Calculates the number of documents containing each term.
    """

    frequencies = Counter()

    for tokens in tokenized_documents:

        for token in set(tokens):
            frequencies[token] += 1

    return frequencies


# ============================================================
# 11. BM25 SPARSE RETRIEVAL
# ============================================================

def retrieve_bm25_chunks(
    question: str,
    corpus: list[dict],
    top_k: int
):
    """
    Implements BM25 sparse retrieval.

    BM25 ranks chunks using:
        - Term frequency
        - Inverse document frequency
        - Document length normalization

    No external BM25 package is required.
    """

    query_tokens = tokenize_text(
        question
    )

    if not query_tokens or not corpus:
        return []

    tokenized_documents = [
        tokenize_text(chunk["content"])
        for chunk in corpus
    ]

    total_documents = len(
        tokenized_documents
    )

    document_frequency = calculate_document_frequency(
        tokenized_documents
    )

    document_lengths = [
        len(tokens)
        for tokens in tokenized_documents
    ]

    average_document_length = (
        sum(document_lengths) / total_documents
        if total_documents else 0
    )

    if average_document_length == 0:
        return []

    results = []

    # Calculate BM25 score for every document chunk.
    for index, tokens in enumerate(
        tokenized_documents
    ):

        term_frequency = Counter(
            tokens
        )

        document_length = document_lengths[index]

        score = 0.0

        for term in query_tokens:

            frequency = term_frequency.get(
                term,
                0
            )

            if frequency == 0:
                continue

            df = document_frequency.get(
                term,
                0
            )

            # BM25 inverse document frequency.
            idf = math.log(
                1 + (
                    total_documents - df + 0.5
                ) / (
                    df + 0.5
                )
            )

            numerator = (
                frequency * (BM25_K1 + 1)
            )

            denominator = (
                frequency
                + BM25_K1 * (
                    1 - BM25_B
                    + BM25_B * (
                        document_length
                        / average_document_length
                    )
                )
            )

            score += idf * (
                numerator / denominator
            )

        if score > 0:

            chunk = dict(
                corpus[index]
            )

            chunk["similarity_score"] = round(
                score,
                4
            )

            chunk["sparse_score"] = score

            results.append(chunk)

    results.sort(
        key=lambda item: item["sparse_score"],
        reverse=True
    )

    return results[:top_k]


# ============================================================
# 12. RECIPROCAL RANK FUSION
# ============================================================

def reciprocal_rank_fusion(
    dense_results: list[dict],
    sparse_results: list[dict],
    top_k: int
):
    """
    Combines dense and sparse rankings using RRF.

    RRF Score:
        1 / (RRF_K + Dense Rank)
        +
        1 / (RRF_K + Sparse Rank)

    Chunks appearing in both result lists receive
    contributions from both rankings.
    """

    fused_scores = {}
    chunk_lookup = {}

    # Add dense ranking contributions.
    for rank, chunk in enumerate(
        dense_results,
        start=1
    ):

        chunk_id = chunk["chunk_id"]

        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0.0)
            + 1 / (RRF_K + rank)
        )

        chunk_lookup[chunk_id] = chunk

    # Add sparse ranking contributions.
    for rank, chunk in enumerate(
        sparse_results,
        start=1
    ):

        chunk_id = chunk["chunk_id"]

        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0.0)
            + 1 / (RRF_K + rank)
        )

        if chunk_id not in chunk_lookup:
            chunk_lookup[chunk_id] = chunk

    ranked_ids = sorted(
        fused_scores,
        key=lambda chunk_id: fused_scores[chunk_id],
        reverse=True
    )

    results = []

    for chunk_id in ranked_ids[:top_k]:

        chunk = dict(
            chunk_lookup[chunk_id]
        )

        chunk["similarity_score"] = round(
            fused_scores[chunk_id],
            6
        )

        chunk["rrf_score"] = fused_scores[chunk_id]

        results.append(chunk)

    return results


# ============================================================
# 13. CONVERT RESULTS INTO EVALUATION DETAILS
# ============================================================

def prepare_retrieval_method_result(
    retrieved_chunks: list[dict],
    relevant_ids: set[str],
    top_k: int,
    retrieval_latency: float
):
    """
    Calculates metrics and prepares retrieved chunk details
    for one retrieval method.
    """

    retrieved_ids = [
        chunk["chunk_id"]
        for chunk in retrieved_chunks
    ]

    precision = calculate_precision_at_k(
        retrieved_ids,
        relevant_ids,
        top_k
    )

    recall = calculate_recall_at_k(
        retrieved_ids,
        relevant_ids,
        top_k
    )

    reciprocal_rank = calculate_reciprocal_rank(
        retrieved_ids,
        relevant_ids
    )

    retrieved_contents = []

    for chunk in retrieved_chunks:

        chunk_id = chunk["chunk_id"]

        retrieved_contents.append(
            RetrievedEvaluationChunk(
                chunk_id=chunk_id,
                document_id=chunk["document_id"],
                filename=chunk["filename"],
                page_number=chunk.get("page_number"),
                content=chunk.get("content", ""),
                similarity_score=chunk.get("similarity_score"),
                is_relevant=chunk_id in relevant_ids
            )
        )

    return RetrievalMethodResult(
        retrieved_chunks=len(retrieved_chunks),
        retrieved_chunk_ids=retrieved_ids,
        retrieved_contents=retrieved_contents,
        precision_at_k=precision,
        recall_at_k=recall,
        reciprocal_rank=reciprocal_rank,
        retrieval_latency_ms=round(
            retrieval_latency,
            2
        )
    )


# ============================================================
# 14. RUN COMPARATIVE RAG EVALUATION
# ============================================================

def run_rag_evaluation(
    request: RAGEvaluationRequest
):
    """
    Evaluates three retrieval approaches:

    1. Dense retrieval using ChromaDB.
    2. Sparse retrieval using BM25.
    3. Hybrid retrieval using Reciprocal Rank Fusion.

    Metrics:
        - Precision@K
        - Recall@K
        - Mean Reciprocal Rank
        - Retrieval latency
    """

    # --------------------------------------------------------
    # STEP 1: Validate selected document
    # --------------------------------------------------------

    if request.document_id:

        document = get_document_by_id(
            request.document_id
        )

        if not document:
            raise ValueError(
                "Document not found."
            )

        if document.get("status") != "completed":

            raise ValueError(
                "The selected document is not ready for evaluation."
            )

    # --------------------------------------------------------
    # STEP 2: Load evaluation corpus
    # --------------------------------------------------------

    corpus = load_evaluation_corpus(
        request.document_id
    )

    if not corpus:
        raise ValueError(
            "No document chunks available for evaluation."
        )

    corpus_ids = {
        chunk["chunk_id"]
        for chunk in corpus
    }

    question_results = []

    # Store metrics separately for each method.
    method_metrics = {
        "dense": [],
        "sparse": [],
        "hybrid": []
    }

    # --------------------------------------------------------
    # STEP 3: Evaluate every question
    # --------------------------------------------------------

    for evaluation_question in request.questions:

        question = evaluation_question.question.strip()

        if not question:
            raise ValueError(
                "Evaluation question cannot be empty."
            )

        relevant_ids = set(
            evaluation_question.relevant_chunk_ids
        )

        if len(relevant_ids) != len(
            evaluation_question.relevant_chunk_ids
        ):

            raise ValueError(
                f"Duplicate relevant chunk IDs found: {question}"
            )

        # Validate ground-truth chunk IDs.
        validate_relevant_chunk_ids(
            relevant_ids,
            corpus_ids,
            question
        )

        # ----------------------------------------------------
        # STEP 4: DENSE RETRIEVAL
        # ----------------------------------------------------

        dense_start = time.perf_counter()

        query_embedding = generate_query_embedding(
            question
        )

        dense_results = search_similar_chunks(
            query_embedding=query_embedding,
            top_k=request.top_k,
            document_id=request.document_id
        )

        dense_latency = (
            time.perf_counter() - dense_start
        ) * 1000

        # ----------------------------------------------------
        # STEP 5: SPARSE BM25 RETRIEVAL
        # ----------------------------------------------------

        sparse_start = time.perf_counter()

        sparse_results = retrieve_bm25_chunks(
            question=question,
            corpus=corpus,
            top_k=request.top_k
        )

        sparse_latency = (
            time.perf_counter() - sparse_start
        ) * 1000

        # ----------------------------------------------------
        # STEP 6: HYBRID RETRIEVAL USING RRF
        # ----------------------------------------------------

        hybrid_start = time.perf_counter()

        hybrid_results = reciprocal_rank_fusion(
            dense_results=dense_results,
            sparse_results=sparse_results,
            top_k=request.top_k
        )

        hybrid_latency = (
            time.perf_counter() - hybrid_start
        ) * 1000

        # ----------------------------------------------------
        # STEP 7: CALCULATE METHOD METRICS
        # ----------------------------------------------------

        dense_evaluation = prepare_retrieval_method_result(
            dense_results,
            relevant_ids,
            request.top_k,
            dense_latency
        )

        sparse_evaluation = prepare_retrieval_method_result(
            sparse_results,
            relevant_ids,
            request.top_k,
            sparse_latency
        )

        hybrid_evaluation = prepare_retrieval_method_result(
            hybrid_results,
            relevant_ids,
            request.top_k,
            hybrid_latency
        )

        # ----------------------------------------------------
        # STEP 8: STORE METRICS FOR AVERAGING
        # ----------------------------------------------------

        method_metrics["dense"].append(
            dense_evaluation
        )

        method_metrics["sparse"].append(
            sparse_evaluation
        )

        method_metrics["hybrid"].append(
            hybrid_evaluation
        )

        # ----------------------------------------------------
        # STEP 9: STORE QUESTION RESULT
        # ----------------------------------------------------

        question_results.append(
            EvaluationQuestionResult(
                question=question,
                expected_relevant_chunks=len(relevant_ids),
                retrieval_methods={
                    "dense": dense_evaluation,
                    "sparse": sparse_evaluation,
                    "hybrid": hybrid_evaluation
                }
            )
        )

    # ========================================================
    # 15. CALCULATE AVERAGE METRICS
    # ========================================================

    def average(values):

        if not values:
            return 0.0

        return round(
            sum(values) / len(values),
            4
        )

    comparison = {}

    for method, results in method_metrics.items():

        comparison[method] = RetrievalMethodSummary(

            average_precision_at_k=average([
                result.precision_at_k
                for result in results
            ]),

            average_recall_at_k=average([
                result.recall_at_k
                for result in results
            ]),

            mean_reciprocal_rank=average([
                result.reciprocal_rank
                for result in results
            ]),

            average_retrieval_latency_ms=average([
                result.retrieval_latency_ms
                for result in results
            ])
        )

    # ========================================================
    # 16. RETURN COMPARATIVE EVALUATION RESPONSE
    # ========================================================

    return RAGEvaluationResponse(
        success=True,
        evaluation_type=(
            "Dense vs Sparse BM25 vs Hybrid RRF Evaluation"
        ),
        total_questions=len(question_results),
        top_k=request.top_k,
        comparison=comparison,
        results=question_results
    )
