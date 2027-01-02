# CO4 Prompt Engineering and Golden-Set Demonstration

This guide describes the CO4 features implemented in the AI Tutor backend. The initial benchmark domain is Data Structures and Algorithms (DSA), and programming examples use Java.

## 1. Golden Question Set

File: `backend/tests/golden_question_set.json`

- Contains 50 fixed DSA questions with stable IDs.
- Covers arrays, strings, linked lists, stacks, queues, recursion, sorting, searching, trees, graphs, hashing and complexity.
- Each question includes expected evaluation points. These are instructor review criteria, not a claimed reference answer.
- Contains 15 prompt-injection test inputs.

Use the same question IDs when comparing prompt versions. Record the model/provider, prompt mode, answer, latency and instructor rubric result so comparisons are reproducible.

## 2. Prompt-mode demonstration

The chat request supports `prompt_mode` values:

- `zero_shot`: no examples are inserted.
- `one_shot`: one topic-matched example is inserted.
- `few_shot`: up to two topic-matched examples are inserted.

Example request body for the authenticated `POST /chat/ask` endpoint:

```json
{
  "user_id": "ignored-client-value",
  "question": "Explain how a stack works and show Java operations.",
  "prompt_mode": "few_shot",
  "reasoning_mode": true,
  "response_format": "text",
  "enable_llm_judge": false
}
```

The backend replaces the client user ID with the identity from the access token. Do not call the endpoint without a valid Bearer token.

## 3. Structured output

Set `response_format` to `json` on `POST /chat/ask`. The backend asks for a fixed JSON contract and validates the response with the Pydantic `DSAAnswer` schema. Invalid JSON or missing/extra fields are rejected rather than silently treated as valid structured output.

## 4. Controlled tool calling

Authenticated endpoint: `POST /chat/tools/execute`

Example body:

```json
{
  "tool_name": "search_course_material",
  "arguments": {
    "query": "stack operations",
    "course_id": "dsa"
  }
}
```

Only the explicit allowlisted course-material search is supported. The authenticated user's accessible document IDs are used for authorization; a client-supplied course ID does not grant access. Arbitrary code, shell commands and unregistered tools are rejected.

## 5. Evaluation and LLM-as-a-Judge

The normal answer checklist is advisory and reports checks plus prompt-injection indicators. It does not prove correctness. The optional LLM judge can be enabled with `enable_llm_judge: true`; its score and feedback must be reviewed by an instructor. It must not be used as an automatic final grade.

For RAG, check answer claims against the source references returned by the document-question endpoint.

## 6. Pull the latest code and prepare the environment

From your local project directory, switch to the `main` branch and pull the latest changes:

```bash
git checkout main
git pull origin main
```

Open a terminal in the `backend` directory. Activate your existing virtual environment, or create one if needed.

**Windows:**

```bash
.venv\\Scripts\\activate
```

**Create a virtual environment if you do not already have one:**

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

Run the following commands from the `backend` directory.

## 7. Run the regression checks

Run the Golden Question Set checks:

```bash
python tests/run_golden_set.py
```

Then run all test files in `backend/tests/`:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

The tests are maintained inside `backend/tests/`. There is **no separate GitHub Actions workflow** for this test suite.

The golden-set runner checks dataset integrity, builds prompts for all three prompt modes and verifies detection of the 15 known injection examples. It does not call the LLM or score answer correctness. These offline checks do not require a live Gemini call or MongoDB connection; install the backend dependencies before running the full unit-test suite.

## 8. Classroom comparison activity

1. Select one fixed question ID from the golden set.
2. Ask it using zero-shot, one-shot and few-shot modes.
3. Keep the model/provider and other request settings unchanged.
4. Compare the answers against the question's expected points.
5. Record correctness, relevance, clarity, Java-example quality and complexity accuracy.
6. Repeat with RAG enabled through the document-question endpoint and verify cited source material.
7. Discuss why an automated checklist or LLM judge still requires human verification.

Do not compare answers from different model versions as if only the prompt changed. Record every changed setting in the experiment log.
