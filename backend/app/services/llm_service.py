"""Provider-independent LLM generation with bounded retries and fallback."""

import logging
import random
import time
from typing import Any, Callable

import requests

from app.core.config import settings
from app.integrations.gemini_client import client, GEMINI_MODEL


logger = logging.getLogger(__name__)

# Process-local circuit breaker. A failed provider is temporarily skipped.
_provider_open_until: dict[str, float] = {}


def _error_status(error: Exception) -> int | None:
    status = getattr(error, "status_code", None)
    if status is None:
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", None)
    if status is None:
        status = getattr(error, "code", None)
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _is_retryable(error: Exception) -> bool:
    if isinstance(
        error,
        (
            TimeoutError,
            ConnectionError,
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
        ),
    ):
        return True
    return _error_status(error) in {408, 409, 425, 429, 500, 502, 503, 504}


def _extract_gemini_usage(response: Any) -> dict:
    usage = getattr(response, "usage_metadata", None)
    return {
        "input_tokens": getattr(usage, "prompt_token_count", 0) or 0,
        "output_tokens": getattr(usage, "candidates_token_count", 0) or 0,
        "thoughts_tokens": getattr(usage, "thoughts_token_count", 0) or 0,
        "tool_use_prompt_tokens": getattr(
            usage, "tool_use_prompt_token_count", 0
        ) or 0,
        "total_tokens": getattr(usage, "total_token_count", 0) or 0,
    }


def _generate_gemini(prompt: str) -> dict:
    model = settings.LLM_MODEL.strip() or GEMINI_MODEL
    response = client.models.generate_content(model=model, contents=prompt)
    answer = response.text
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Gemini returned an empty response.")
    return {
        "answer": answer.strip(),
        "model": model,
        **_extract_gemini_usage(response),
    }


def _generate_groq(prompt: str) -> dict:
    if not settings.GROQ_API_KEY.strip():
        raise RuntimeError("Groq is not configured: GROQ_API_KEY is missing.")

    model = settings.GROQ_MODEL.strip()
    if not model:
        raise RuntimeError("GROQ_MODEL is not configured.")

    response = requests.post(
        f"{settings.GROQ_BASE_URL.rstrip('/')}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        },
        timeout=settings.GROQ_REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    choices = payload.get("choices") or []
    answer = (
        choices[0].get("message", {}).get("content", "")
        if choices else ""
    )
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Groq returned an empty response.")

    usage = payload.get("usage") or {}
    return {
        "answer": answer.strip(),
        "model": model,
        "input_tokens": usage.get("prompt_tokens", 0) or 0,
        "output_tokens": usage.get("completion_tokens", 0) or 0,
        "thoughts_tokens": 0,
        "tool_use_prompt_tokens": 0,
        "total_tokens": usage.get("total_tokens", 0) or 0,
    }


def _generate_ollama_model(prompt: str, model: str) -> dict:
    response = requests.post(
        f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=settings.OLLAMA_REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    answer = payload.get("response", "")
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError(f"Ollama model {model} returned an empty response.")

    input_tokens = payload.get("prompt_eval_count", 0) or 0
    output_tokens = payload.get("eval_count", 0) or 0
    return {
        "answer": answer.strip(),
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "thoughts_tokens": 0,
        "tool_use_prompt_tokens": 0,
        "total_tokens": input_tokens + output_tokens,
    }


def _provider_available(provider: str) -> bool:
    if provider == "groq" and not settings.GROQ_API_KEY.strip():
        return False
    if provider == "ollama":
        return bool(settings.OLLAMA_MODEL.strip())
    return True


def _run_with_retries(
    provider: str,
    generator: Callable[[], dict],
) -> dict:
    last_error: Exception | None = None
    attempts = settings.LLM_MAX_RETRIES

    for attempt in range(1, attempts + 1):
        try:
            result = generator()
            _provider_open_until.pop(provider, None)
            return result
        except Exception as error:
            last_error = error
            retryable = _is_retryable(error)
            logger.warning(
                "LLM provider request failed. provider=%s attempt=%s/%s "
                "retryable=%s error=%s",
                provider, attempt, attempts, retryable, error,
            )
            if not retryable or attempt == attempts:
                break

            delay = min(
                settings.LLM_RETRY_DELAY_SECONDS * (2 ** (attempt - 1)),
                8.0,
            )
            time.sleep(delay + random.uniform(0, min(delay * 0.25, 0.5)))

    cooldown = settings.LLM_PROVIDER_COOLDOWN_SECONDS
    if cooldown > 0:
        _provider_open_until[provider] = time.monotonic() + cooldown
    raise RuntimeError(
        f"{provider} provider failed after {attempts} attempt(s): {last_error}"
    ) from last_error


def _provider_chain() -> list[str]:
    configured = settings.LLM_PROVIDER.strip().lower()
    supported = ["gemini", "groq", "ollama"]
    if configured not in supported:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{configured}'. "
            f"Choose one of: {', '.join(supported)}."
        )
    return [configured] + [name for name in supported if name != configured]


def generate_response(prompt: str) -> dict:
    """Try the selected provider, then the remaining configured fallbacks.

    Default order is Gemini -> Groq -> Ollama. Gemini and Groq cloud calls
    have bounded per-attempt timeouts. Ollama receives a longer local timeout
    to allow model loading and generation on the learner/developer machine.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    started = time.perf_counter()
    failures: list[str] = []

    for provider in _provider_chain():
        if not _provider_available(provider):
            logger.info("Skipping unconfigured LLM provider: %s", provider)
            continue

        if _provider_open_until.get(provider, 0.0) > time.monotonic():
            logger.warning("Skipping provider in cooldown: %s", provider)
            failures.append(f"{provider}: circuit breaker open")
            continue

        try:
            if provider == "gemini":
                generator = lambda: _generate_gemini(prompt)
            elif provider == "groq":
                generator = lambda: _generate_groq(prompt)
            else:
                generator = lambda: _generate_ollama_model(
                    prompt, settings.OLLAMA_MODEL
                )

            try:
                result = _run_with_retries(provider, generator)
            except Exception:
                if provider != "ollama":
                    raise
                alternative = settings.OLLAMA_ALTERNATIVE_MODEL.strip()
                if not alternative or alternative == settings.OLLAMA_MODEL:
                    raise
                logger.warning(
                    "Primary Ollama model failed; trying alternative model=%s",
                    alternative,
                )
                result = _run_with_retries(
                    "ollama_alternative",
                    lambda: _generate_ollama_model(prompt, alternative),
                )

            latency = round((time.perf_counter() - started) * 1000, 2)
            result.update({
                "provider": provider,
                "generation_latency_ms": latency,
                "fallback_used": provider != settings.LLM_PROVIDER.strip().lower(),
            })
            logger.info(
                "LLM response generated. provider=%s model=%s latency_ms=%s",
                provider, result["model"], latency,
            )
            return result

        except Exception as error:
            failures.append(f"{provider}: {error}")
            logger.exception("LLM provider exhausted; moving to next provider.")

    raise RuntimeError(
        "All configured LLM providers failed or are unavailable. "
        + " | ".join(failures)
    )
