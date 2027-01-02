from fastapi import HTTPException
from app.services import golden_set_service as service

def _call(fn, *args):
    try: return fn(*args)
    except ValueError as error: raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error: raise HTTPException(status_code=502, detail=str(error)) from error
    except Exception as error: raise HTTPException(status_code=500, detail="Golden Set operation failed.") from error

def list_questions(topic=None, active_only=True): return _call(service.list_golden_questions, topic, active_only)
def create_question(data): return _call(service.create_golden_question, data)
def update_question(question_id, data): return _call(service.update_golden_question, question_id, data.model_dump(exclude_unset=True))
def delete_question(question_id): return _call(service.delete_golden_question, question_id)
def run_evaluation(data): return _call(service.run_golden_evaluation, data)
def list_runs(limit=20): return _call(service.get_golden_runs, limit)
