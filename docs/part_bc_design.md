# Part B/C design notes (Xu)

Pair 11 - PORT_BASE 9110 - prefix p11 - SEED 11 - Santa Clara / Sunnyvale / Cupertino

## 1. Module layout

| File | Role |
| --- | --- |
| `backend/app/models_assistant.py` | preferences, saved items, (temporarily) events |
| `backend/app/deps.py` | current-student identity, server-injected |
| `backend/app/assistant/model_client.py` | only place that talks to Ollama |
| `backend/app/assistant/tools.py` | 5 tool schemas + implementations |
| `backend/app/assistant/agent.py` | `run_assistant` loop |
| `backend/app/assistant/confirm.py` | confirmation gate (own module, Part C) |
| `backend/app/assistant/prompts.py` | BASELINE vs HARDENED prompt, untrusted-data wrapper |
| `backend/app/routers/assistant.py` | `POST /assistant/chat` |

## 2. Tool schemas

TODO(xu): one subsection per tool - parameters, types, no-match wording,
return format. Review before implementing.

## 3. Loop

TODO(xu): iteration ceiling, message shapes, where confirm_action sits,
what gets logged.

## 4. Part C

- Confirmation gate: which tool, decline path, evidence.
- Injection: the poisoned row, the five queries, before/after.
- Reliability: 20+ turns, four failure classes, the one repair path.

## 5. Open questions for Srija

- `jobs.skills` separator and `category` exact values
- what `location` holds for remote jobs ("Remote"?)
- when events move from `models_assistant.py` into her `models.py`
- her seed script must not truncate the whole database on re-run
- job/event descriptions must not be escaped or sanitised (Part C needs raw text)
