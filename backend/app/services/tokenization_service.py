from functools import lru_cache

from transformers import (
    GPT2Tokenizer,
    BertTokenizer,
    XLMRobertaTokenizer,
)

from app.core.config import settings


# Tokenizers are loaded only when first requested and then reused.


@lru_cache(maxsize=1)
def load_bpe_tokenizer():
    return GPT2Tokenizer.from_pretrained(
        settings.BPE_TOKENIZER_MODEL_NAME
    )


@lru_cache(maxsize=1)
def load_wordpiece_tokenizer():
    return BertTokenizer.from_pretrained(
        settings.WORDPIECE_TOKENIZER_MODEL_NAME
    )


@lru_cache(maxsize=1)
def load_unigram_tokenizer():
    return XLMRobertaTokenizer.from_pretrained(
        settings.UNIGRAM_TOKENIZER_MODEL_NAME
    )


def tokenize_text(text: str, algorithm: str):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input text cannot be empty")

    if algorithm == "word":
        tokens = text.split()
    elif algorithm == "character":
        tokens = list(text)
    elif algorithm == "bpe":
        tokens = load_bpe_tokenizer().tokenize(text)
    elif algorithm == "wordpiece":
        tokens = load_wordpiece_tokenizer().tokenize(text)
    elif algorithm == "unigram":
        tokens = load_unigram_tokenizer().tokenize(text)
    else:
        raise ValueError("Unsupported tokenization algorithm")

    return {
        "success": True,
        "original_text": text,
        "algorithm": algorithm,
        "tokens": tokens,
        "token_count": len(tokens),
    }
