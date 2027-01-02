import logging
import time

from fastapi import FastAPI, Depends\nfrom app.core.security import get_current_admin, get_current_instructor, get_current_learner

from app.core.config import settings
from app.services.rag_sync_service import reconcile_rag_documents
from app.routes import (
    user_routes,
    auth_routes,
    chat_routes,
    token_routes,
    health_routes,
    usage_routes,
    transformer_routes,
    document_routes,
    evaluation_routes,
    course_routes,
    quiz_routes,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)
_import_completed_at = time.perf_counter()

app = FastAPI(
    title=settings.APP_NAME,
    description="AI Tutor - Generative AI and AI Platform Engineering PBL Project",
    version=settings.APP_VERSION,
    openapi_tags=[
        {"name": "Public - Authentication"},
        {"name": "Public - Registration"},
        {"name": "Admin - User Management"},
        {"name": "Admin - Course Management"},
        {"name": "Instructor - Course Management"},
        {"name": "Learner - Courses"},
        {"name": "Shared - Courses"},
        {"name": "Learner - AI Tutor"},
        {"name": "Shared - AI Tutor"},
        {"name": "Instructor - Documents and RAG"},
        {"name": "Learner - Documents and RAG"},
        {"name": "Admin - RAG Evaluation"},
        {"name": "Instructor - Quiz Management"},
        {"name": "Shared - Quiz Access"},
        {"name": "Learner - Quizzes"},
        {"name": "Shared - Account"},
        {"name": "Shared - Usage"},
        {"name": "Admin - Usage Analytics"},
        {"name": "Public - Tokenization"},
        {"name": "Public - Transformer"},
        {"name": "System - Health"}
    ],
)

app.include_router(health_routes.router)
app.include_router(user_routes.router)
app.include_router(auth_routes.router)
app.include_router(chat_routes.router)
app.include_router(token_routes.router)
app.include_router(usage_routes.router)
app.include_router(transformer_routes.router)
app.include_router(document_routes.router)
app.include_router(evaluation_routes.router)
app.include_router(course_routes.router)
app.include_router(quiz_routes.router)


@app.on_event("startup")
async def initialize_application():
    """Reconcile persisted RAG chunks before accepting application traffic."""
    logger.info(
        "AI Tutor startup initialization started. Provider=%s",
        settings.LLM_PROVIDER,
    )
    try:
        reconciliation = reconcile_rag_documents()
        logger.info("RAG startup reconciliation summary: %s", reconciliation)
    except Exception:
        # Fail startup rather than serve stale/orphaned RAG data silently.
        logger.exception("AI Tutor startup reconciliation failed.")
        raise

    logger.info(
        "AI Tutor startup hook completed. Provider=%s elapsed_since_module_import=%.2f ms",
        settings.LLM_PROVIDER,
        (time.perf_counter() - _import_completed_at) * 1000,
    )


@app.get("/", tags=["Home"], summary="Welcome to AI Tutor")
def home():
    return {
        "success": True,
        "message": "Welcome to AI Tutor Backend",
    }


# Role-prefixed API surfaces. Legacy unprefixed routes remain compatible.
for role_prefix, role_dependency in (
    ("/admin", get_current_admin),
    ("/instructor", get_current_instructor),
    ("/learner", get_current_learner),
):
    role_guard = [Depends(role_dependency)]
    for protected_router in (
        user_routes.router, chat_routes.router, usage_routes.router,
        document_routes.router, evaluation_routes.router,
        course_routes.router, quiz_routes.router,
    ):
        app.include_router(protected_router, prefix=role_prefix, dependencies=role_guard)
