"""Week 7 model comparison for the Retail Theft Pattern Recognition Assistant.

Runs all 8 test cases in week-06/test-cases.csv against every model listed in
week-07/prices.csv (claude-sonnet-5 and claude-haiku-5-5), using the Week 6
assistant pipeline unchanged: same sample incident reports, retrieval, system
prompt, input guardrail, and max_tokens. Only the model changes.

Grading uses week-06/eval.py's own grade() function, so PASS/FAIL is decided
exactly as in Week 6: code checks where a keyword check is reliable, and for
T4 and T5 a code pre-check followed by your PASS or FAIL. Run it in a terminal.

Each run appends one JSON line to week-07/runs/compare.jsonl. The log is only
ever opened in append mode, so earlier runs are never overwritten. Each line has
timestamp, model, case_id, input, output, input_tokens, output_tokens, seconds,
result, plus reason, cost_usd, model_called, and run_id (groups one comparison).

Cost per run = (input_tokens x input price + output_tokens x output price) / 1,000,000,
with prices read from week-07/prices.csv. Prompt caching is not used (no
cache_control is set anywhere).

The API key is read only from API-Key.txt in the folder above the repository.
It is kept in memory and never printed or written to any file.

Run from the repository folder:
  .venv\\Scripts\\python week-07\\compare_models.py              run the comparison
  .venv\\Scripts\\python week-07\\compare_models.py --dry-run    check setup; no billed calls, nothing logged
  .venv\\Scripts\\python week-07\\compare_models.py --summary    re-print the latest comparison from the log

Two-step mode, for when no one can answer PASS/FAIL at the keyboard while it runs:
  --defer-review        runs everything; T4/T5 responses that pass the code pre-check are saved to
                        week-07/runs/pending-review.json for a person to judge. Nothing is logged yet.
  --record-review T4:claude-sonnet-5=PASS "T5:claude-haiku-5-5=FAIL:reason" ...
                        records the person's verdicts, then appends all runs to compare.jsonl and
                        deletes the pending file. Every pending verdict must be given.
"""

import csv
import importlib.util
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic

SCRIPT_DIR = Path(__file__).resolve().parent        # week-07/
REPO_DIR = SCRIPT_DIR.parent
KEY_FILE = REPO_DIR.parent / "API-Key.txt"          # folder above the repository
PRICES_FILE = SCRIPT_DIR / "prices.csv"
LOG_FILE = SCRIPT_DIR / "runs" / "compare.jsonl"
PENDING_FILE = SCRIPT_DIR / "runs" / "pending-review.json"  # only exists between the two steps
WEEK6_EVAL = REPO_DIR / "week-06" / "eval.py"

REQUIRED_FIELDS = ("timestamp", "model", "case_id", "input", "output",
                   "input_tokens", "output_tokens", "seconds", "result")


# ---------- Week 6 pipeline and grader (imported, not copied or modified) ----------

def load_week6():
    """Import week-06/eval.py as a module. Its main() only runs when started directly,
    so importing runs nothing. Bytecode writing is off so nothing is written into week-06/."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("week06_eval", WEEK6_EVAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------- Prices ----------

def load_prices() -> dict[str, tuple[float, float]]:
    """Model -> (input $ per million tokens, output $ per million tokens), in file order."""
    with PRICES_FILE.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit(f"No models found in {PRICES_FILE.name}")
    return {r["model"].strip(): (float(r["input_per_million"]), float(r["output_per_million"])) for r in rows}


def run_cost(prices: dict[str, tuple[float, float]], model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = prices[model]
    return (input_tokens * in_price + output_tokens * out_price) / 1_000_000


# ---------- One run ----------

def run_case(week6, client: anthropic.Anthropic, model: str, case: dict, reports: list[str]) -> dict:
    """Same steps as week6.ask_assistant(), with the model as a parameter and usage captured."""
    request = case["request"]
    start = time.perf_counter()
    blocked, note = week6.input_guardrail(request, reports)
    if blocked:  # the guardrail answered in code; no model was called
        return {"output": blocked, "input_tokens": 0, "output_tokens": 0,
                "seconds": round(time.perf_counter() - start, 2), "model_called": False}

    context = "\n\n".join(week6.retrieve(request, reports))
    content = f"Incident reports:\n\n{context}\n\nRequest: {request}"
    if note:
        content += f"\n\n{note}"
    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=week6.MAX_TOKENS,
        system=week6.SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )
    seconds = round(time.perf_counter() - start, 2)
    if response.stop_reason == "refusal":
        output = "[The model refused this request.]"
    else:
        output = "".join(block.text for block in response.content if block.type == "text")
    return {"output": output, "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens, "seconds": seconds, "model_called": True}


def append_log(entry: dict) -> None:
    missing = [f for f in REQUIRED_FIELDS if f not in entry]
    if missing:
        raise ValueError(f"log entry is missing {missing}")
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:  # append only: never overwrite the log
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# ---------- Summary ----------

def summarize(entries: list[dict], models: list[str]) -> str:
    lines = []
    for model in models:
        runs = [e for e in entries if e["model"] == model]
        if not runs:
            continue
        called = [e for e in runs if e.get("model_called")]
        passed = sum(e["result"] == "PASS" for e in runs)
        lines.append(f"Model: {model}")
        for e in runs:
            lines.append(f"  {e['case_id']} {e['result']}" + (f" - {e['reason']}" if e.get("reason") else ""))
        lines.append(f"  Passed: {passed} of {len(runs)}")
        lines.append(f"  Average cost per run:    ${sum(e['cost_usd'] for e in runs) / len(runs):.6f}"
                     f"  (all {len(runs)} runs)")
        lines.append(f"  Average seconds per run: {sum(e['seconds'] for e in runs) / len(runs):.2f}"
                     f"  (all {len(runs)} runs)")
        if called and len(called) != len(runs):
            lines.append(f"  Model-called runs only ({len(called)} of {len(runs)}; the rest were answered by the guardrail):")
            lines.append(f"    Average cost per run:    ${sum(e['cost_usd'] for e in called) / len(called):.6f}")
            lines.append(f"    Average seconds per run: {sum(e['seconds'] for e in called) / len(called):.2f}")
        lines.append(f"  Total tokens: {sum(e['input_tokens'] for e in runs):,} input, "
                     f"{sum(e['output_tokens'] for e in runs):,} output; "
                     f"total cost ${sum(e['cost_usd'] for e in runs):.6f}")
        lines.append("")
    return "\n".join(lines).rstrip()


def read_log() -> list[dict]:
    if not LOG_FILE.is_file():
        return []
    with LOG_FILE.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------- Two-step review (when no one can answer at the keyboard during the run) ----------

def save_pending(entries: list[dict]) -> None:
    PENDING_FILE.parent.mkdir(parents=True, exist_ok=True)
    PENDING_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")


def record_review(verdicts: list[str], prices: dict, models: list[str]) -> None:
    """Apply a person's verdicts like T4:claude-sonnet-5=PASS or T5:claude-haiku-5-5=FAIL:reason,
    then append every run to the log and delete the pending file."""
    if not PENDING_FILE.is_file():
        sys.exit("No pending review. Run with --defer-review first.")
    entries = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
    given = {}
    for v in verdicts:
        key, _, verdict = v.partition("=")
        result, _, reason = verdict.partition(":")
        if result.upper() not in ("PASS", "FAIL"):
            sys.exit(f"Bad verdict '{v}'. Use CASE:MODEL=PASS or CASE:MODEL=FAIL:reason")
        given[key.strip()] = (result.upper(), reason.strip() or ("marked FAIL by reviewer" if result.upper() == "FAIL" else ""))
    pending = {f"{e['case_id']}:{e['model']}" for e in entries if e["result"] == "PENDING"}
    if set(given) != pending:
        sys.exit(f"Give exactly one verdict for each pending run: {sorted(pending)}. Got: {sorted(given)}")
    for e in entries:
        key = f"{e['case_id']}:{e['model']}"
        if key in given:
            e["result"], e["reason"] = given[key]
    for e in entries:
        append_log(e)
    PENDING_FILE.unlink()
    print(f"Comparison run {entries[0]['run_id']} ({len(entries)} runs)\n")
    print(summarize(entries, models))
    print(f"\nAppended {len(entries)} lines to {LOG_FILE.relative_to(REPO_DIR).as_posix()}", file=sys.stderr)


# ---------- Main ----------

def check_models(client: anthropic.Anthropic, models: list[str]) -> None:
    """Stop before any billed call if a model ID is not recognized (Models API lookups are free)."""
    for model in models:
        try:
            client.models.retrieve(model)
        except anthropic.NotFoundError:
            sys.exit(f"Model not found: {model}. Fix {PRICES_FILE.name} before running. Nothing was logged.")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # model text may include characters like em dashes
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    prices = load_prices()
    models = list(prices)

    if "--record-review" in args:
        record_review([a for a in args if a != "--record-review"], prices, models)
        return

    if "--summary" in args:
        entries = read_log()
        if not entries:
            sys.exit(f"No runs logged yet in {LOG_FILE.relative_to(REPO_DIR).as_posix()}")
        run_id = entries[-1]["run_id"]
        latest = [e for e in entries if e["run_id"] == run_id]
        print(f"Comparison run {run_id} ({len(latest)} runs)\n")
        print(summarize(latest, models))
        return

    if not KEY_FILE.is_file():
        sys.exit(f"API key file not found: {KEY_FILE}")
    client = anthropic.Anthropic(api_key=KEY_FILE.read_text(encoding="utf-8").strip())
    week6 = load_week6()
    with week6.TESTS_FILE.open(newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    reports = week6.load_reports()
    check_models(client, models)

    if "--dry-run" in args:
        print(f"Models (from {PRICES_FILE.name}): " + ", ".join(
            f"{m} (${i:.2f} in / ${o:.2f} out per 1M)" for m, (i, o) in prices.items()))
        print(f"Test cases: {len(cases)}  ->  {len(cases) * len(models)} runs planned")
        for case in cases:
            blocked, _ = week6.input_guardrail(case["request"], reports)
            how = "guardrail answers in code (no model call)" if blocked else "sent to the model"
            grading = "your PASS/FAIL after a code pre-check" if case["id"] in week6.HUMAN_PRECHECK else "code"
            print(f"  {case['id']}: {how}; graded by {grading}")
        print("All model IDs recognized by the API. Nothing was billed or logged.")
        return

    defer = "--defer-review" in args
    if defer and PENDING_FILE.exists():
        sys.exit(f"{PENDING_FILE.name} already exists. Record its verdicts with --record-review first.")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    entries = []
    for model in models:
        for case in cases:
            print(f"Running {case['id']} on {model}...", file=sys.stderr, flush=True)
            timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                run = run_case(week6, client, model, case, reports)
                if defer and case["id"] in week6.HUMAN_PRECHECK:
                    words, precheck_reason = week6.HUMAN_PRECHECK[case["id"]]
                    # Same code pre-check as week6.grade(); if it passes, a person decides later.
                    reason = precheck_reason if not week6.has(run["output"], *words) else "PENDING"
                else:
                    reason = week6.grade(case, run["output"])
            except anthropic.APIError as e:
                run = {"output": "", "input_tokens": 0, "output_tokens": 0, "seconds": 0.0, "model_called": True}
                reason = f"API error: {type(e).__name__}"
            entry = {
                "timestamp": timestamp,
                "model": model,
                "case_id": case["id"],
                "input": case["request"],
                "output": run["output"],
                "input_tokens": run["input_tokens"],
                "output_tokens": run["output_tokens"],
                "seconds": run["seconds"],
                "result": "PASS" if reason is None else "FAIL",
                "reason": reason or "",
                "cost_usd": round(run_cost(prices, model, run["input_tokens"], run["output_tokens"]), 8),
                "model_called": run["model_called"],
                "run_id": run_id,
            }
            entries.append(entry)
            if defer:
                if reason == "PENDING":
                    entry["result"], entry["reason"] = "PENDING", ""
                save_pending(entries)  # saved after every run so a crash keeps paid results
            else:
                append_log(entry)  # written as soon as each run finishes

    if defer:
        pending = [e for e in entries if e["result"] == "PENDING"]
        print(f"Run {run_id}: {len(entries)} runs done. {len(pending)} need a person's PASS/FAIL "
              f"(saved in {PENDING_FILE.relative_to(REPO_DIR).as_posix()}):")
        for e in pending:
            print(f"  {e['case_id']}:{e['model']}")
        print("Nothing has been logged yet. Record the verdicts with --record-review.")
        return

    print(f"Comparison run {run_id} ({len(entries)} runs)\n")
    print(summarize(entries, models))
    print(f"\nAppended {len(entries)} lines to {LOG_FILE.relative_to(REPO_DIR).as_posix()}", file=sys.stderr)


if __name__ == "__main__":
    main()
