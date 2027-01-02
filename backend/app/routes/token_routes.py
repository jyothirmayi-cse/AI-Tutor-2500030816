from fastapi import APIRouter

from app.schemas.token_schema import (
    TokenizationRequest,
    TokenizationResponse
)
from app.controllers.token_controller import (
    tokenize_text_controller
)

router = APIRouter(
    prefix="/tokenization"
)


@router.post(
    "/",
    response_model=TokenizationResponse,
    summary="Perform text tokenization",
    description="Provide text and select word, character, bpe, wordpiece or unigram. The response returns the tokens and token count. Tokenizer models may download on first use.",
        tags=["Public - Tokenization"])
def tokenize_text(request: TokenizationRequest):
    return tokenize_text_controller(request)