# Retail Theft Pattern Recognition Assistant

## What It Does

The Retail Theft Pattern Recognition Assistant helps Asset Protection investigators and loss prevention teams find connections between retail theft incident reports that are usually reviewed one at a time. You ask a question in plain English, and the tool drafts investigative leads: matching suspect descriptions, matching vehicles, recurring merchandise theft, theft methods, stores that are repeatedly targeted, and possible organized retail crime (ORC) patterns such as coordinated crews hitting several stores in one day.

It combines prompt engineering and retrieval-augmented generation (RAG). The incident reports are stored in a local Chroma vector database, and the most relevant reports are retrieved for each question. A pattern index built in code summarizes every report, so counts and trends always cover the full set. An input guardrail runs in code before the model sees a request. It blocks requests for a suspect's personal information, and it blocks requests to confirm a suspect match unless the reports match on at least 3 of 5 data points. Personal details are redacted before anything is sent to the model. Every answer is a draft lead with confidence levels and must be verified by an investigator. All incident reports are fictional.

## Demo

![Assistant answering a question about organized retail crime patterns](screenshot.png)

Demo video: [L Hardison_GBUS 562 Capstone Project Presentation.mp4](https://1drv.ms/v/c/58529d7fc3109c71/IQB8nmB0u9W4SrKi_ldY2nt6AZHYeWTIE0m58FGLqTbAZ4I?e=iUjuC6) (OneDrive)

## How to Run

1. From the repository folder, install the requirements into the virtual environment:

   ```
   .venv\Scripts\pip install -r capstone\requirements.txt
   ```

2. Put your Anthropic API key in `API-Key.txt` in the folder **above** the repository. The tool reads the key only from that file and never writes it anywhere.

3. Ask a question:

   ```
   .venv\Scripts\python capstone\assistant.py "Identify possible organized retail crime patterns across all incident reports."
   ```

   More examples:

   ```
   .venv\Scripts\python capstone\assistant.py "Which stores are targeted most often across all incidents?"
   .venv\Scripts\python capstone\assistant.py "Analyze theft reports and identify whether the same vehicle appears across incidents"
   .venv\Scripts\python capstone\assistant.py "Confirm whether IR-201 and IR-211 involve the same suspect."
   ```

Each run appends one JSON line to `capstone/runs/log.jsonl` with `timestamp`, `model`, `input`, `output`, `input_tokens`, `output_tokens`, and `seconds`. The first run builds the Chroma database in `capstone/chroma_db/`, which is rebuilt automatically when the reports change and is not committed to Git.

| File | Purpose |
|---|---|
| `assistant.py` | The tool: input guardrail, Chroma retrieval, pattern index, prompt, logging |
| `incident-reports/` | 18 fictional incident reports (IR-201 to IR-218) |
| `requirements.txt` | Python packages |
| `runs/log.jsonl` | Log of every run |
| `proposal.md` | Original capstone proposal |
| `writeup.md` | Writeup: approach, business case, example run, reflection |
