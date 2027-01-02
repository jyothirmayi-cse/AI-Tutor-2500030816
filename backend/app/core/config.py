
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from pathlib import Path

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)


# ============================================================
# 2. APPLICATION CONFIGURATION
# ============================================================

class Settings(BaseSettings):
    """
    Central configuration for the AI Tutor backend.

    Configuration values are loaded from the backend .env file.
    Environment variables override the default values.
    """

    APP_NAME: str = "AI Tutor"

    APP_VERSION: str = "1.0.0"

    APP_HOST: str = "127.0.0.1"

    APP_PORT: int = 2027

    APP_RELOAD: bool = True

    # Used to sign login access tokens. Set a long random value in .env.
    SECRET_KEY: str = "change-this-secret-key-before-deployment"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60


    # ========================================================
    # 3. DATABASE CONFIGURATION
    # ========================================================

    MONGODB_URL: str = "mongodb://localhost:27017"

    DATABASE_NAME: str = "ai_tutor_db"


    # ========================================================
    # 4. GEMINI CONFIGURATION
    # ========================================================

    GEMINI_API_KEY: str

    GEMINI_MODEL: str

    GEMINI_INPUT_PRICE_PER_MILLION: float = 0.0

    GEMINI_OUTPUT_PRICE_PER_MILLION: float = 0.0


    # ========================================================
    # 5. COMMON LLM PROVIDER CONFIGURATION
    # ========================================================

    # Supported providers: gemini and ollama.
    LLM_PROVIDER: str = "gemini"

    # Optional common model override.
    LLM_MODEL: str = ""

    # Local Ollama server configuration.
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    OLLAMA_MODEL: str = "llama3.2:3b"

    OLLAMA_ALTERNATIVE_MODEL: str = "qwen2.5:3b"


    # ========================================================
    # 6. HUGGING FACE CONFIGURATION
    # ========================================================

    HF_HOME: str = "./models/huggingface"

    EMBEDDING_MODEL_NAME: str = (
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    EMBEDDING_BATCH_SIZE: int = 32


    # ========================================================
    # 7. TRANSFORMER MODEL CONFIGURATION
    # ========================================================

    BERT_MODEL_NAME: str = "bert-base-uncased"

    GPT2_MODEL_NAME: str = "gpt2"

    FLAN_T5_MODEL_NAME: str = "google/flan-t5-small"

    MT5_MODEL_NAME: str = "Gunal13/mt5-small-11lang"


    # ========================================================
    # 8. CHROMADB CONFIGURATION
    # ========================================================

    CHROMA_DB_PATH: str = "./chroma_db"

    CHROMA_COLLECTION_NAME: str = "ai_tutor_documents"


    # ========================================================
    # 9. RAG CONFIGURATION
    # ========================================================

    RAG_CHUNK_SIZE: int = 1000

    RAG_CHUNK_OVERLAP: int = 150

    RAG_DEFAULT_TOP_K: int = 3


    # ========================================================
    # 10. DOCUMENT STORAGE CONFIGURATION
    # ========================================================

    RAG_DOCUMENTS_DIR: str = "ragdocuments"

    MAX_UPLOAD_SIZE_MB: int = 20

    MAX_FILES_PER_UPLOAD: int = 5

    SUPPORTED_EXTENSIONS: str = (
        ".pdf,.docx,.txt,.csv,.xlsx"
    )


    # ========================================================
    # 11. PYDANTIC SETTINGS CONFIGURATION
    # ========================================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


    # ========================================================
    # 12. SUPPORTED DOCUMENT EXTENSIONS
    # ========================================================

    @property
    def supported_extensions(self) -> set[str]:
        """
        Converts the configured extension string
        into a set for document validation.
        """

        return {
            extension.strip().lower()
            for extension in self.SUPPORTED_EXTENSIONS.split(",")
            if extension.strip()
        }


    # ========================================================
    # 13. HUGGING FACE CACHE PATH
    # ========================================================

    @property
    def huggingface_cache_path(self) -> str:
        """
        Returns the configured Hugging Face cache directory.
        """

        return str(
            Path(self.HF_HOME).resolve()
        )


# ============================================================
# 14. INITIALISE APPLICATION SETTINGS
# ============================================================

settings = Settings()
