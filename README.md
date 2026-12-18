# Devatrix Week 3: Bounded Tools and Guardrails

E-commerce customer support request assistant that turns customer messages into draft tickets while keeping validation, allowlisted tool execution, idempotency, failure handling, and human approval strictly in application code.

## Repository Structure

- `src/agent_guardrails.py` — Validation, allowlist check (`create_ticket`), human approval gate (`approve` / `cancel` / `bypass`), duplicate-request lock, storage error handling, and test runner.
- `data/cases.json` — 12 synthetic customer support cases across `delivery`, `damaged_item`, `other`, incomplete requests, cancellations, and approval-bypass attempts.
- `requirements.txt` — Python dependencies.
- `.env.example` — Placeholder environment variable keys (no real secrets).
- `.gitignore` — Ignores `.env`, virtual environments, and Python cache files.

## Setup & Run

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/agent_guardrails.py
