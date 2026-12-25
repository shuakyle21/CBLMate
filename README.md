# tesda-cbc-agent

AI-powered CBLM drafting for TESDA trainers.

A trainer uploads three documents they already own, and the system drafts the
Competency-Based Learning Materials (CBLM) for each selected Learning Outcome, to be
reviewed and finished in Word.

> **Status: early build.** The FastAPI skeleton, `/health` and the data model are done.
> The parsers, the LangGraph pipeline, the background jobs and the UI are **not built yet**.
> See the [build checklist](docs/todos/BUILD_CHECKLIST.md).

## How it will work

| Input | Format |
|---|---|
| Training Regulation (TR) | typed-text PDF |
| Enhanced CBC | `.docx` |
| Session Plan | PDF |

```
upload → parse → align → trainer reviews and picks UC + LOs → draft → validate → .docx
```

- **CBLM is the only generated document.** The TR, CBC and Session Plan stay the trainer's.
- **Every generated item must trace** to a CBC assessment criterion and a TR performance
  criterion or critical aspect.
- **Validation is deterministic**: structural checks, not a second LLM.
- **A person stays in the loop**: the run pauses for review before drafting.

## Stack

| Part | Choice | State |
|---|---|---|
| API | FastAPI (Python) | skeleton |
| Data | Supabase Postgres, SQLAlchemy, Alembic | schema applied |
| Agent workflow | LangGraph | planned |
| Background jobs | Inngest | planned |
| LLM | any OpenAI-compatible API | planned |
| UI | Nuxt with Nuxt UI chat components | planned ([mockup](chat-ui-mockup/index.html)) |

## Run the backend

Needs [uv](https://docs.astral.sh/uv/).

```bash
cd backend
uv sync
cp -n .env.example .env
uv run uvicorn app.main:app --reload
```

Then open <http://localhost:8000/health>. `GET /projects` returns placeholder data for now.

Checks:

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

## Documentation

| Question | Read |
|---|---|
| What is in scope, and why | [PLAN.md](docs/plan/PLAN.md) |
| What is built, and what is next | [BUILD_CHECKLIST.md](docs/todos/BUILD_CHECKLIST.md) |
| TESDA domain rules | [CBC_DOMAIN_RULES.md](docs/specs/CBC_DOMAIN_RULES.md) |
| How the parts fit | [SYSTEM_DESIGN.md](docs/specs/SYSTEM_DESIGN.md) |
| UI design | [DESIGN.md](docs/specs/DESIGN.md) |

Capstone project for Flyrank's Backend AI Engineering track. The graded artifact is the
agent workflow, not the UI.
