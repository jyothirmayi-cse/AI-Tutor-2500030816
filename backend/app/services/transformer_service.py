
"""
Transformer Service

Provides encoder-only, decoder-only and encoder-decoder transformer
operations for the AI Tutor project.

All model names and Hugging Face cache settings are read from the
central application configuration.
"""

# =====================================================
# 1. IMPORTS AND CONFIGURATION
# =====================================================

import logging
import time
from functools import lru_cache

import torch
from transformers import (
    AutoTokenizer,
    AutoModel,
    AutoModelForCausalLM,
    AutoModelForSeq2SeqLM,
)

from app.core.config import settings


logger = logging.getLogger(__name__)

# Select GPU when available. Otherwise, use CPU.
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Read model names from central configuration.
BERT_MODEL_NAME = settings.BERT_MODEL_NAME
GPT2_MODEL_NAME = settings.GPT2_MODEL_NAME
FLAN_T5_MODEL_NAME = settings.FLAN_T5_MODEL_NAME
MT5_MODEL_NAME = settings.MT5_MODEL_NAME

# Common input and generation limits.
MAX_INPUT_LENGTH = settings.TRANSFORMER_MAX_INPUT_LENGTH
MAX_GENERATION_TOKENS = settings.TRANSFORMER_MAX_GENERATION_TOKENS

# Store downloaded Hugging Face models in the configured directory.
MODEL_CACHE_DIR = str(settings.huggingface_cache_path)

SUPPORTED_LANGUAGES = {
    "English",
    "Hindi",
    "Telugu",
    "Tamil",
    "Kannada",
    "Malayalam",
    "Marathi",
    "Spanish",
    "Chinese",
    "Arabic",
    "Russian",
    "Afrikaans",
}


# =====================================================
# 2. LAZY MODEL LOADING
# =====================================================

# Models are loaded only when their corresponding operation is requested.
# lru_cache prevents repeated downloads and model initialisation.


@lru_cache(maxsize=1)
def load_bert():
    """Load and cache the BERT tokenizer and encoder model."""

    logger.info("Loading BERT model: %s", BERT_MODEL_NAME)
    start_time = time.perf_counter()

    tokenizer = AutoTokenizer.from_pretrained(
        BERT_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    )

    model = AutoModel.from_pretrained(
        BERT_MODEL_NAME,
        output_attentions=True,
        cache_dir=MODEL_CACHE_DIR,
    ).to(DEVICE)

    model.eval()

    logger.info(
        "BERT loaded successfully in %.2f seconds",
        time.perf_counter() - start_time,
    )

    return tokenizer, model


@lru_cache(maxsize=1)
def load_gpt2():
    """Load and cache the GPT-2 tokenizer and causal language model."""

    logger.info("Loading GPT-2 model: %s", GPT2_MODEL_NAME)
    start_time = time.perf_counter()

    tokenizer = AutoTokenizer.from_pretrained(
        GPT2_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    )

    model = AutoModelForCausalLM.from_pretrained(
        GPT2_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    ).to(DEVICE)

    # GPT-2 does not define a separate padding token by default.
    tokenizer.pad_token = tokenizer.eos_token
    model.config.pad_token_id = tokenizer.eos_token_id

    model.eval()

    logger.info(
        "GPT-2 loaded successfully in %.2f seconds",
        time.perf_counter() - start_time,
    )

    return tokenizer, model


@lru_cache(maxsize=1)
def load_flan_t5():
    """Load and cache the FLAN-T5 sequence-to-sequence model."""

    logger.info("Loading FLAN-T5 model: %s", FLAN_T5_MODEL_NAME)
    start_time = time.perf_counter()

    tokenizer = AutoTokenizer.from_pretrained(
        FLAN_T5_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    )

    model = AutoModelForSeq2SeqLM.from_pretrained(
        FLAN_T5_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    ).to(DEVICE)

    model.eval()

    logger.info(
        "FLAN-T5 loaded successfully in %.2f seconds",
        time.perf_counter() - start_time,
    )

    return tokenizer, model


@lru_cache(maxsize=1)
def load_mt5():
    """Load and cache the multilingual mT5 model."""

    logger.info("Loading mT5 model: %s", MT5_MODEL_NAME)
    start_time = time.perf_counter()

    tokenizer = AutoTokenizer.from_pretrained(
        MT5_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    )

    model = AutoModelForSeq2SeqLM.from_pretrained(
        MT5_MODEL_NAME,
        cache_dir=MODEL_CACHE_DIR,
    ).to(DEVICE)

    model.eval()

    logger.info(
        "mT5 loaded successfully in %.2f seconds",
        time.perf_counter() - start_time,
    )

    return tokenizer, model


# =====================================================
# 3. COMMON UTILITIES
# =====================================================

def validate_text(text: str):
    """Ensure that the supplied input contains valid text."""

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input text cannot be empty")


def validate_generation_length(max_new_tokens: int):
    """Validate the maximum number of tokens to generate."""

    if not 1 <= max_new_tokens <= MAX_GENERATION_TOKENS:
        raise ValueError(
            f"max_new_tokens must be between 1 and "
            f"{MAX_GENERATION_TOKENS}"
        )


def get_latency(start_time: float) -> float:
    """Calculate elapsed inference time in milliseconds."""

    return round((time.perf_counter() - start_time) * 1000, 2)


# =====================================================
# 4. ENCODER-ONLY TRANSFORMER - BERT
# =====================================================

def encode_text(text: str):
    """Encode input text and return BERT representation details."""

    validate_text(text)

    tokenizer, model = load_bert()
    start_time = time.perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_LENGTH,
        return_attention_mask=True,
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    with torch.inference_mode():
        outputs = model(
            **inputs,
            output_attentions=True,
        )

    hidden_states = outputs.last_hidden_state

    tokens = tokenizer.convert_ids_to_tokens(
        inputs["input_ids"][0].tolist()
    )

    # Calculate a mean-pooled embedding while ignoring padding tokens.
    attention_mask = inputs["attention_mask"].unsqueeze(-1)

    pooled_embedding = (
        (hidden_states * attention_mask).sum(dim=1)
        / attention_mask.sum(dim=1).clamp(min=1)
    )

    attention_layers = [
        {
            "layer": index + 1,
            "attention_shape": list(attention.shape),
            "number_of_heads": attention.shape[1],
        }
        for index, attention in enumerate(outputs.attentions)
    ]

    return {
        "success": True,
        "model": BERT_MODEL_NAME,
        "architecture": "Encoder-only Transformer",
        "original_text": text,
        "tokens": tokens,
        "token_count": len(tokens),
        "embedding_dimension": hidden_states.shape[-1],
        "embedding_shape": list(hidden_states.shape),
        "pooled_embedding_shape": list(pooled_embedding.shape),
        "attention_layers": attention_layers,
        "inference_latency_ms": get_latency(start_time),
    }


# =====================================================
# 5. DECODER-ONLY TRANSFORMER - GPT-2
# TEXT GENERATION
# =====================================================

def generate_text(
    text: str,
    max_new_tokens: int = 50,
    do_sample: bool = True,
    temperature: float = 0.7,
    top_p: float = 0.9,
):
    """Generate text using the GPT-2 causal language model."""

    validate_text(text)
    validate_generation_length(max_new_tokens)

    if temperature <= 0:
        raise ValueError("Temperature must be greater than zero")

    if not 0 < top_p <= 1:
        raise ValueError("top_p must be between 0 and 1")

    tokenizer, model = load_gpt2()
    start_time = time.perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_LENGTH,
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    generation_args = {
        "max_new_tokens": max_new_tokens,
        "pad_token_id": tokenizer.eos_token_id,
        "eos_token_id": tokenizer.eos_token_id,
    }

    if do_sample:
        generation_args.update({
            "do_sample": True,
            "temperature": temperature,
            "top_p": top_p,
        })
    else:
        generation_args.update({
            "do_sample": False,
            "num_beams": 1,
        })

    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            **generation_args,
        )

    input_length = inputs["input_ids"].shape[1]
    generated_ids = output_ids[0][input_length:]

    return {
        "success": True,
        "model": GPT2_MODEL_NAME,
        "architecture": "Decoder-only Transformer",
        "task": "Text Generation",
        "original_text": text,
        "generated_text": tokenizer.decode(
            output_ids[0],
            skip_special_tokens=True,
        ),
        "input_token_count": input_length,
        "generated_token_count": generated_ids.shape[0],
        "generation_method": "sampling" if do_sample else "greedy",
        "inference_latency_ms": get_latency(start_time),
    }


# =====================================================
# 6. ENCODER-DECODER TRANSFORMER - FLAN-T5
# =====================================================

def seq2seq_generate(
    text: str,
    max_new_tokens: int = 100,
):
    """Generate instruction-based text using FLAN-T5."""

    validate_text(text)
    validate_generation_length(max_new_tokens)

    tokenizer, model = load_flan_t5()
    start_time = time.perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_LENGTH,
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            num_beams=settings.TRANSFORMER_SEQ2SEQ_NUM_BEAMS,
            early_stopping=True,
        )

    generated_text = tokenizer.decode(
        output_ids[0],
        skip_special_tokens=True,
    )

    return {
        "success": True,
        "model": FLAN_T5_MODEL_NAME,
        "architecture": "Encoder-decoder Transformer",
        "task": "Instruction-based Text Generation",
        "original_text": text,
        "generated_text": generated_text,
        "input_token_count": inputs["input_ids"].shape[1],
        "generated_token_count": output_ids.shape[1],
        "generation_method": "beam_search",
        "inference_latency_ms": get_latency(start_time),
    }


# =====================================================
# 7. ENCODER-DECODER TRANSFORMER - mT5
# MULTILINGUAL ENGLISH-PIVOT TRANSLATION
# =====================================================

def translate_text(
    text: str,
    source_language: str,
    target_language: str,
    max_new_tokens: int = 100,
):
    """Translate text between English and a supported language."""

    validate_text(text)
    validate_generation_length(max_new_tokens)

    source_language = source_language.strip().title()
    target_language = target_language.strip().title()

    if source_language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported source language: {source_language}. "
            f"Configured languages: "
            f"{', '.join(sorted(SUPPORTED_LANGUAGES))}"
        )

    if target_language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported target language: {target_language}. "
            f"Configured languages: "
            f"{', '.join(sorted(SUPPORTED_LANGUAGES))}"
        )

    if source_language == target_language:
        raise ValueError(
            "Source and target languages must be different."
        )

    if (
        source_language != "English"
        and target_language != "English"
    ):
        raise ValueError(
            "This endpoint supports English-to-language and "
            "language-to-English translation only. Direct translation "
            "between two non-English languages is not supported."
        )

    task_input = (
        f"translate {source_language} to {target_language}: {text}"
    )

    tokenizer, model = load_mt5()
    start_time = time.perf_counter()

    inputs = tokenizer(
        task_input,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_LENGTH,
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            num_beams=settings.TRANSFORMER_TRANSLATION_NUM_BEAMS,
            early_stopping=True,
        )

    translated_text = tokenizer.decode(
        output_ids[0],
        skip_special_tokens=True,
    )

    return {
        "success": True,
        "model": MT5_MODEL_NAME,
        "architecture": "Encoder-decoder Transformer",
        "task": "Multilingual Translation",
        "original_text": text,
        "source_language": source_language,
        "target_language": target_language,
        "translated_text": translated_text,
        "input_token_count": inputs["input_ids"].shape[1],
        "generated_token_count": output_ids.shape[1],
        "generation_method": "beam_search",
        "num_beams": settings.TRANSFORMER_TRANSLATION_NUM_BEAMS,
        "inference_latency_ms": get_latency(start_time),
    }


# =====================================================
# 8. AUTOREGRESSIVE GENERATION - GPT-2
# SIX DECODING STRATEGIES
# =====================================================

SUPPORTED_STRATEGIES = {
    "greedy",
    "random",
    "temperature",
    "top_k",
    "top_p",
    "beam_search",
}


def _filter_top_k(logits: torch.Tensor, top_k: int):
    """Retain only the top-k token logits."""

    if top_k < 1:
        raise ValueError("top_k must be greater than zero")

    top_k = min(top_k, logits.shape[-1])
    values, _ = torch.topk(logits, top_k)
    threshold = values[:, -1].unsqueeze(-1)

    return logits.masked_fill(
        logits < threshold,
        float("-inf"),
    )


def _filter_top_p(logits: torch.Tensor, top_p: float):
    """Retain tokens until the cumulative probability reaches top-p."""

    if not 0 < top_p <= 1:
        raise ValueError("top_p must be between 0 and 1")

    sorted_logits, sorted_indices = torch.sort(
        logits,
        descending=True,
        dim=-1,
    )

    sorted_probabilities = torch.softmax(
        sorted_logits,
        dim=-1,
    )

    cumulative_probabilities = torch.cumsum(
        sorted_probabilities,
        dim=-1,
    )

    remove_tokens = cumulative_probabilities > top_p

    # Keep the first token that crosses the probability threshold.
    remove_tokens[..., 1:] = remove_tokens[..., :-1].clone()
    remove_tokens[..., 0] = False

    indices_to_remove = torch.zeros_like(
        remove_tokens
    ).scatter(
        dim=-1,
        index=sorted_indices,
        src=remove_tokens,
    )

    return logits.masked_fill(
        indices_to_remove,
        float("-inf"),
    )


def demonstrate_autoregressive_generation(
    text: str,
    max_new_tokens: int = 5,
    strategy: str = "greedy",
    temperature: float = 1.0,
    top_k: int = 50,
    top_p: float = 0.9,
    num_beams: int = 3,
):
    """Demonstrate GPT-2 autoregressive generation strategies."""

    validate_text(text)
    validate_generation_length(max_new_tokens)

    if strategy not in SUPPORTED_STRATEGIES:
        raise ValueError(
            f"Unsupported strategy. Choose from: "
            f"{', '.join(sorted(SUPPORTED_STRATEGIES))}"
        )

    if temperature <= 0:
        raise ValueError("Temperature must be greater than zero")

    if not 0 < top_p <= 1:
        raise ValueError("top_p must be between 0 and 1")

    if top_k < 1:
        raise ValueError("top_k must be at least 1")

    if not 2 <= num_beams <= 10:
        raise ValueError("num_beams must be between 2 and 10")

    tokenizer, model = load_gpt2()
    start_time = time.perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_LENGTH,
    )

    input_ids = inputs["input_ids"].to(DEVICE)
    sequence_length = input_ids.shape[1]

    # Illustrate unrestricted attention versus causal attention.
    unrestricted_mask = torch.ones(
        (sequence_length, sequence_length),
        dtype=torch.int64,
    )

    causal_mask = torch.tril(unrestricted_mask)

    mask_details = {
        "sequence_length": sequence_length,
        "without_causal_masking": unrestricted_mask.tolist(),
        "with_causal_masking": causal_mask.tolist(),
        "explanation": (
            "GPT-2 internally applies causal masking so each "
            "token can attend only to previous tokens and itself."
        ),
    }

    # Beam search uses the Transformers generation implementation.
    if strategy == "beam_search":
        with torch.inference_mode():
            output_ids = model.generate(
                input_ids=input_ids,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                num_beams=num_beams,
                early_stopping=True,
                pad_token_id=tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )

        generated_ids = output_ids[0][input_ids.shape[1]:]

        return {
            "success": True,
            "model": GPT2_MODEL_NAME,
            "architecture": "Decoder-only Autoregressive Transformer",
            "original_text": text,
            "strategy": strategy,
            "causal_masking_demonstration": mask_details,
            "generated_text": tokenizer.decode(
                output_ids[0],
                skip_special_tokens=True,
            ),
            "generated_token_count": generated_ids.shape[0],
            "generation_steps": [],
            "generation_parameters": {
                "temperature": None,
                "top_k": None,
                "top_p": None,
            },
            "note": (
                "Beam search evaluates multiple candidate sequences. "
                "Individual next-token probabilities are not reported."
            ),
            "inference_latency_ms": get_latency(start_time),
        }

    # Generate one token at a time for the other five strategies.
    generated_ids = input_ids.clone()
    generation_steps = []

    for step in range(max_new_tokens):
        attention_mask = torch.ones_like(generated_ids)

        with torch.inference_mode():
            outputs = model(
                input_ids=generated_ids,
                attention_mask=attention_mask,
            )

        logits = outputs.logits[:, -1, :]

        if strategy in {"greedy", "random"}:
            filtered_logits = logits
        elif strategy == "temperature":
            filtered_logits = logits / temperature
        elif strategy == "top_k":
            filtered_logits = _filter_top_k(logits, top_k)
        elif strategy == "top_p":
            filtered_logits = _filter_top_p(logits, top_p)

        probabilities = torch.softmax(
            filtered_logits,
            dim=-1,
        )

        if strategy == "greedy":
            next_token_id = torch.argmax(
                probabilities,
                dim=-1,
                keepdim=True,
            )
        else:
            next_token_id = torch.multinomial(
                probabilities,
                num_samples=1,
            )

        token_id = next_token_id.item()
        token_probability = probabilities[0, token_id].item()

        predicted_token = tokenizer.decode(
            [token_id],
            skip_special_tokens=False,
        )

        generation_steps.append({
            "step": step + 1,
            "predicted_token": predicted_token,
            "token_id": token_id,
            "probability": round(token_probability, 6),
        })

        generated_ids = torch.cat(
            [generated_ids, next_token_id],
            dim=-1,
        )

        if token_id == tokenizer.eos_token_id:
            break

    return {
        "success": True,
        "model": GPT2_MODEL_NAME,
        "architecture": "Decoder-only Autoregressive Transformer",
        "original_text": text,
        "strategy": strategy,
        "causal_masking_demonstration": mask_details,
        "generation_steps": generation_steps,
        "generated_text": tokenizer.decode(
            generated_ids[0],
            skip_special_tokens=True,
        ),
        "generated_token_count": len(generation_steps),
        "generation_parameters": {
            "temperature": temperature if strategy == "temperature" else None,
            "top_k": top_k if strategy == "top_k" else None,
            "top_p": top_p if strategy == "top_p" else None,
        },
        "inference_latency_ms": get_latency(start_time),
    }
