
import logging

from fastapi import APIRouter, HTTPException, status

from app.controllers.transformer_controller import (
    encoder_controller,
    decoder_controller,
    seq2seq_generation_controller,
    translation_controller,
    autoregressive_controller,
)

from app.schemas.transformer_schema import (
    TransformerRequest,
    TransformerGenerationRequest,
    Seq2SeqGenerationRequest,
    TranslationRequest,
    AutoregressiveRequest,
    EncoderResponse,
    GenerationResponse,
    Seq2SeqGenerationResponse,
    TranslationResponse,
    AutoregressiveResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/transformer",
)


# =====================================================
# COMMON ERROR HANDLER
# =====================================================

def handle_transformer_error(error: Exception, operation: str):
    if isinstance(error, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    logger.error(
        "%s failed: %s",
        operation,
        str(error),
        exc_info=True,
    )

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"{operation} failed. Please try again.",
    ) from error


# =====================================================
# 1. BERT - ENCODER
# =====================================================

@router.post(
    "/encoder",
    response_model=EncoderResponse,
    summary="BERT Encoder - Text Encoding",
    description="Encodes the input with BERT. Submit non-empty text to view tokens, embedding dimensions, pooled embedding shape, attention-layer details and inference time. The model loads on first use.",,
        tags=["Public - Transformer"])
def bert_encoder(request: TransformerRequest):
    try:
        return encoder_controller(text=request.text)

    except Exception as error:
        handle_transformer_error(error, "BERT encoding")


# =====================================================
# 2. GPT-2 - DECODER TEXT GENERATION
# =====================================================

@router.post(
    "/decoder",
    response_model=GenerationResponse,
    summary="GPT-2 Decoder - Text Generation",
    description="Generates text with GPT-2. Provide a prompt and set max_new_tokens. Use do_sample=true for sampling with temperature and top_p, or false for greedy decoding. The model loads on first use.",,
        tags=["Public - Transformer"])
def gpt2_decoder(request: TransformerGenerationRequest):
    try:
        return decoder_controller(
            text=request.text,
            max_new_tokens=request.max_new_tokens,
            do_sample=request.do_sample,
            temperature=request.temperature,
            top_p=request.top_p,
        )

    except Exception as error:
        handle_transformer_error(error, "GPT-2 text generation")


# =====================================================
# 3. FLAN-T5 - ENCODER-DECODER TEXT GENERATION
# =====================================================

@router.post(
    "/seq2seq-generate",
    response_model=Seq2SeqGenerationResponse,
    summary="FLAN-T5 - Encoder-Decoder Text Generation",
    description="Runs instruction-based text generation with FLAN-T5. Provide a task such as explaining, summarising or answering a question and set max_new_tokens. The model loads on first use.",,
        tags=["Public - Transformer"])
def flan_t5_generation(request: Seq2SeqGenerationRequest):
    try:
        return seq2seq_generation_controller(
            text=request.text,
            max_new_tokens=request.max_new_tokens,
        )

    except Exception as error:
        handle_transformer_error(
            error,
            "FLAN-T5 text generation",
        )


# =====================================================
# 4. mT5 - MULTILINGUAL TRANSLATION
# =====================================================

@router.post(
    "/translate",
    response_model=TranslationResponse,
    summary="mT5 - Multilingual Translation",
    description="Translates text using the configured mT5 checkpoint. Select source_language and target_language from the configured language list. This implementation supports English-to-other-language and other-language-to-English directions. The model loads on first use.",,
        tags=["Public - Transformer"])
def mt5_translation(request: TranslationRequest):
    try:
        return translation_controller(
            text=request.text,
            source_language=request.source_language,
            target_language=request.target_language,
            max_new_tokens=request.max_new_tokens,
        )

    except Exception as error:
        handle_transformer_error(error, "mT5 translation")


# =====================================================
# 5. GPT-2 - AUTOREGRESSIVE GENERATION
# =====================================================

@router.post(
    "/autoregressive",
    response_model=AutoregressiveResponse,
    summary="GPT-2 - Autoregressive Decoding Strategies",
    description="Demonstrates GPT-2 autoregressive generation. Choose greedy, random, temperature, top_k, top_p or beam_search and adjust the relevant parameters. The response includes generated tokens and step details where available. The model loads on first use.",,
        tags=["Public - Transformer"])
def autoregressive_generation(request: AutoregressiveRequest):
    try:
        return autoregressive_controller(
            text=request.text,
            max_new_tokens=request.max_new_tokens,
            strategy=request.strategy,
            temperature=request.temperature,
            top_k=request.top_k,
            top_p=request.top_p,
            num_beams=request.num_beams,
        )

    except Exception as error:
        handle_transformer_error(
            error,
            "Autoregressive generation",
        )
