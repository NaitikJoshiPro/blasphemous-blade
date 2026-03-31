# blasphemous-blade

**AI Workflow Evaluator** — scores how effectively a software engineer uses AI during coding sessions.

Upload one or more coding transcripts. Get a structured 100-point score, metric breakdown, phase timeline, security audit, and an optional holistic AI evaluation.

---

## Features

- Ingests `.txt`, `.json`, `.md` transcript formats
- Detects workflow phases: Planning / Implementation / Debugging / Iteration
- 14 structured metrics across 75 points (guideline + heuristic)
- Dynamic AI evaluation via Claude for 25 holistic points
- Automatic secret/PII redaction with scoring penalty
- Multi-transcript comparison mode
- CLI + web UI (no build step)

---

## Setup

**Requirements:** Python 3.10+

```bash
git clone https://github.com/naitikjoshipro/blasphemous-blade
cd blasphemous-blade
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

---

## Running locally

### CLI

```bash
# Single transcript
python cli.py evaluate examples/good_transcript.txt

# Multiple transcripts (comparison mode)
python cli.py evaluate examples/good_transcript.txt examples/poor_transcript.json

# Skip dynamic AI evaluation (structured score only)
python cli.py evaluate examples/good_transcript.txt --no-dynamic

# Write JSON output to file
python cli.py evaluate transcript.txt --out-file result.json
```

### Web UI

```bash
python cli.py serve
# or
python server.py
```

Open `http://localhost:5000` — drag and drop transcript files, toggle dynamic scoring, view results.

---

## Claude Terminal integration

If no `ANTHROPIC_API_KEY` is set, the dynamic evaluator automatically falls back to the locally authenticated **Claude Code CLI**:

```bash
# Ensure Claude Code CLI is installed and authenticated
claude --version

# Run evaluation — dynamic scoring uses your local session
python cli.py evaluate transcript.txt
```

No API key needed. The system calls `claude -p "<prompt>"` as a subprocess.

---

## Optional API setup

To use the Anthropic API instead of the Claude CLI:

1. Add your key to `.env`:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```
2. Optionally override the model:
   ```
   CLAUDE_MODEL=claude-opus-4-6
   ```

The API key is **never hardcoded**. `.env` is gitignored.

---

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | _(unset)_ | Anthropic API key — if set, used for dynamic scoring |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Model for dynamic evaluation |
| `PORT` | `5000` | Web server port |
| `FLASK_DEBUG` | `false` | Enable Flask debug mode |

---

## Scoring system

| Category | Type | Max pts |
|---|---|---|
| Prompt Clarity | Guideline | 6 |
| Iteration Quality | Guideline | 5 |
| Debugging Strategy | Guideline | 5 |
| Use of AI Feedback | Guideline | 4 |
| Context Management | Guideline | 4 |
| Tool Usage Awareness | Guideline | 4 |
| Error Handling Behavior | Guideline | 4 |
| Security Awareness | Guideline | 3 |
| Engineering Best Practices | Guideline | 4 |
| Prompt Compression Efficiency | Heuristic | 6 |
| Redundancy Control | Heuristic | 6 |
| Cognitive Load Management | Heuristic | 6 |
| Exploration vs Execution Balance | Heuristic | 6 |
| Abstraction Usage | Heuristic | 6 |
| Conversation Arc Quality | Heuristic | 6 |
| Dynamic AI Evaluation | Dynamic (Claude) | 25 |
| Security Penalty | Deduction | up to -10 |

**Score ranges:** 90+ = A+ (excellent) · 80–89 = B+ · 70–79 = C+ · <70 = C/D

---

## Security notes

The system automatically scans for and redacts:

- API keys (`sk-*`, `AKIA*`, `AIza*`, GitHub tokens)
- Passwords and secrets in plaintext
- Private keys
- Connection strings (Postgres, MySQL, MongoDB, Redis)
- Email addresses (PII)

Each detected violation applies a penalty (up to -10 pts total) and replaces the value with a placeholder like `[REDACTED_API_KEY]`.

**Never commit `.env`.** It is listed in `.gitignore`.

---

## Transcript formatting guidelines

The parser handles noisy, real-world transcripts. For best results:

**Plain text** — prefix turns with role labels:
```
User: your prompt here
Assistant: response here
```

**JSON** — any of these schemas work:
```json
{"messages": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}
```
```json
[{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
```

**Markdown** — use headers or bold labels:
```markdown
### User
Your prompt here.

### Assistant
Response here.
```

Timestamps, if present, are preserved as metadata. Omitting them is fine.

---

## Project structure

```
blasphemous-blade/
├── ingestion/        # Format detection + transcript loading
├── parser/           # Phase segmentation (planning/impl/debug/iteration)
├── security/         # Secret redaction + PII detection
├── evaluator/        # Structured scoring + dynamic Claude evaluation
├── output/           # JSON formatter + human-readable summary
├── prompts/          # Evaluation prompt template (eval_prompt.md)
├── frontend/         # Single-file web UI (index.html)
├── examples/         # Sample transcripts
├── cli.py            # CLI entry point
├── server.py         # Flask web server
└── models.py         # Shared data classes
```
