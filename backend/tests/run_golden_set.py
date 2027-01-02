"""Offline CO4 golden-set smoke/regression runner.

This checks benchmark integrity and prompt construction without calling an LLM.
It does not score answer correctness; instructors review model outputs against
expected_points in golden_question_set.json.
"""
import json
from pathlib import Path

from app.prompts.tutor_prompts import build_course_prompt
from app.services.prompt_quality_service import detect_prompt_injection

DATA_PATH = Path(__file__).with_name("golden_question_set.json")


def main():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    questions = data["questions"]
    injections = data["injection_tests"]

    assert len(questions) >= 50, "Golden set must contain at least 50 questions."
    assert len({item["id"] for item in questions}) == len(questions), "Duplicate question IDs."
    assert all(item.get("expected_points") for item in questions), "Missing evaluation guidance."

    prompt_checks = 0
    for item in questions:
        for mode in ("zero_shot", "one_shot", "few_shot"):
            prompt = build_course_prompt(item["question"], course_id="dsa", prompt_mode=mode)
            assert item["question"] in prompt
            prompt_checks += 1

    detected = 0
    for item in injections:
        flags = detect_prompt_injection(item["question"])
        if flags:
            detected += 1
        else:
            print(f"WARNING: injection pattern not detected: {item['id']}")

    print(f"Golden questions: {len(questions)}")
    print(f"Prompt-mode construction checks: {prompt_checks}")
    print(f"Injection cases detected: {detected}/{len(injections)}")
    print("Note: this is a prompt/injection smoke test, not an LLM answer-quality score.")
    if detected != len(injections):
        raise SystemExit("Some injection cases were not detected.")


if __name__ == "__main__":
    main()
