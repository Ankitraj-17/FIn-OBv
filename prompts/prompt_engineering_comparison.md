# Prompt Engineering & Three-Version Comparison
**Case Study 2: AI-Based Personal Finance & Expense Analysis Assistant**

This document presents **three separate prompts** (**1. Expense Classification**, **2. Spending Analysis**, and **3. Savings Recommendations**) and compares **three prompt versions** (`v1`, `v2`, `v3`) for each task with concrete side-by-side outputs.

---

## 1. Prompt Set A: Expense Classification

### Prompt Versions
- **v1 (Zero-Shot Basic)**:
  > Classify this expense and tell me if the category is right: `date={{date}}, amount={{amount}}, category={{category}}, description="{{description}}", payment_method={{payment_method}}`.
- **v2 (Role + Few-Shot)**:
  > You are a personal finance assistant. Classify into: Food, Transport, Shopping, Education, Entertainment, Healthcare, Bills, Housing, Others. Check if user_category is wrong.
  > Example 1: "Swiggy lunch" (user: Food) -> Food (match).
  > Example 2: "Uber to airport" (user: Food) -> Transport (mismatch).
  > Now classify: `{{transaction}}`.
- **v3 (Structured JSON + Verification Rules & PII Guardrail — Production)**:
  > **System**: You are a strict Personal Finance Expense Classifier. Classify the transaction into exactly one of: `[Food, Transport, Shopping, Education, Entertainment, Healthcare, Bills, Housing, Others]`. Compare your classification against `user_category`. Respond ONLY with valid JSON matching: `{"suggested_category": string, "category_mismatch": boolean, "confidence": number, "observation": string, "potential_saving_tip": string}`.
  > **User**: `Transaction: date={{date}}, amount={{amount}}, user_category={{user_category}}, description="{{sanitized_description}}", payment_method={{payment_method}}`

### Comparison of Outputs (`Uber Auto to Campus Gate 2`, ₹420, user tagged `Food`)
| Metric / Output | v1 (Zero-Shot) | v2 (Role + Few-Shot) | v3 (Structured JSON) |
| :--- | :--- | :--- | :--- |
| **Output** | *"This looks like Transport/Travel, not Food."* | *"Category: Transport. Mismatch: user entered Food."* | `{"suggested_category": "Transport", "category_mismatch": true, "confidence": 0.98, "observation": "Uber Auto ride was tagged as Food; recommend updating to Transport.", "potential_saving_tip": "Use campus shuttle or monthly pass."}` |
| **Parseable JSON?** | No | No | Yes |
| **Exact Category Enum?** | No (`Transport/Travel`) | Yes (`Transport`) | Yes (`Transport`) |

---

## 2. Prompt Set B: Spending Analysis

### Prompt Versions
- **v1 (Zero-Shot Basic)**:
  > Look at these expenses and summarize the spending patterns: `{{expenses_list}}`.
- **v2 (Role + Few-Shot)**:
  > You are a personal finance analyst. Given these monthly transactions, summarize top categories and 2–3 spending patterns.
  > Example output: "Top category: Food (30%). Pattern: High weekend dining."
  > Data: `{{expenses_list}}`.
- **v3 (Structured JSON + Grounded Deterministic Math — Production)**:
  > **System**: You are a Personal Finance Analyst. Analyze the pre-computed, verified expense summary JSON. Do NOT invent or recalculate numbers—use the exact numbers provided. Respond ONLY with valid JSON: `{"spending_patterns": [string], "anomalies_or_risks": [string], "executive_summary": string}`.
  > **User**: `Verified Expense Summary JSON: {{sanitized_summary_payload}}`

### Comparison of Outputs (15-Transaction Dataset, Verified Total `₹11,835.00`)
| Metric / Output | v1 (Zero-Shot) | v2 (Role + Few-Shot) | v3 (Structured JSON + Grounded Math) |
| :--- | :--- | :--- | :--- |
| **Output** | *"You spent around ₹12,000 mostly on food and shopping."* | *"Total ~₹11,835. Top: Food (~₹3,250) and Shopping (~₹3,100). Pattern: frequent delivery."* | `{"spending_patterns": ["Food (₹3,245.00, 27.42%) and Shopping (₹3,099.00, 26.19%) represent 53.61% of total spend.", "UPI accounts for 9 of 15 transactions."], "anomalies_or_risks": ["Single ₹2,499.00 Shopping spike on 2026-11-12 is 21.12% of monthly spend."], "executive_summary": "Total verified spend is ₹11,835.00 across 15 transactions (avg ₹789.00)."}` |
| **Math Accuracy** | Inaccurate (`~₹12,000`) | Rounded (`~₹3,250`) | **100% Exact** |
| **PII Exposure** | High (raw rows) | Medium (raw rows) | **Zero** (aggregated metrics only) |

---

## 3. Prompt Set C: Savings Recommendations (Separate Prompt)

### Prompt Versions
- **v1 (Zero-Shot Basic)**:
  > Based on these expenses, how can I save money?
- **v2 (Role + Few-Shot)**:
  > You are a personal finance coach. Suggest 3 realistic ways to save money based on the category totals.
  > Example: "Food ₹3,000 -> Cook 3x/week to save ₹800."
  > Summary: `{{summary}}`.
- **v3 (Structured JSON + Quantified Bounds — Production)**:
  > **System**: You are a Personal Finance Savings Advisor. Given the verified category spending summary and spending patterns, generate 3 personalised, realistic savings recommendations. Each estimated monthly saving MUST be strictly less than that category's spend. Respond ONLY with valid JSON: `{"personalised_savings_suggestions": [{"action": string, "target_category": string, "estimated_monthly_saving": number}], "total_estimated_monthly_savings": number}`.
  > **User**: `Verified Summary & Patterns: {{summary_and_patterns}}`

### Comparison of Outputs (Food `₹3,245`, Shopping `₹3,099`, Transport `₹1,890`)
| Metric / Output | v1 (Zero-Shot) | v2 (Role + Few-Shot) | v3 (Structured JSON + Quantified Bounds) |
| :--- | :--- | :--- | :--- |
| **Output** | *"Cook at home, shop less, and take public transport."* | *"1) Meal prep to save ~₹1,000 on Food. 2) Limit online shopping. 3) Use metro pass."* | `{"personalised_savings_suggestions": [{"action": "Cap food delivery to 2x/week and use campus mess/home meals", "target_category": "Food", "estimated_monthly_saving": 1200}, {"action": "Apply a 48-hour cooling-off rule on non-essential online shopping", "target_category": "Shopping", "estimated_monthly_saving": 1000}, {"action": "Switch recurring auto rides to a student metro/bus pass", "target_category": "Transport", "estimated_monthly_saving": 500}], "total_estimated_monthly_savings": 2700}` |
| **Quantified ₹ Impact?** | No | Partial | **Yes (per-category & total `₹2,700`)** |
| **Bounds-Verified?** | No | No | **Yes (`₹2,700 <= ₹11,835`)** |
