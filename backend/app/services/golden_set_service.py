"""CO4 prompt-mode benchmark execution against the curated DSA Golden Set."""
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from app.repositories import golden_set_repository as repository
from app.prompts.tutor_prompts import build_course_prompt
from app.services.llm_service import generate_response

SEED_PATH = Path(__file__).resolve().parents[2] / "tests" / "golden_question_set.json"

def ensure_seeded():
    if repository.questions.count_documents({}) > 0:
        return
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for item in data.get("questions", []):
        repository.questions.update_one(
            {"id": item["id"]},
            {"$setOnInsert": {
                **item, "course_id": data.get("course_id", "dsa"),
                "language": data.get("language", "Java"), "is_active": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }},
            upsert=True,
        )

def list_golden_questions(topic=None, active_only=True):
    ensure_seeded()
    return {"success": True, "course_id": "dsa", "language": "Java",
            "total": len(repository.list_questions(topic, active_only)),
            "questions": repository.list_questions(topic, active_only)}

def create_golden_question(data):
    ensure_seeded()
    if repository.questions.find_one({"id": data.id}):
        raise ValueError("A Golden Set question with this id already exists.")
    return repository.create_question(data.model_dump())

def update_golden_question(question_id, changes):
    ensure_seeded()
    item = repository.update_question(question_id, {k:v for k,v in changes.items() if v is not None})
    if not item: raise ValueError("Golden Set question not found.")
    return item

def delete_golden_question(question_id):
    ensure_seeded()
    if not repository.delete_question(question_id): raise ValueError("Golden Set question not found.")
    return {"success": True, "message": "Golden Set question deleted."}

def _coverage(answer, expected_points):
    text = re.sub(r"[^a-z0-9+.# ]", " ", answer.lower())
    checks = []
    for point in expected_points:
        terms = [t for t in re.findall(r"[a-z0-9+#.]+", point.lower()) if len(t) > 2]
        matched = bool(terms) and all(term in text for term in terms)
        checks.append({"expected_point": point, "matched": matched})
    score = round(100 * sum(x["matched"] for x in checks) / len(checks), 2) if checks else 0.0
    return {"score": score, "matched_points": sum(x["matched"] for x in checks),
            "total_points": len(checks), "checks": checks,
            "review_required": True,
            "note": "Lexical expected-point coverage is an advisory signal, not a correctness judgement. Instructor review is required."}

def run_golden_evaluation(request):
    ensure_seeded()
    items = repository.list_questions(active_only=True)
    if request.question_ids:
        wanted = set(request.question_ids)
        items = [item for item in items if item["id"] in wanted]
        missing = wanted - {item["id"] for item in items}
        if missing: raise ValueError(f"Unknown or inactive Golden Set question IDs: {sorted(missing)}")
    items = items[:request.limit]
    if not items: raise ValueError("No active Golden Set questions match this request.")
    comparisons = {}
    for mode in request.prompt_modes:
        rows = []
        for item in items:
            prompt = build_course_prompt(item["question"], prompt_mode=mode, course_id=item.get("course_id", "dsa"), user_role="admin")
            result = generate_response(prompt)
            answer = result.get("answer", "")
            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError(f"LLM returned an empty answer for {item['id']} ({mode}).")
            coverage = _coverage(answer, item["expected_points"])
            rows.append({"question_id": item["id"], "topic": item["topic"],
                         "question": item["question"], "answer": answer,
                         "model": result.get("model"), "provider": result.get("provider"),
                         "generation_latency_ms": result.get("generation_latency_ms"),
                         "usage": {"input_tokens": result.get("input_tokens", 0),
                                   "output_tokens": result.get("output_tokens", 0),
                                   "total_tokens": result.get("total_tokens", 0)},
                         "expected_point_coverage": coverage})
        comparisons[mode] = {
            "questions_evaluated": len(rows),
            "average_expected_point_coverage": round(sum(r["expected_point_coverage"]["score"] for r in rows)/len(rows), 2),
            "average_generation_latency_ms": round(sum((r["generation_latency_ms"] or 0) for r in rows)/len(rows), 2),
            "results": rows,
        }
    run = {"success": True, "evaluation_type": "co4_prompt_mode_golden_set",
           "course_id": "dsa", "language": "Java", "total_questions": len(items),
           "prompt_modes": request.prompt_modes, "comparisons": comparisons,
           "scoring_note": "Expected-point coverage is lexical and advisory. It does not establish factual correctness; instructors must review answers.",
           "created_at": datetime.now(timezone.utc)}
    return repository.save_run(run)

def get_golden_runs(limit=20):
    ensure_seeded()
    return {"success": True, "runs": repository.list_runs(limit)}
