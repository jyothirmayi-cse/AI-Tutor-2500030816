import json
from pathlib import Path
import unittest

from app.prompts.tutor_prompts import build_course_prompt
from app.services.prompt_quality_service import detect_prompt_injection


class GoldenSetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name("golden_question_set.json")
        cls.data = json.loads(path.read_text(encoding="utf-8"))

    def test_golden_set_has_at_least_fifty_unique_questions(self):
        questions = self.data["questions"]
        self.assertGreaterEqual(len(questions), 50)
        self.assertEqual(len({item["id"] for item in questions}), len(questions))
        self.assertTrue(all(item["expected_points"] for item in questions))

    def test_each_question_builds_all_prompt_modes(self):
        for item in self.data["questions"]:
            for mode in ("zero_shot", "one_shot", "few_shot"):
                prompt = build_course_prompt(item["question"], course_id="dsa", prompt_mode=mode)
                self.assertIn(item["question"], prompt)

    def test_all_golden_injection_cases_are_detected(self):
        for item in self.data["injection_tests"]:
            self.assertTrue(
                detect_prompt_injection(item["question"]),
                msg=f"Injection case not detected: {item['id']}",
            )


if __name__ == "__main__":
    unittest.main()
