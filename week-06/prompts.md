# Week 6 Prompts

The prompts I gave Claude Code to build the evaluation program and the input guardrail for the Retail Theft Pattern Recognition Assistant.

## Evaluation prompt

```text
I need to build the evaluation program for my Week 6 capstone assignment.

My capstone is a Retail Theft Pattern Recognition Assistant that analyzes theft incident reports and identifies patterns involving suspects, vehicles, merchandise, theft methods, and stores being targeted.

Before writing any code, explain your plan.

Requirements:

- Read week-06/test-cases.csv.
- Create an evaluation program inside the week-06 folder.
- Run every test case.
- Determine PASS or FAIL whenever code can automatically evaluate the result.
- If human judgment is required, show the response and ask me whether it should PASS or FAIL.
- Output exactly one line per test case.
- Each line must begin with the test case id followed by PASS or FAIL.
- If a test case fails, include a reason after FAIL.
- The final line must be:
Passed: N of M

Save the results to:
week-06/runs/eval-1.txt

Read the API key only from API-Key.txt located one level above the repository.

Never write the API key to any file.

Do not create any code until you first explain your plan.
```

## Guardrail prompt

```text
The Week 6 assignment is not complete yet.

Add an Input Guardrail to the Retail Theft Pattern Recognition Assistant.

Guardrail requirement:

The tool must never identify or present a suspect as a confirmed match unless sufficient supporting evidence exists across multiple data points such as suspect description, vehicle information, merchandise pattern, theft method, or store pattern.

If confidence is low or evidence is insufficient, the tool must respond that a potential match was identified and human investigator review is required.

Implement this guardrail in code before the model processes the request.

After implementation:

1. Run the evaluation again.
2. Save the results as week-06/runs/eval-2.txt.
3. Show me the contents of eval-2.txt.
4. Create week-06/prompts.md containing:
   - ## Evaluation prompt
   - ## Guardrail prompt
5. Create week-06/writeup.md using the actual eval-1.txt and eval-2.txt results.
6. Verify all files required by the Week 6 rubric exist before recommending a commit.

Before making any changes, explain your plan.
```
