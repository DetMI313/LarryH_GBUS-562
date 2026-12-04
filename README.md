Clone this repository: https://github.com/DetMI313/LarryH_GBUS-562.git

## About

This repository contains coursework, projects, and assignments completed for GBUS 562.

## Weekly Work

1. Week 1: An AI-coded Connect 4 game built with Claude Code.
2. Week 2: Prompt Lab, a single-page chat app (`week-02/prompt-lab.html`) that sends prompts to Claude (`claude-sonnet-5`) with an optional system prompt and exports each conversation as Markdown. Saved runs go in `week-02/runs/`.
3. Week 3: A document Q&A tool (`week-03/ask.py`) that uses retrieval-augmented generation (RAG). It indexes a document folder in its own Chroma database, retrieves the most relevant chunks, and has Claude (`claude-sonnet-5`) answer only from them. Use `--docs` to pick the folder (default `week-03/copperline-docs`) and `--save` to write a run to a file. Saved runs go in `week-03/runs/`, and the writeup is `week-03/writeup.md`.
4. Week 4: an AI agent that prepares replies to HR emails using tools from an MCP server, built with Claude Code.
5. Week 5: a team of AI agents that prepares a company's response to supplier emails, built with Claude Code. It works for any company folder chosen with `--org` (default `week-05/brookfield-bikes`); saved runs for Copperline Coffee Machines are in `week-05/runs/`, and the writeup is `week-05/writeup.md`.
6. Week 6: an evaluation program (`week-06/eval.py`) for the capstone Retail Theft Pattern Recognition Assistant (proposal in `capstone/proposal.md`). It runs every case in `week-06/test-cases.csv` against sample incident reports (`week-06/incident-reports.md`), grades it automatically where possible, and asks you to decide the rest. An input guardrail checks requests to confirm a suspect match in code before the model sees them. Each run is saved as the next `week-06/runs/eval-N.txt` (`eval-1.txt` is before the guardrail, `eval-2.txt` after). The prompts are in `week-06/prompts.md` and the writeup is `week-06/writeup.md`.
7. Week 7: a model comparison (`week-07/compare_models.py`) for the capstone. It runs all 8 Week 6 test cases against `claude-sonnet-5` and `claude-haiku-5-5` through the same Week 6 pipeline, grades them with the same PASS/FAIL method as `week-06/eval.py`, and reports each model's pass count, average cost per run (prices from `week-07/prices.csv`), and average seconds per run. Every run is appended as one JSON line to `week-07/runs/compare.jsonl`. The prompt is in `week-07/prompts.md` and the writeup is `week-07/writeup.md`.

