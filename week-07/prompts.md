# Week 7 Prompts

The prompt I gave Claude Code to build the model comparison for the Retail Theft Pattern Recognition Assistant.

## Comparison prompt

```text
Before writing any code, show me your implementation plan.

Do not modify any existing week-06 files.

My capstone is the Retail Theft Pattern Recognition Assistant.

Use my existing files:
- week-06/eval.py
- week-06/test-cases.csv
- capstone/assistant.py

Create a new week-07 folder.

Compare these models:
- claude-sonnet-5
- claude-haiku-5

Create:
- week-07/prices.csv
- week-07/compare_models.py
- week-07/prompts.md
- week-07/writeup.md
- week-07/runs/compare.jsonl

Requirements:

1. Run all 8 test cases against both models.

2. Use the same PASS/FAIL method used in week-06/eval.py.

3. Append one JSON line per run into compare.jsonl.

4. Every log entry must contain:
timestamp,
model,
case_id,
input,
output,
input_tokens,
output_tokens,
seconds,
result

5. Never overwrite the log.

6. Read prices from prices.csv.

7. Calculate:
- pass count
- average cost per run
- average seconds per run

8. Read API-Key.txt from one directory above the repository.

9. Never write the API key anywhere.

10. Leave prompt caching disabled.

11. Place this prompt into prompts.md under:
## Comparison prompt

12. Generate a writeup.md template using actual comparison results.

13. Update README.md with Week 7.

Before making changes, show the plan and identify any rubric risks.
```
