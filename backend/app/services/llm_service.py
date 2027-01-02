# ============================================================
# 1. IMPORT REQUIRED LIBRARIES
# ============================================================

import logging
import time

from typing import Any

import requests

from app.core.config import settings

from app.integrations.gemini_client import (
    client,
    GEMINI_MODEL
)


logger = logging.getLogger(__name__)


# ============================================================
# 2. LLM CONFIGURATION
# ============================================================

# Number of retry attempts for temporary Gemini API failures.
MAX_RETRIES = settings.LLM_MAX_RETRIES

# Delay between retry attempts.
RETRY_DELAY_SECONDS = settings.LLM_RETRY_DELAY_SECONDS

# Select the configured LLM provider.
LLM_PROVIDER = settings.LLM_PROVIDER.lower()

# Select the model configured for the active provider.
LLM_MODEL = (
    settings.LLM_MODEL.strip()
    if settings.LLM_MODEL.strip()
    else (
        GEMINI_MODEL
        if LLM_PROVIDER == "gemini"
        else settings.OLLAMA_MODEL
    )
)

# Ollama server configuration.
OLLAMA_BASE_URL = settings.OLLAMA_BASE_URL.rstrip("/")


# ============================================================
# 3. EXTRACT API ERROR STATUS
# ============================================================

def _get_error_status(error: Exception) -> int | None:
    """
    Extracts an HTTP status code from a Gemini/API exception.
    """

    status_code = getattr(
        error,
        "status_code",
        None
    )

    if status_code is None:
        status_code = getattr(
            error,
            "code",
            None
        )

    try:

        return (
            int(status_code)
            if status_code is not None
            else None
        )

    except (TypeError, ValueError):

        return None


# ============================================================
# 4. IDENTIFY RETRYABLE ERRORS
# ============================================================

def _is_retryable_error(error: Exception) -> bool:
    """
    Identifies temporary network and API errors.

    Invalid input and non-transient errors should not
    trigger repeated requests.
    """

    if isinstance(
        error,
        (TimeoutError, ConnectionError)
    ):
        return True

    status_code = _get_error_status(error)

    return status_code in {
        429,
        500,
        502,
        503,
        504
    }


# ============================================================
# 5. EXTRACT GEMINI TOKEN USAGE
# ============================================================

def _extract_usage(response: Any) -> dict:
    """
    Extracts token usage information from Gemini responses.

    Returns zero values when usage metadata is unavailable.
    """

    usage = getattr(
        response,
        "usage_metadata",
        None
    )

    if usage is None:

        return {
            "input_tokens": 0,
            "output_tokens": 0,
            "thoughts_tokens": 0,
            "tool_use_prompt_tokens": 0,
            "total_tokens": 0,
        }

    return {

        "input_tokens": (
            getattr(
                usage,
                "prompt_token_count",
                0
            ) or 0
        ),

        "output_tokens": (
            getattr(
                usage,
                "candidates_token_count",
                0
            ) or 0
        ),

        "thoughts_tokens": (
            getattr(
                usage,
                "thoughts_token_count",
                0
            ) or 0
        ),

        "tool_use_prompt_tokens": (
            getattr(
                usage,
                "tool_use_prompt_token_count",
                0
            ) or 0
        ),

        "total_tokens": (
            getattr(
                usage,
                "total_token_count",
                0
            ) or 0
        ),
    }


# ============================================================
# 6. GENERATE RESPONSE USING GEMINI
# ============================================================

def _generate_gemini_response(
    prompt: str
) -> dict:
    """
    Generates an answer using the Gemini API.

    Retries temporary network and API failures.
    """

    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        try:

            logger.info(
                "Sending request to Gemini. Model=%s Attempt=%s",
                LLM_MODEL,
                attempt
            )

            response = client.models.generate_content(
                model=LLM_MODEL,
                contents=prompt
            )

            try:
                answer = response.text

            except Exception:

                logger.exception(
                    "Unable to extract text from Gemini response."
                )

                answer = None

            if not isinstance(answer, str) or not answer.strip():

                raise RuntimeError(
                    "Gemini returned an empty response. "
                    "The request may have been blocked or no text was generated."
                )

            usage = _extract_usage(
                response
            )

            logger.info(
                "Gemini response generated successfully. "
                "Input tokens=%s Output tokens=%s Total tokens=%s",
                usage["input_tokens"],
                usage["output_tokens"],
                usage["total_tokens"]
            )

            return {
                "answer": answer.strip(),
                "model": LLM_MODEL,
                **usage
            }

        except ValueError:
            raise

        except RuntimeError:
            raise

        except Exception as error:

            retryable = _is_retryable_error(
                error
            )

            logger.exception(
                "Gemini API request failed. "
                "Attempt=%s Retryable=%s",
                attempt,
                retryable
            )

            if not retryable or attempt == MAX_RETRIES:

                raise RuntimeError(
                    "Unable to generate a response from Gemini. "
                    "Please try again later."
                ) from error

            delay = RETRY_DELAY_SECONDS * attempt

            logger.warning(
                "Retrying Gemini request in %s seconds.",
                delay
            )

            time.sleep(delay)

    raise RuntimeError(
        "Gemini response generation failed."
    )


# ============================================================
# 7. GENERATE RESPONSE USING OLLAMA
# ============================================================

def _generate_ollama_response(
    prompt: str
) -> dict:
    """
    Generates an answer using a locally running Ollama model.

    Ollama exposes a local HTTP API. The configured model
    must already be available in the local Ollama installation.
    """

    if not LLM_MODEL:
        raise RuntimeError(
            "No model is configured for the Ollama provider."
        )

    endpoint = (
        f"{OLLAMA_BASE_URL}/api/generate"
    )

    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "stream": False
    }

    try:

        logger.info(
            "Sending request to Ollama. Model=%s",
            LLM_MODEL
        )

        response = requests.post(
            endpoint,
            json=payload,
            timeout=settings.OLLAMA_REQUEST_TIMEOUT_SECONDS
        )

        response.raise_for_status()

        result = response.json()

        answer = result.get(
            "response",
            ""
        )

        if not isinstance(answer, str) or not answer.strip():

            raise RuntimeError(
                "Ollama returned an empty response."
            )

        return {
            "answer": answer.strip(),
            "model": LLM_MODEL,

            # Ollama usage fields are returned when available.
            "input_tokens": result.get(
                "prompt_eval_count",
                0
            ) or 0,

            "output_tokens": result.get(
                "eval_count",
                0
            ) or 0,

            "thoughts_tokens": 0,

            "tool_use_prompt_tokens": 0,

            "total_tokens": (
                (result.get("prompt_eval_count", 0) or 0)
                +
                (result.get("eval_count", 0) or 0)
            )
        }

    except requests.exceptions.ConnectionError as error:

        raise RuntimeError(
            "Unable to connect to Ollama. "
            "Ensure Ollama is running on the configured local URL."
        ) from error

    except requests.exceptions.Timeout as error:

        raise RuntimeError(
            "Ollama request timed out."
        ) from error

    except requests.exceptions.HTTPError as error:

        raise RuntimeError(
            f"Ollama API request failed: {error}"
        ) from error

    except requests.exceptions.RequestException as error:

        raise RuntimeError(
            f"Ollama communication failed: {error}"
        ) from error


# ============================================================
# 8. COMMON LLM RESPONSE FUNCTION
# ============================================================

def generate_response(
    prompt: str
) -> dict:
    """
    Common LLM interface for the AI Tutor backend.

    The configured provider determines which model is used.

    Supported providers:
        1. Gemini
        2. Ollama

    Existing chat service can continue using this function
    without needing provider-specific implementation details.
    """

    if not isinstance(prompt, str) or not prompt.strip():

        raise ValueError(
            "Prompt cannot be empty."
        )

    provider = LLM_PROVIDER

    logger.info(
        "LLM request received. Provider=%s",
        provider
    )

    start_time = time.perf_counter()

    if provider == "gemini":

        result = _generate_gemini_response(
            prompt
        )

    elif provider == "ollama":

        result = _generate_ollama_response(
            prompt
        )

    else:

        raise ValueError(
            f"Unsupported LLM provider: {provider}. "
            "Supported providers are Gemini and Ollama."
        )

    generation_latency = round(
        (time.perf_counter() - start_time) * 1000,
        2
    )

    result["provider"] = provider
    result["generation_latency_ms"] = generation_latency

    logger.info(
        "LLM response generated. Provider=%s Model=%s Latency=%sms",
        provider,
        result["model"],
        generation_latency
    )

    return result