# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**Tagline:** AI-powered CBLM drafting for TESDA trainers.

A backend-first AI application that takes a TESDA Training Regulation (TR) PDF, an
Enhanced CBC `.docx`, and a trainer's Session Plan, and generates per-Learning-Outcome
CBLM sections, via an explicit multi-agent LangGraph pipeline. The TR, the CBC, and the
Session Plan are all trainer-supplied/trainer-owned. CBLM is the only document the
system generates. Capstone project for Flyrank's Backend AI Engineering track. The
graded artifact is the agent workflow, not the UI.

**Current state: early build.** `docs/todos/BUILD_CHECKLIST.md` §0 to 1 (FastAPI skeleton,
config, `/health`, lint/test commands, data model) is done, including migrations
`0001_initial` and `0002_cblm_only` (dropped `jobs.kind` and `session_plans`), **applied to a
live Supabase project**. §2 to §8 are not: there is **no parser, no LangGraph node, no Inngest
function, and no UI app yet** (`web/` does not exist). The `tr_cache` table still needs a
**new** migration (`0003`); do not edit the applied ones. See
`docs/todos/BUILD_CHECKLIST.md` §1, and check it before assuming any given piece exists.

**Frontend (2026-12-23):** the UI is a minimal **Nuxt** chat app using Nuxt UI chat
components, with `chat-ui-mockup/` as its visual reference. The Next.js `frontend/` stays in
the repo, **frozen**: no further work goes into it, do not delete it. See
`docs/plan/PLAN.md` §1 Frontend row and `docs/todos/BUILD_CHECKLIST.md`.

## Commands

Backend (`backend/`, uv-managed, Python 3.12 in `.venv`):

```bash
cd backend && uv sync
```

```bash
cd backend && uv run pytest -q
```

```bash
cd backend && uv run pytest tests/test_health.py::test_health -q
```

```bash
cd backend && uv run ruff check . && uv run ruff format --check .
```

```bash
cd backend && uv run uvicorn app.main:app --reload
```

Migrations (Alembic; the DB is a live Supabase project, so **ask before `upgrade`**):

```bash
cd backend && uv run alembic current
```

```bash
cd backend && uv run alembic upgrade head
```

Inngest dev server (not wired yet, `docs/todos/BUILD_CHECKLIST.md` T11a):

```bash
inngest dev -u http://localhost:8000/api/inngest
```

Frontend: **Nuxt, not built yet** (`docs/todos/BUILD_CHECKLIST.md`). Will live in a new
`web/` directory as its own process, reaching FastAPI over HTTP through Nitro server routes.

`frontend/` (Next 16 + React 19 + Tailwind v4) is **frozen**. It still builds/lints, but
no further work goes into it:

```bash
cd frontend && npm run lint
```

```bash
cd frontend && npm run build
```

## Architecture

### Backend (`backend/app/`)

`main.py` builds the FastAPI app from `core/config.py` settings (pydantic-settings,
reads `backend/.env`; see `.env.example`) and includes routers from `api/`. `api/health.py` and `api/projects.py`
(still a hardcoded `GET /projects` stub) are wired in. Routers are registered explicitly in
`main.py`. There is
no autodiscovery.

The intended runtime shape (none of it built yet, see `docs/specs/SYSTEM_DESIGN.md`): FastAPI
sends an event to Inngest; an Inngest function runs the LangGraph pipeline, which pauses at a
human review interrupt (checkpointed to `jobs.checkpoint`), resumes via
`POST /jobs/{id}/resume`, then renders `.docx` through `docxtpl`. Postgres and file
storage are Supabase.

### Frontend

**Nuxt is the active plan; nothing is built yet.** The intended shape (see
`docs/plan/PLAN.md` §1 Frontend row and `docs/specs/DESIGN.md`): a `web/` Nuxt app, its own
process, proxying to FastAPI through Nitro (so no CORS middleware): three uploads for the
TR/CBC/Session Plan, job-status polling, a UC/LO selection and alignment-review step on
`awaiting_review`, and a download for the final `.docx`.

### `frontend/` (frozen Next.js prototype, `frontend/src/`)

Kept in the repo for reference, not deleted, but receives no further work. Four flows
under `app/projects/[id]/`: `sources` → `select` → `run` (with `run/review`) →
`results`, all rendered from `lib/mock.ts` fixtures. No HTTP client was ever wired in.
`app/globals.css`'s design tokens (ported from `ui_kits/cbc/tokens.css`) and the
accessibility comments from `docs/specs/DESIGN.md` §11 remain the design system's
historical record if the UI is ever revisited.

### Deployment

`render.yaml` deploys the FastAPI service only. There is no queue or worker service:
Inngest calls functions served by the API itself. Its keys are commented out until
`docs/todos/BUILD_CHECKLIST.md` §5. Postgres/storage
are deliberately absent: Render's free Postgres expires 30 days after creation, so
`docs/plan/PLAN.md` §1 uses Supabase.

## Where things are

`docs/` is organized by document type. **These are living references. When a
decision, scope boundary, or diagram materially changes, update the doc in place (and
this section, if the doc's role or location changes) rather than letting it drift out
of sync with the code.**

- `docs/plan/PLAN.md`: locked scope decisions and the agent workflow design. Read
  this first. `docs/plan/PLANNING_DIAGRAM.md` is the accompanying diagram.
  `docs/plans/PROJECT_MANAGEMENT.md`: GitHub Project setup, issue taxonomy, labels,
  automation mapping, and operating cadence for execution tracking.
- `docs/todos/BUILD_CHECKLIST.md`: the actual build order. Source of truth for "what's
  done."
- `docs/specs/CBC_DOMAIN_RULES.md`: TESDA domain rules, house rules, and the
  traceability chain.
- `docs/specs/SYSTEM_DESIGN.md`, `docs/specs/ARCHITECTURE.md`,
  `docs/specs/TECHNICAL_DIAGRAMS.md`, `docs/specs/DATA_MODEL_DIAGRAMS.md`,
  `docs/specs/USECASE_DIAGRAM.md`, `docs/specs/PRD.md`: architecture and data model
  detail.
- `docs/specs/DESIGN.md`, `docs/specs/USER_FLOWS.md`: UI/UX design spec.
- `docs/prompts/`: prompt source docs (`BUILD_PROMPT.md`, `DESIGN_PROMPT.md`,
  `PROMPTS.md`) used to drive generation of the specs/design above, not runtime
  prompts.
- `docs/assets/`: reference diagrams/images (data model, user
  flows) linked from the specs above.
- `prototype/`: static self-contained HTML prototype (`standalone.html`, no build
  step) that the Next.js app was built from. `ui_kits/cbc/` holds its component,
  foundation, and screen fragments plus `tokens.css`.
- `chat-ui-mockup/`: static mockup of a chat-based UI (`index.html`, no build step) and
  its `DESIGN_SPEC.md`. The visual reference for the Nuxt app.
- `reference/`: the 2026 Style Specification Matrix PDF that
  `docs/specs/CBC_DOMAIN_RULES.md` cites. `fixtures/` holds sample data.
- `.claude/` is gitignored, so anything under it (including the
  `cbc-pipeline-planner` subagent definition) is local-only and absent from a fresh
  clone.

## Locked scope decisions (see docs/plan/PLAN.md §1 for full table + rationale)

- Single-user MVP, no auth. **Three required uploads: TR PDF (typed-text, no OCR needed) +
  Enhanced CBC `.docx` + trainer's Session Plan (PDF, format TBC at M1).**
- MVP volume: one competency (~4 to 5 LOs), not a full qualification.
- The CBC Module is **not generated. It is a required input** (REVERSED AGAIN
  2026-08-18, final). Neither is the Session Plan generated (REVERSED 2026-08-22), but
  unlike the CBC's original design, Session Plan's *removal from generation* was itself
  reversed the same day into "required parsed input". The TR, the CBC, and the Session
  Plan are all trainer-owned; CBLM is the system's only generated output. Pipeline order:
  `TR + Enhanced CBC + Session Plan (all uploaded) → parse → align → ⏸ trainer reviews the
  alignment and picks UC + LO(s) → CBLM`. The interrupt and the UC/LO selection happen at
  the same pause, right after `align_sources`. This deletes the CBC-generation node's
  compounding-error chain, the `draft_session_plan` (generation) node, and any
  topic-derivation guesswork in `draft_cblm`. The TR is parsed in full and is the
  grounding authority; the CBC drives per-LO generation; the Session Plan supplies CBLM's
  topic list and `1.1.1`-style numbering directly, via `parse_session_plan` (no LLM).
  Everything generated must still trace to an Assessment Criterion. See
  `docs/specs/CBC_DOMAIN_RULES.md` §9, resolved 2026-08-22.
- Grounding: **TR-grounded traceability, not exemplar RAG** (locked 2026-08-18). Style
  is supplied deterministically by the 2026 Style Specification Matrix + Caravan house
  rules (`docs/specs/CBC_DOMAIN_RULES.md` §1, §8), which displaced retrieval's original
  job. The
  Validator asserts the chain: generated CBLM content → CBC assessment criterion → TR
  performance criterion / critical aspect.
- TR parsing: `pdfplumber.extract_tables()` → whitespace repair → LLM structuring →
  Pydantic. Flat text extraction loses table column boundaries and silently
  misattributes performance criteria to the wrong element. Don't regress to it.
- Vector store / embeddings: **cut from MVP.** Retrieval sits behind `RetrieverProtocol`
  with a few-shot default; a Pinecone adapter is kept as insurance in case the capstone
  rubric names RAG. LLM: an OpenAI-compatible API, set by
  `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` (since 2026-12-24; the model is not named in
  the docs for now). The LLM is a paid API, not a free tier, so
  every call costs money. Database and storage stay on Supabase, the only free-tier service
  (confirmed 2026-12-24).
- Orchestration: LangGraph, explicit state + conditional branching. This *is* the
  graded artifact, so don't collapse it into a simpler chain.
- Execution: Inngest background functions, not synchronous request/response. Since
  2026-12-22. Inngest only starts the graph; the retry edge, interrupt and
  checkpoint stay in LangGraph. Functions use `retries=0`. See `SYSTEM_DESIGN.md` §2.
- Backend: FastAPI/Python. Frontend: minimal Nuxt chat app (Nuxt UI), own process over HTTP
  (uploads, job-status view, review step, download link). Do not build a full trainer
  dashboard/product. `frontend/` (Next.js) stays, frozen.
- Output: generate → `.docx` via `docxtpl` against real TESDA template files. No
  in-app rich editor. The Nuxt canvas shows a **read-only** preview of the `.docx`
  (`docx-preview`, since 2026-12-24); the trainer downloads it to edit in Word.
- Output validation is deterministic (structural checks), not another LLM call.

## Working conventions

- Treat `docs/plan/PLAN.md`'s locked decisions as constraints, not suggestions. If a
  task seems to require deviating from one (e.g. adding auth, using a different
  parser, making CBC Module an LLM agent), flag it rather than silently implementing
  the deviation.
- No fixed deadline, but the plan explicitly treats scope creep as the top risk.
  don't gold-plate beyond what `docs/todos/BUILD_CHECKLIST.md` calls for at the current
  milestone.
- LLM call pacing against the provider's rate limit is a graph-topology decision
  (`docs/todos/BUILD_CHECKLIST.md` §5), not a tuning knob to add later.
- When a doc under `docs/` changes in a way that shifts scope, architecture, or status
  (a locked decision flips, a milestone completes, a new spec doc is added), update
  that doc and, if needed, the `Where things are` list above in the same change.
  don't let this file drift into describing a docs layout that no longer exists.

## Don't

Hard limits for this repo. The locked scope decisions above carry the reasons.

- **Don't write code unless asked this turn.** The owner is learning and writes the code
  themselves. Read `RULES.md` first; guide with questions and hints, give code only when
  explicitly asked.
- **Don't edit or delete an applied migration** (`0001`, `0002`). Schema changes go in a new
  migration. Don't run `alembic upgrade` without asking.
- **Don't commit institutional files.** Nothing from `private/`, no real CBC/CBLM `.docx`,
  no `.env`. Only sanitized files in `fixtures/sanitized/`.
- **Don't force-push, and don't push to `main`.** Branch, push, open a PR.
- **Don't touch `frontend/`.** It is frozen. Don't delete it either.
- **Don't build outside the plan:** no auth, no vector store as the default, no generated CBC
  or Session Plan, no LLM validator, no synchronous job handling, no Gradio, no CORS
  middleware. If a task seems to need one, flag it.
- **Don't regress TR parsing to flat text extraction.**
- **Don't mount a UI into the FastAPI app.** The Nuxt app is its own process.
- **Don't treat an old doc as truth.** If two docs disagree, check
  `docs/todos/BUILD_CHECKLIST.md` and `docs/plan/PLAN.md` and tell the owner.

## Where each kind of rule lives

- **This file:** facts, commands and don'ts. Short, read every session.
- **Skills:** repeatable procedures with steps (for example, a release or review checklist).
- **Hooks:** rules that must hold every time, enforced in code. Today there is one: `ruff
  format` after a Python edit (`.claude/settings.json`). A pre-commit check that blocks
  sensitive files (`private/`, `.env`, real `.docx`) is not set up yet.
