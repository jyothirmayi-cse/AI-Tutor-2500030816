# AI Tutor – Generative AI Course PBL Project

AI Tutor is a full-stack learning assistant built as a Generative AI course project. The backend provides user authentication, chat, document upload and retrieval-augmented generation (RAG), transformer demonstrations and usage tracking.

## Repository structure

- `backend/` – FastAPI application, integrations, services, schemas and repositories.
- `frontend/` – React application.
- Runtime data such as uploaded RAG documents, ChromaDB persistence and downloaded Hugging Face models are stored locally and are excluded from Git.

## Backend setup

Run the following commands from the repository root:

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install the backend dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Scanned PDF OCR support

The RAG document processor first extracts the PDF text layer. If a page has no
extractable text, it attempts OCR through PyMuPDF and the Tesseract engine.

Install Tesseract on the machine running the backend:

**Ubuntu / Debian**
```bash
sudo apt update
sudo apt install -y tesseract-ocr
```

**Windows**
Install the Tesseract OCR engine using the official UB Mannheim Windows
installer, then add the installation directory to the system PATH. Restart
the terminal or IDE after updating PATH.

The current OCR language is English (`eng`). Install the corresponding
Tesseract language data if it is not included with the installation. OCR
quality depends on scan resolution, orientation and document clarity.

## Environment configuration

Create a `.env` file inside the `backend/` directory. Do not commit this file.

Example:

```env
SECRET_KEY=replace_with_a_random_secret_at_least_32_characters
ACCESS_TOKEN_EXPIRE_MINUTES=60

MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=ai_tutor_db

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_configured_gemini_model
```

Generate a secure secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the same secret key between restarts. Changing it invalidates previously issued application access tokens. The current implementation uses a custom signed access token; it is not a standards-compliant JWT.

Additional settings have defaults in `app/core/config.py`. They can be overridden using matching environment variables, including model names, embedding batch size, transformer input and generation limits, ChromaDB location and RAG chunk/retrieval settings.

## External services

Before starting the backend:

1. Start MongoDB and ensure the configured URL is reachable.
2. Configure a valid Gemini API key and model if using the Gemini provider.
3. If using Ollama, start the local Ollama service and configure the provider and model settings.
4. Ensure the backend process can write to its local model-cache, ChromaDB and RAG document directories.

The first request to a tokenizer, transformer or embedding model may download its pretrained files. These downloads are cached locally and are not committed to Git.

## Run the backend

From the `backend/` directory, start the application using the entry point configured in the project:

```bash
uvicorn app.main:app --reload
```

Open the FastAPI documentation at:

- `http://127.0.0.1:2027/docs`

The actual host and port can be changed through application settings.

## RAG data and model storage

The following are runtime directories and should remain outside Git:

- `backend/models/huggingface/` – downloaded Hugging Face model cache.
- `backend/chroma_db/` – local ChromaDB vector database.
- `backend/ragdocuments/` – uploaded source documents.

After cloning the repository, these directories/data are recreated as required. Previously uploaded documents and vector data are not restored automatically. Back up source documents separately if they must be retained.

## Important security notes

- Never commit `.env`, API keys, access-token secrets or private uploaded documents.
- Keep MongoDB and ChromaDB storage protected from unauthorised access.
- Document upload, document administration and other privileged operations require an administrator account.
- Review CORS, deployment secrets, database access and HTTPS settings before exposing the application publicly.

## Dependency management

The backend dependency file currently contains pinned packages, including transitive dependencies. Do not remove or regenerate entries without validating the complete application environment. A future dependency-maintenance pass should identify direct dependencies and verify a clean installation and application startup before changing the lock/pin set.
