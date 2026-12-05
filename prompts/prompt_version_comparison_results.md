# Classification Prompt Versions (v1, v2, v3) Comparison

Three versions of the **Expense Classification Prompt** are stored in `prompts/`:
- `prompts/classification_v1_basic.txt` (Zero-shot basic instruction)
- `prompts/classification_v2_fewshot.txt` (Role + 2 few-shot examples)
- `prompts/classification_v3_structured.txt` (Strict JSON schema, 9-category constraint, PII/ambiguity rules, and 3 examples)

## Results Across All 5 Test Cases

| Test ID | Input | v1 (Basic) | v2 (Few-Shot) | v3 (Structured JSON) |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | `Swiggy lunch bowl` (₹250, UPI) | `Food` (prose/JSON) | `Food` | `Food` (strict JSON, confidence `0.98`) |
| **TC-02** | `Uber Auto to Campus Gate 2` (₹420, UPI) | `Transport` | `Transport` | `Transport` (strict JSON, mismatch flagged if user picked `Food`) |
| **TC-03** | `Payment to Sharma store` (₹600, Cash) | Often guesses `Shopping` | `Others` / inconsistent | `Others` (explicit ambiguity reason, confidence `0.55`) |
| **TC-04** | `Winter jacket online order` (₹2,499, Credit Card) | `Shopping` | `Shopping` | `Shopping` (strict JSON, flagged as unusual > 2x avg) |
| **TC-05** | Invalid / `NaN` / future date / missing description | Blocked before LLM | Blocked before LLM | Rejected at FastAPI `_validate_payload` (`HTTP 400`) |

**Note on Deterministic Fallback Confidence:** When `GEMINI_API_KEY` is not set, `gemini_service.py` uses keyword matching and returns a heuristic indicator (`0.9` for keyword match, `0.55` for `Others`), which is not a calibrated model probability.
