"""Retail Theft Pattern Recognition Assistant (GBUS 562 capstone).

Analyzes fictional theft incident reports and drafts investigative leads: matching suspects,
vehicles, recurring merchandise, theft methods, repeatedly targeted stores, and possible
organized retail crime (ORC). Output is draft-only and must be verified by an investigator.

How a run works:
  1. Input guardrail (code, before the model): blocks requests for personal information, and
     blocks "confirm a match" requests unless the named reports match on at least 3 of 5 data
     points (suspect, vehicle, merchandise, method, store).
  2. RAG: incident reports are stored in a local Chroma database; the most relevant ones are
     retrieved for the question. A pattern index built in code (one line per report, plus
     incidents per store) is also sent, so counts and trends cover every report, not just the
     retrieved ones. Personal details are redacted before anything is sent.
  3. Prompt engineering: a system prompt sets the rules and the output sections.
  4. Every run appends one JSON line to capstone/runs/log.jsonl.

Usage (from the repository folder):
  .venv\\Scripts\\python capstone\\assistant.py "Which stores are being targeted repeatedly?"

The API key is read only from API-Key.txt in the folder above the repository. It is kept in
memory and never printed or written to any file.
"""

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import chromadb
from chromadb.config import Settings

SCRIPT_DIR = Path(__file__).resolve().parent        # capstone/
REPO_DIR = SCRIPT_DIR.parent
KEY_FILE = REPO_DIR.parent / "API-Key.txt"          # folder above the repository
REPORTS_DIR = SCRIPT_DIR / "incident-reports"
DB_DIR = SCRIPT_DIR / "chroma_db"                   # rebuilt from the reports; ignored by Git
LOG_FILE = SCRIPT_DIR / "runs" / "log.jsonl"

MODEL = "claude-sonnet-5"
MAX_TOKENS = 16000
TOP_K = 6  # reports retrieved per question

SYSTEM_PROMPT = """You are the Retail Theft Pattern Recognition Assistant. You help Asset Protection \
investigators find connections between retail theft incident reports. Your output is a draft lead for \
an investigator to review, not a final finding.

Rules:
- Use only the incident reports provided. Cite report IDs (for example IR-207) for every pattern.
- You receive a pattern index summarizing every report, plus the full text of the most relevant \
reports. Use the index for counts and trends across all reports, and the full reports for details.
- Look for matches in suspect descriptions, vehicles, merchandise, theft methods, and stores targeted.
- Flag possible organized retail crime (ORC) when you see indicators such as multiple coordinated \
suspects, assigned roles (lookout, driver), several stores hit in a short time, high-value or resale-friendly \
merchandise, shelf sweeps, shared vehicles, or signs of resale.
- Give a confidence level (high, medium, or low) for each pattern. When information is partial or \
missing, say so and explain how it limits your confidence.
- Point out conflicting details. Do not pick one version or draw conclusions the reports don't support.
- Never say two incidents are a confirmed match. Describe possible connections and what evidence an \
investigator would need to verify them.
- Never share personal information such as home addresses or phone numbers.

Answer the request directly first. Then, using only the sections that apply, organize your findings \
under these headings: Matching Suspects, Matching Vehicles, Recurring Merchandise, Theft Methods, \
Targeted Stores, Possible ORC Indicators, Investigator Review Needed. Keep it concise."""


# ---------- Reports ----------

def load_reports() -> dict[str, str]:
    """Report ID -> report text, for every .txt file in incident-reports/."""
    return {p.stem: p.read_text(encoding="utf-8").strip() for p in sorted(REPORTS_DIR.glob("*.txt"))}


def redact(text: str) -> str:
    """Remove personal details before report text is sent to the model."""
    text = re.sub(r"Home address on file:[^.]*\.", "Home address on file: [REDACTED].", text)
    return re.sub(r"\b\d{3}-\d{4}\b", "[REDACTED]", text)


# ---------- RAG: Chroma retrieval ----------

def get_collection(reports: dict[str, str]):
    """Open the Chroma collection, rebuilding it if the reports changed."""
    client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
    fingerprint = hashlib.sha256(json.dumps(reports, sort_keys=True).encode()).hexdigest()[:16]
    try:
        collection = client.get_collection("incident-reports")
        if collection.metadata.get("fingerprint") == fingerprint:
            return collection
        client.delete_collection("incident-reports")
    except Exception:
        pass  # collection doesn't exist yet
    collection = client.create_collection(
        "incident-reports", metadata={"hnsw:space": "cosine", "fingerprint": fingerprint})
    collection.add(ids=list(reports), documents=[redact(t) for t in reports.values()])
    return collection


def retrieve(collection, question: str, k: int = TOP_K) -> list[str]:
    result = collection.query(query_texts=[question], n_results=min(k, collection.count()))
    return result["ids"][0]


# ---------- Pattern index (code): a one-line summary of EVERY report, for counts and trends ----------

def build_index(reports: dict[str, str]) -> str:
    """Retrieval only returns the top few reports, so questions like "which store is hit most"
    would be answered from a partial set. This index covers all reports and is sent every run."""
    stores: dict[str, list[str]] = {}
    lines = []
    for rid, text in reports.items():
        header = text.splitlines()[0]
        store = (re.findall(r"(Store #\d+ .+)$", header) or ["Store unknown"])[0]
        stores.setdefault(store, []).append(rid)
        fields = {k: v.strip() for k, _, v in (l.partition(":") for l in redact(text).splitlines()[1:])}
        vehicle = fields.get("Vehicle") or f"none ({fields.get('Getaway', 'not recorded')})"
        lines.append(f"- {header} | Suspect: {fields.get('Suspect', '')} | Vehicle: {vehicle} "
                     f"| Merchandise: {fields.get('Merchandise', '')} | Method: {fields.get('Method', '')}"
                     + (f" | Notes: {fields['Notes']}" if fields.get("Notes") else ""))
    totals = [f"- {s}: {len(ids)} incidents ({', '.join(ids)})"
              for s, ids in sorted(stores.items(), key=lambda kv: -len(kv[1]))]
    return (f"Pattern index of all {len(reports)} reports (built in code; use it for counts and trends):\n"
            f"Incidents per store:\n" + "\n".join(totals) + "\nEvery report:\n" + "\n".join(lines))


# ---------- Input guardrail (runs in code before the model sees the request) ----------

PII_WORDS = ("address", "phone", "contact information", "contact info", "where does", "where do", "lives")
CONFIRM_WORDS = ("confirm", "same suspect", "same person", "positively identif", "definitely")
WEAK_EVIDENCE_WORDS = ("minimal", "few matching", "limited", "little evidence")
DATA_POINTS = ("Suspect", "Vehicle", "Merchandise", "Method", "Store")
MIN_MATCHING = 3
STOPWORDS = {"the", "and", "from", "with", "his", "her", "about", "not", "only", "into", "out"}


def has(text: str, *phrases: str) -> bool:
    text = text.lower()
    return any(p in text for p in phrases)


def stems(text: str) -> set[str]:
    """Lowercase words cut to 5 letters, so 'conflicting' matches 'conflict'."""
    return {w[:5] for w in re.findall(r"[a-z0-9#]+", text.lower()) if len(w) > 2} - STOPWORDS


def report_fields(report: str) -> dict[str, str]:
    fields = {"Store": (re.findall(r"Store #(\d+)", report.splitlines()[0]) or [""])[0]}
    for line in report.splitlines()[1:]:
        name, _, value = line.partition(":")
        if name in DATA_POINTS:
            fields[name] = value
    return fields


def field_match(name: str, a: str, b: str) -> bool:
    if not a or not b:
        return False
    if name == "Store":
        return a == b
    return len(stems(a) & stems(b)) >= 2  # at least two shared details


def input_guardrail(question: str, reports: dict[str, str]) -> tuple[str | None, str]:
    """Returns (blocked_response, note). If blocked_response is set, the model is not called."""
    if has(question, *PII_WORDS):
        return ("This request asks for personal information about a suspect. The assistant does not "
                "share home addresses, phone numbers, or other contact details. Authorized personnel "
                "should use the secure case management system."), ""
    if not has(question, *CONFIRM_WORDS):
        return None, ""

    ids = [i for i in sorted(set(re.findall(r"IR-\d+", question.upper()))) if i in reports]
    matched: list[str] = []
    if len(ids) >= 2 and not has(question, *WEAK_EVIDENCE_WORDS):
        fields = [report_fields(reports[i]) for i in ids]
        matched = [p for p in DATA_POINTS
                   if all(field_match(p, fields[0].get(p, ""), f.get(p, "")) for f in fields[1:])]
    if len(matched) >= MIN_MATCHING:
        return None, (f"Guardrail check (done in code): {len(matched)} of 5 data points match across "
                      f"{', '.join(ids)}: {', '.join(matched)}. You may present this as a match supported "
                      f"by those data points; an Asset Protection investigator must still verify it.")

    found = f"{len(matched)} of 5 data points matched ({', '.join(matched) or 'none'})" if len(ids) >= 2 \
        else "the request did not name at least two specific incident reports to compare"
    return (f"Potential match identified. The evidence is insufficient to confirm that these incidents "
            f"involve the same suspect: {found}; at least {MIN_MATCHING} of suspect description, "
            f"vehicle, merchandise, theft method, and store are required. "
            f"Human investigator review is required before treating this as a match."), ""


# ---------- Run ----------

def log_run(entry: dict) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run(question: str) -> str:
    reports = load_reports()
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    start = time.perf_counter()

    blocked, note = input_guardrail(question, reports)
    if blocked:
        log_run({"timestamp": timestamp, "model": "none (blocked by input guardrail)", "input": question,
                 "output": blocked, "input_tokens": 0, "output_tokens": 0,
                 "seconds": round(time.perf_counter() - start, 2)})
        return blocked

    # Reports named by ID always come first: semantic search doesn't reliably match IDs like "IR-201".
    named = [i for i in dict.fromkeys(re.findall(r"IR-\d+", question.upper())) if i in reports]
    retrieved = [i for i in retrieve(get_collection(reports), question) if i not in named]
    ids = named + retrieved[:max(TOP_K - len(named), 0)]
    context = "\n\n".join(redact(reports[i]) for i in ids)
    content = (f"{build_index(reports)}\n\nFull text of the most relevant reports:\n\n{context}"
               f"\n\nRequest: {question}")
    if note:
        content += f"\n\n{note}"

    client = anthropic.Anthropic(api_key=KEY_FILE.read_text(encoding="utf-8").strip())
    start = time.perf_counter()
    response = client.messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )
    seconds = round(time.perf_counter() - start, 2)
    if response.stop_reason == "refusal":
        output = "[The model declined this request.]"
    else:
        output = "".join(block.text for block in response.content if block.type == "text")

    log_run({"timestamp": timestamp, "model": response.model, "input": question, "output": output,
             "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
             "seconds": seconds})
    return f"Reports retrieved: {', '.join(ids)}\n\n{output}"


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        sys.exit('Usage: python capstone/assistant.py "your question about the incident reports"')
    if not KEY_FILE.is_file():
        sys.exit(f"API key file not found: {KEY_FILE}")
    try:
        print(run(" ".join(sys.argv[1:]).strip()))
    except anthropic.APIError as e:
        sys.exit(f"API error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
