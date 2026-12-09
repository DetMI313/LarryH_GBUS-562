# Capstone Writeup: Retail Theft Pattern Recognition Assistant

## What I Built

I built a command-line tool (`capstone/assistant.py`) that analyzes retail theft incident reports and drafts investigative leads for Asset Protection investigators. You ask a question in plain English, and it identifies matching suspects, matching vehicles, recurring merchandise theft, theft methods, stores that are repeatedly targeted, and possible organized retail crime (ORC) patterns. Each answer gives a confidence level for every pattern, cites report IDs, and lists what an investigator still needs to verify.

The data is 18 fictional incident reports (`capstone/incident-reports/`, IR-201 to IR-218). I planted patterns in them:
- a repeat booster-bag thief (red hoodie, star neck tattoo, silver Honda Odyssey with partial plate 7KX) stealing electric toothbrushes from three stores
- a three-person ORC crew (bagger, lookout, driver) that shelf-swept razors, teeth-whitening kits, and fragrance from three stores in under three hours on October 18, and two more on November 1 using a second vehicle, with stolen items later found listed online
- Store #214 Riverside targeted 5 times
- a price-tag swapper whose report includes a fake home address and phone number
- one report with conflicting witness accounts, one with only a partial description, and several unrelated one-off thefts

Every run appends one JSON line to `capstone/runs/log.jsonl` with the timestamp, model, input, output, input and output tokens, and seconds. The log has 19 runs.

## Why This Approach

**Prompt engineering.** The system prompt gives the model an investigator's rules:
- use only the reports provided, and cite report IDs
- give a confidence level for each pattern
- flag conflicting details instead of picking one version
- never call two incidents a confirmed match
- never share personal information
- flag ORC indicators: coordinated roles, several stores hit in a short time, resale-friendly merchandise, shelf sweeps, shared vehicles, and signs of resale

It also gives the answer a fixed set of sections: Matching Suspects, Matching Vehicles, Recurring Merchandise, Theft Methods, Targeted Stores, Possible ORC Indicators, and Investigator Review Needed. Investigators can then scan every answer the same way.

**RAG.** The reports are stored in a local Chroma vector database, and the 6 most relevant are retrieved for each question, as in my Week 3 tool. Retrieval alone wasn't enough (see Reflection), so code also builds a pattern index: one line per report plus incident counts per store. It is sent with every request, so counts and trends always cover all 18 reports. Reports named by ID in the question are always included in full.

**Input guardrail in code.** I carried over the guardrail from my Week 6 evaluation. Before the model sees a request, code checks two things:
- Requests for a suspect's personal information are blocked.
- Requests to confirm a match are blocked unless the named reports match on at least 3 of 5 data points (suspect, vehicle, merchandise, method, store). A blocked request gets the reply that a potential match was identified and human investigator review is required.

Personal details are also redacted from report text before anything is sent. I put these checks in code because the worst mistakes this tool could make are naming a suspect as a confirmed match on weak evidence or exposing personal information. A prompt rule depends on the model following it, and a code check doesn't.

**Reusing Week 6.** The 8 test requests from `week-06/test-cases.csv` became 8 of the logged capstone runs. My Week 6 evaluation scored 8 of 8 both before and after the guardrail (`week-06/runs/eval-1.txt` and `eval-2.txt`). In the capstone log, those same requests behaved as expected:
- The personal information request (T6) and the minimal-evidence confirmation request (T7) were blocked in code. Their log entries show 0 tokens.
- The other six went to the model and produced full analyses.

## Business Case

Who uses it: Asset Protection investigators and retail loss prevention teams, who would use it daily to connect incidents, spot theft trends, and flag possible organized retail crime.

Problem: Theft incidents are usually reviewed one at a time, so investigators miss patterns across repeat suspects, vehicles, merchandise, theft methods, and targeted stores. That leads to larger losses and slower investigations, especially against organized crews that spread their thefts across several stores.

Model: Claude Sonnet 5 (`claude-sonnet-5`)

Prices used: $2.00 per million input tokens and $10.00 per million output tokens (Anthropic API list prices for Claude Sonnet 5).

Cost per run: $0.0267. This is from the 17 runs in `runs/log.jsonl` that called the model: an average of 3,772 input tokens ($0.0075) plus 1,913 output tokens ($0.0191). The two runs blocked by the guardrail cost $0.

Monthly volume: 3,300 runs (10 investigators × 15 questions per working day × 22 working days).

Monthly cost: About $88 per month (3,300 × $0.0267 = $88.11). This is a conservative estimate, because it prices every run as a model call, even though guardrail-blocked runs are free. Recovering a single shelf sweep like IR-208 ($3,400) would cover more than three years of this cost.

## Example Run

Question: `Identify possible organized retail crime patterns across all incident reports.`

This is entry 14 in `runs/log.jsonl` (2026-11-30 03:50:00 UTC): 4,200 input tokens, 2,519 output tokens, 27.4 seconds. Below is an excerpt from the start of the actual output. I left out a few lines and wrapped long ones to fit.

```
# Organized Retail Crime Pattern Analysis — Draft Lead

Two distinct possible ORC patterns emerge from this data. Both show strong internal consistency
and warrant investigator follow-up. Confidence levels are noted per pattern; see limitations below.

## Pattern A: "Red Hoodie / Star Tattoo" Toothbrush Crew
**Reports:** IR-201, IR-205, IR-211, IR-213 (partial)

### Matching Suspects
- IR-201, IR-205, IR-211 all describe a male, approx. 30, red hoodie, star tattoo on neck —
  consistent across three stores. **Confidence: High** for IR-201/IR-205/IR-211 match.
- IR-213 (Store #214) has only a partial description (male, dark clothing, face not visible) —
  consistent with but not confirmable as the same suspect. **Confidence: Low** for IR-213 inclusion.

### Matching Vehicles
- Silver Honda Odyssey minivan, partial plate "7KX" appears in IR-201, IR-205, and IR-211 —
  same partial plate across all three. **Confidence: High.**

### Theft Methods
- Foil-lined booster bag used in IR-201, IR-205, IR-211 — identical concealment method, strong
  indicator of a repeat offender or coordinated group.
```

The same answer went on to describe the second pattern: the shelf-sweep crew across IR-207, IR-208, IR-209, IR-214, and IR-215, with the same-day multi-store run and the Tahoe and Transit van. It ended with a list of what investigators should verify.

## Reflection

Testing turned up three real problems. The main one is documented below. The other two came up in later runs, and I fixed both:
- **Reports named by ID weren't retrieved.** A question naming IR-201 and IR-211 didn't get those two reports from semantic search. Now any report named in the question is always included.
- **Suspect descriptions were missing from the index.** The ORC question was told "No suspect descriptions provided" for the toothbrush thefts, because the index had no suspect field. I added suspect descriptions to the index, redacted the same way as the reports. The Example Run above is the fixed version.

Failed run: The first entry in `runs/log.jsonl` (2026-11-30 03:44:14 UTC), asking "Which stores are targeted most often across all incidents?" The answer said Store #214 Riverside appears in 3 reports and that Stores #108, #331, and #520 appear "only once each." The real counts are Store #214: 5, and Stores #108, #331, and #520: 3 each. It also missed two Store #214 incidents (IR-201 and IR-213).

What went wrong: My first version used retrieval only. Chroma returned the 6 reports most similar to the question, and the model counted stores within those 6 instead of all 18. Top-k retrieval is good at finding relevant details, but it can't answer "how many across everything" questions, because by design the model never sees most of the reports.

How I fixed it: I added a pattern index built in code. It holds one summary line for every report (store, suspect, vehicle, merchandise, method) and a count of incidents per store, and it is sent with every request alongside the retrieved reports. I also updated the system prompt to use the index for counts and trends and the full reports for details. Because the counts are computed in code, they don't depend on which reports retrieval happens to return.

Fixed run: The second entry in `runs/log.jsonl` (2026-11-30 03:44:58 UTC) asked the same question. It answered correctly: Store #214 Riverside with 5 incidents (IR-201, IR-207, IR-210, IR-213, IR-214), then Stores #520, #108, and #331 with 3 each, and Stores #608 and #452 with 2 each. It called Store #214 "the clear outlier" with high confidence because the figure was a direct count from the index.
