from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the AI Tutor backend."""

    APP_NAME: str = "AI Tutor"
    APP_VERSION: str = "1.0.0"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 2027
    APP_RELOAD: bool = True

    # JWT authentication.
    SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=1)

    # Backend-only secret required for privileged role registration.
    PRIVILEGED_REGISTRATION_SECRET: str = ""

    # Database.
    MONGODB_URL: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "ai_tutor_db"

    # Gemini.
    GEMINI_API_KEY: str
    GEMINI_MODEL: str
    GEMINI_INPUT_PRICE_PER_MILLION: float = 0.0
    GEMINI_OUTPUT_PRICE_PER_MILLION: float = 0.0

    # LLM provider selection, bounded retries and cloud request timeout.
    LLM_PROVIDER: str = "gemini"
    LLM_MODEL: str = ""
    LLM_MAX_RETRIES: int = Field(default=2, ge=1, le=5)
    LLM_RETRY_DELAY_SECONDS: float = Field(default=1.0, ge=0)
    # Provider-specific timeouts keep Gemini patient and Groq fallback responsive.
    LLM_REQUEST_TIMEOUT_SECONDS: int = Field(default=30, ge=1)
    GEMINI_REQUEST_TIMEOUT_SECONDS: int = Field(default=30, ge=1)
    LLM_PROVIDER_COOLDOWN_SECONDS: int = Field(default=60, ge=0)

    # Groq free-tier API. Keep the key in backend/.env only.
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_REQUEST_TIMEOUT_SECONDS: int = Field(default=15, ge=1)
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # Ollama local fallback.
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"
    OLLAMA_ALTERNATIVE_MODEL: str = "qwen2.5:3b"
    OLLAMA_REQUEST_TIMEOUT_SECONDS: int = Field(default=90, ge=1)

    # Hugging Face and embeddings.
    HF_HOME: str = "./models/huggingface"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_BATCH_SIZE: int = Field(default=32, ge=1)

    # Tokenizer models used by CO1 demonstrations.
    BPE_TOKENIZER_MODEL_NAME: str = "gpt2"
    WORDPIECE_TOKENIZER_MODEL_NAME: str = "bert-base-uncased"
    UNIGRAM_TOKENIZER_MODEL_NAME: str = "xlm-roberta-base"

    # Transformer models used by CO2 demonstrations.
    BERT_MODEL_NAME: str = "bert-base-uncased"
    GPT2_MODEL_NAME: str = "gpt2"
    FLAN_T5_MODEL_NAME: str = "google/flan-t5-small"
    MT5_MODEL_NAME: str = "Gunal13/mt5-small-11lang"
    TRANSFORMER_MAX_INPUT_LENGTH: int = Field(default=512, ge=1)
    TRANSFORMER_MAX_GENERATION_TOKENS: int = Field(default=100, ge=1)
    TRANSFORMER_SEQ2SEQ_NUM_BEAMS: int = Field(default=4, ge=1)
    TRANSFORMER_TRANSLATION_NUM_BEAMS: int = Field(default=4, ge=1)

    # Chat history.
    CHAT_MAX_HISTORY_MESSAGES: int = Field(default=10, ge=0)

    # ChromaDB.
    CHROMA_DB_PATH: str = "./chroma_db"
    CHROMA_COLLECTION_NAME: str = "ai_tutor_documents"

    # RAG.
    RAG_CHUNK_SIZE: int = Field(default=1000, ge=1)
    RAG_CHUNK_OVERLAP: int = Field(default=150, ge=0)
    RAG_DEFAULT_TOP_K: int = Field(default=3, ge=1)
    RAG_BATCH_SIZE: int = Field(default=500, ge=1)

    # Document storage.
    RAG_DOCUMENTS_DIR: str = "ragdocuments"
    MAX_UPLOAD_SIZE_MB: int = Field(default=20, ge=1)
    MAX_FILES_PER_UPLOAD: int = Field(default=5, ge=1)
    SUPPORTED_EXTENSIONS: str = ".pdf,.docx,.txt,.csv,.xlsx"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def supported_extensions(self) -> set[str]:
        return {
            extension.strip().lower()
            for extension in self.SUPPORTED_EXTENSIONS.split(",")
            if extension.strip()
        }

    @property
    def huggingface_cache_path(self) -> str:
        return str(Path(self.HF_HOME).resolve())


settings = Settings()
