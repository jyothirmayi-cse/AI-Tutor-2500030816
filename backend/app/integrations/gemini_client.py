from google import genai
from google.genai import types

from app.core.config import settings


# The SDK timeout is in milliseconds. Keep each Gemini attempt bounded so
# the fallback provider can be reached while the learner request is relevant.
client = genai.Client(
    api_key=settings.GEMINI_API_KEY,
    http_options=types.HttpOptions(
        timeout=settings.GEMINI_REQUEST_TIMEOUT_SECONDS * 1000
    ),
)

GEMINI_MODEL = settings.GEMINI_MODEL
