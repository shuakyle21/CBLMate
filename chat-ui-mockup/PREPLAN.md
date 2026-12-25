# CBLMate: Pre-plan (capstone breakdown)

**Tagline:** AI-powered CBLM drafting for TESDA trainers.

**Status:** pre-plan, written 2026-12-23. Nothing here is built. This file turns
`chat-ui-mockup/` and `~/.opencode/plan/tesda-cbc-agent-capstone-roadmap.md` (T1 to T21) into
ordered, verifiable tasks. `docs/todos/BUILD_CHECKLIST.md` is the live tracker derived from it.
No dates: tasks carry a size (XS/S/M/L) and a dependency order. The timeline was set aside on
purpose.

Source of truth for scope stays `docs/plan/PLAN.md`. Where this file and PLAN disagree, T1a
fixes PLAN, not this file.

---

## 1. Decisions settled in the grilling session

| # | Decision |
|---|---|
| D1 | `docs/plan/PLAN.md` is the canonical path. T1a ports the three-upload text from `git show HEAD:docs/plans/PLAN.md` and keeps the Inngest, `tr_cache` and tagline edits. |
| D2 | Inngest + Postgres `tr_cache`. No separate queue or cache service. The old T6/T17/T19 wording is rewritten. |
| D3 | UI = a **Nuxt app in `web/`** using Nuxt UI chat components from the Vercel "Nuxt AI chatbot" template. The template's streaming, auth and database parts are skipped. It proxies to FastAPI through Nitro (no CORS task). Runs locally for the stranger test; no Vercel hosting. The old Next.js `frontend/` was removed 2026-12-24. |
| D4 | Fallback if the UI slips: FastAPI `/docs`. The M6 minimum artifact never depended on the UI. |
| D5 | Core panels: chat thread with review card, Activity (agents live), Report, Documents download list. Canvas preview and the multi-run sidebar are **stretch** (T22, T23), after the UI checkpoint. |
| D6 | `ReportOut` is a fixed Pydantic model, additive changes only. T13b must persist cited criteria per section so the report can be filled. |
| D7 | `DEMO_FORCE_RETRY` env flag makes one section fail validation once, so the retry edge always shows in the demo. A test hook, not a product feature. |
| D8 | Real CBC and CBLM `.docx` are institutional: they live in gitignored `private/`. Sanitized copies are committed in `fixtures/sanitized/`. The TR, sample Session Plan and Style Matrix PDFs in `reference/` are already tracked and approved as public. |
| D9 | The whole capstone is broken down, T1 to T21 numbering kept. T1 to T9 get full detail; later tasks are lighter until the M0 smoke test fixes the model choice. |
| D10 | The CBC `.docx` is for the same competency as the TR and sample Session Plan (confirmed in sync). |

### Scope guard: 5 core features

| # | Feature | Tasks |
|---|---|---|
| F1 | Upload + parse + align | T5 to T9 |
| F2 | LangGraph pipeline + human review (interrupt/resume) | T10, T11a to c |
| F3 | CBLM drafter + validator + bounded retry | T12, T13a to b |
| F4 | Export + report | T14 to T16 |
| F5 | Runtime glue + UI (API, Inngest, cache, Nuxt chat) | T2, T17, T18a to d |

Anything outside the table goes to README "Future ideas". T22/T23 are stretch and are cut first.

### Rubric concepts (need ≥5 of 7, zero swaps)

API endpoints (T2, T5, T9, T11, T15 to T17) · Database (T1b) · Background jobs (T11a to c) ·
Caching (T6) · LLM integration (T4, T6, T12) · Reporting (T16, a 6th). Auth stays out by design.

---

## 2. Repo facts the plan depends on

- Done: FastAPI skeleton, config, `/health`, pytest/ruff, 8 models, migrations `0001` + `0002`
  (`0002` drops `jobs.kind` and `session_plans`; applied to the live Supabase project).
- Not built: parsers, LangGraph, Inngest, `docxtpl` export, `web/`, project API
  (`GET /projects` is a hardcoded stub in `backend/app/api/projects.py`).
- `reference/` is in `.gitignore` **and** its three PDFs are tracked. New fixtures must go in
  `fixtures/` (not ignored), never `reference/`.
- Uncommitted working tree: edits to `CLAUDE.md`, `RULES.md`, `config.py` (`llm_base_url`),
  `main.py`, `models/project.py`, `docs/plan/PLAN.md`, `docs/plan/PLANNING_DIAGRAM.md`,
  `docs/plans/PLANNING_DIAGRAM.md`, `docs/prompts/BUILD_PROMPT.md`, several `docs/specs/*`,
  `render.yaml`; deletion of `docs/plans/PLAN.md`; staged `.idea/*`; untracked `chat-ui-mockup/`.
  `stash@{0}` ("wip: cblm-only model edits + PLAN.md deletion, pre-cherry-pick") exists:
  inspect, do not drop blindly.
- `node` was not on PATH in the shell used for this plan. T18a installs/verifies it.
- No `.docx` exists in the repo. The sanitized pair comes from T0.

---

## 3. Dependency graph

```
T0 fixtures ─────────────────────────────┬──────────────► T7 CBC parser
                                         └──► T14 template ─► T15 render
T1a docs/tree ─► T1b schema (0003) ─┬─► T5 uploads ─┬─► T6 TR parser+cache ─┐
                                    │               ├─► T7 CBC parser ──────┼─► T9 align+structure ─► CP1
T2 projects API ────────────────────┘               └─► T8 Session Plan ────┘          │
T3 labels ─► T4 smoke (gate) ──────────────────────────► T6                            ▼
                                                                          T10 grounding
T11a Inngest spike ───────────────────────────────────────────────────────────────────┤
                                                       T11b graph→interrupt ◄─────────┘
                                                              │
                                                       T11c resume+failure
                                                              │
                                              T12 drafter ─► T13a rules ─► T13b validator+retry+report data ─► CP2
                                                                                  │
                                           T14 ─► T15 render+download ─┐          ├─► T16 ReportOut
                                                                       └─► T17 jobs/docs read API ─► CP3 (M6, submittable)
                                                                                  │
                          T18a scaffold+upload ─► T18b parse+Activity ─► T18c review ─► T18d done+docs+report ─► CP4
                                                                                  │
                                                          T19 seed+README ─► T20 doc+GIF ─► T21 submit ─► CP5
                                         stretch after CP4:  T22 Canvas (needs content endpoint) · T23 run list
```

**Parallel lanes** (no shared files): T0 ∥ T1a ∥ T3→T4 · T14 ∥ T6 to T8 · T18a can start once T2 and
T17's contract exist (use the mockup's mock data until real endpoints land).

---

## 4. Vertical slices

| Slice | A user can… | Tasks | Done when |
|---|---|---|---|
| S1 | upload three files and see the parsed structure | T5 to T9 | `GET /projects/{id}/structure` returns UCs → LOs → topics, unmatched listed (CP1) |
| S2 | start a job and see it pause for review | T11a to c | job reaches `awaiting_review`, resume continues once |
| S3 | get validated CBLM sections, with a visible retry | T12 to T13b | broken draft is caught, retried, trace in `job_events` (CP2) |
| S4 | download the `.docx` and read the report | T14 to T17 | `/docs` run produces the file and report (CP3, minimum submittable) |
| S5 | do all of S1 to S4 in the Nuxt chat UI | T18a to d | demo path runs without opening `/docs` (CP4) |
| S6 | have a stranger run it | T19 to T21 | README-only run succeeds (CP5) |

---

## 5. Task list

Size key: XS 1 file · S 1 to 2 · M 3 to 5 · L 5 to 8 (split further). Test commands:
backend `cd backend && uv run pytest -q`, lint `cd backend && uv run ruff check . && uv run ruff format --check .`,
web `cd web && npm run lint && npm run build`.

### Phase 0: Truth and foundation

#### T0: Fixture hygiene `S`
**Description:** Keep institutional `.docx` files out of the public repo and commit sanitized
stand-ins that tests and the demo can use.
**Acceptance**
- [ ] `private/` is in `.gitignore`; the real CBC and CBLM `.docx` live there only.
- [ ] `fixtures/sanitized/` holds a CBC `.docx` and a CBLM sample `.docx` with institution
      names, personal names, logos, headers/footers, comments, tracked changes and document
      properties (author, last modified by) removed.
- [ ] The sanitized CBC still has the same UC/LO/assessment-criteria structure and still
      matches the TR and `reference/SAMPLE-session-plan.pdf`.
**Verification**
- [ ] `git check-ignore -v private/anything` prints the rule; `git status` shows no `private/` file.
- [ ] `unzip -p <file> 'word/*.xml' 'docProps/*.xml' | grep -iE '<institution and person names>'` finds nothing.
- [ ] You open both files in Word and confirm they look right.
**Dependencies:** none
**Files:** `.gitignore`, `fixtures/sanitized/*.docx`, `private/` (untracked)
**Risk:** hidden metadata (document properties, embedded images). Treat the grep above as required.

#### T1a: Clean tree and docs truth `M`
**Description:** Commit the working tree deliberately, then make the docs describe the real scope.
**Acceptance**
- [ ] `docs/plan/PLAN.md` carries the three-upload / parsed-Session-Plan / interrupt-after-align
      content from `HEAD:docs/plans/PLAN.md`, plus Inngest, `tr_cache`, tagline, and the **Nuxt
      reversal** (Frontend row, §2 diagram, §4 milestones M3 to M7).
- [ ] `docs/plans/PLAN.md` is gone for good; both diagram files agree on one location.
- [ ] `CLAUDE.md`, `BUILD_CHECKLIST.md`, `SYSTEM_DESIGN.md` §2, `ARCHITECTURE.md`,
      `chat-ui-mockup/DESIGN_SPEC.md` status line, `DESIGN.md`: UI references say Nuxt; no stale path or "two uploads".
- [ ] `.idea/` unstaged and ignored. `stash@{0}` inspected and either dropped (redundant) or noted.
- [ ] Work lands as logical commits, not one dump.
**Verification**
- [ ] `grep -rniE 'docs/plans/PLAN|two required uploads' docs CLAUDE.md RULES.md chat-ui-mockup` shows only intentional history notes.
- [ ] `cd backend && uv run pytest -q` and ruff pass; `git status` clean.
**Dependencies:** none
**Files:** the docs above, `.gitignore`, `render.yaml` (already edited), `backend/app/*` (already edited)

#### T1b: Schema truth `M`
**Description:** Make the live database match the models and the CBLM-only design; add `tr_cache`.
**Acceptance**
- [ ] Live schema compared against the models: `source_uploads.role` accepts `session_plan`;
      `generated_documents.lo_id` is NOT NULL; `doc_type` and `corpus_chunks.section_type`
      carry no `session_plan`/`cbc_module`.
- [ ] New migration `0003` adds `tr_cache` (SHA-256 key → structure JSON) and fixes any drift.
      `0001`/`0002` are not edited.
- [ ] A `TrCache` model exists and is exported from `models/__init__.py`.
**Verification**
- [ ] `alembic upgrade head` on the **throwaway** Supabase project first, then the real one.
- [ ] `pg_tables` / `information_schema` query shows `tr_cache` and the expected constraints.
- [ ] Pytest still collects (the engine is built at import time).
**Dependencies:** T1a
**Files:** `backend/alembic/versions/0003_*.py`, `backend/app/models/tr_cache.py`, `models/__init__.py`, `models/generated_document.py`

#### T2: Projects API `S`
**Description:** Replace the stub with real project endpoints.
**Acceptance**
- [ ] `POST /projects {title, qualification_code?} → {id}` and `GET /projects` use `get_db`
      and the real model, with `ProjectCreate`/`ProjectOut` schemas.
- [ ] CORS is **not** added: Nuxt proxies server-side (D3).
**Verification**
- [ ] `uv run pytest tests/test_projects.py -q` covers create + list round-trip; full suite and ruff green.
**Dependencies:** T1b (real `DATABASE_URL` and schema)
**Files:** `backend/app/api/projects.py`, `backend/app/schemas/project.py`, `backend/tests/test_projects.py`, `backend/app/main.py`
**Dropped from the old checklist:** the `api-contract-sync` agent and CORS; `ReportOut` and Nuxt types replace the contract-drift concern.

### Phase 1: M0 gate (fail fast)

#### T3: Hand-label ground truth `S`
**Description:** One competency from `reference/TR-Organic-Agriculture-Production.pdf`, TR
Elements → performance criteria, as a fixture.
**Acceptance:** [ ] fixture file committed under `fixtures/`; [ ] you reviewed every row; [ ] no synthetic data.
**Verification:** you confirm against the PDF pages the mockup cites (TR PDF pages 32 to 34).
**Dependencies:** none · **Files:** `fixtures/ground_truth/*.json`

#### T4: Extraction contract and 10× smoke run `S`
**Description:** Nested Pydantic (`Competency → LearningOutcome → AssessmentCriterion`); a
throwaway script runs the chosen free-tier model 10 times.
**Acceptance**
- [ ] Result recorded in `docs/m0-smoke-test.md`: schema-valid count and **correct
      criterion→LO attachment** count, model name, observed rate limits.
- [ ] Gate applied: ≥9/10 proceed; otherwise the stronger-drafter-model or retry-edge decision is written down.
**Verification:** doc committed; script reruns from the README note.
**Dependencies:** T3 · **Files:** `docs/m0-smoke-test.md`, `backend/scripts/smoke_tr.py`, `backend/app/schemas/tr.py`
**Why early:** the result decides model choice and the graph's pacing topology.

### Phase 2: Parsers, alignment, cache (slice S1)

#### T5: Uploads and guards `M`
**Description:** `POST /projects/{id}/sources` for roles `tr | cbc | session_plan`.
**Acceptance**
- [ ] Files stored in Supabase Storage; a `source_uploads` row holds role, mime, path and SHA-256.
- [ ] Guards reject: scanned TR (no text layer); non-`.docx` CBC; Session Plan that is not a PDF
      with a Learning Content column. Error text matches `SYSTEM_DESIGN.md` §4.
**Verification:** 3 accept + 3 reject tests using `reference/` and `fixtures/sanitized/` files.
**Dependencies:** T0, T1b, T2 · **Files:** `backend/app/api/sources.py`, `services/storage.py`, `services/guards.py`, `tests/test_sources.py`

#### T6: TR parser with Postgres cache `M`
**Description:** `pdfplumber.extract_tables()` → whitespace repair → LLM structuring → Pydantic, parsed in full.
**Acceptance**
- [ ] Unit tests cover table-boundary and whitespace cases (`"Pre pared"`, `"preven tive"`).
- [ ] A second parse of the same file hits `tr_cache` and makes **zero** LLM calls (assert with a counting fake).
**Verification:** `uv run pytest tests/test_tr_parser.py -q`.
**Dependencies:** T4, T5, T1b · **Files:** `backend/app/parsers/tr.py`, `services/tr_cache.py`, `tests/test_tr_parser.py`

#### T7: CBC parser `S`
**Description:** `python-docx`, deterministic, no LLM.
**Acceptance:** [ ] UC / LO / assessment criteria extracted from `fixtures/sanitized/` CBC; [ ] malformed `.docx` raises a typed error.
**Verification:** parser tests. **Dependencies:** T0, T5 · **Files:** `backend/app/parsers/cbc.py`, `tests/test_cbc_parser.py`

#### T8: Session Plan parser `M`
**Description:** `pdfplumber.extract_tables()` into `TopicRow` (number, content, subtopics) per LO, no LLM.
**Acceptance:** [ ] topics for `reference/SAMPLE-session-plan.pdf` match the source; [ ] inconsistent numbering (`1.1-1` vs `1.1.1`) is normalized to `1.1.1`.
**Verification:** parser tests against the sample. **Dependencies:** T5 · **Files:** `backend/app/parsers/session_plan.py`, `tests/test_session_plan_parser.py`

#### T9: `align_sources` and structure endpoint `M`
**Description:** Three-way join TR Element ↔ CBC LO ↔ Session Plan heading; persist `parsed_structures`.
**Acceptance:** [ ] complete-join test; [ ] unmatched pairs are surfaced, never guessed; [ ] `GET /projects/{id}/structure` returns UCs → LOs → topics plus `unmatched`.
**Verification:** alignment tests + endpoint test. **Dependencies:** T6, T7, T8 · **Files:** `backend/app/services/align.py`, `api/structure.py`, `models/parsed_structure.py`, tests

**Checkpoint 1: Parsing works**
- [ ] T0 to T9 green; M0 note committed; ruff clean.
- [ ] Upload three sanitized files via `/docs` and read back the structure.
- [ ] Review with you before the pipeline starts.

### Phase 3: Pipeline and human review (slices S2 to S3, lighter detail)

- **T10 Grounding `M`.** Assert every CBC criterion traces to a TR criterion/critical aspect and every Critical Aspect is in ≥1 LO; `RetrieverProtocol` + `FewShotRetriever`, env-activated Pinecone stub. *Accept:* assert tests pass and fail on a broken fixture. *Deps:* T9.
- **T11a Inngest spike `S`.** Install the CLI, run `inngest dev -u http://localhost:8000/api/inngest`, serve one trivial function, see it in the dev UI (port 8288). *Accept:* function runs; `INNGEST_DEV=1` documented. *Deps:* T1a. **Before any graph code.**
- **T11b Graph to interrupt `M`.** `PipelineState`/`LOState`/`TopicRow`; nodes parse_tr, parse_cbc, parse_session_plan, align_sources; `interrupt_before` + checkpointer persisted to `jobs.checkpoint`; `cblm/job.requested` with `retries=0`, concurrency 1; per-node `job_events`; `POST /projects/{id}/parse`. *Accept:* a run stops at `awaiting_review`. *Deps:* T9, T10, T11a.
- **T11c Resume, idempotency, failure `M`.** `POST /jobs/{id}/resume {uc_id, lo_ids}` guarded on `awaiting_review`; `cblm/job.resumed`; crash sets `jobs.status = failed` with the verbatim error. *Accept:* resume continues once, a double resume is a no-op; raising on purpose yields `failed`. *Deps:* T11b.
- **T12 CBLM drafter `M`.** Loops the selected LOs' Session Plan topics only; `HOUSE_RULES` + `STYLE_SPEC` prompts; **pacing decided here** (sequential vs semaphore) from T4's rate-limit notes; token/call log. *Accept:* sections cover exactly the selected topic numbers. *Open:* Information Sheet per topic vs per LO (`CBC_DOMAIN_RULES` §5 vs `PRD` §4). *Deps:* T11c, T4.
- **T13a House rules `S`.** Deterministic `apply_house_rules` including the AI-use disclosure. *Accept:* unit tests per rule. *Deps:* T12.
- **T13b Validator, retry, report data `M`.** Numbering, traceability, Style Spec §8 checks; bounded retry (max 2) back to the failing drafter; partial success continues (`failed_after_retries`); `DEMO_FORCE_RETRY` flag (D7); **persist per-section cited criteria and per-check results** so `ReportOut` can be filled (D6). *Accept:* a deliberately broken draft is caught and retried; the cap holds; the trail is in `job_events`. *Deps:* T13a.

**Checkpoint 2: Graph runs**
- [ ] Parse → `awaiting_review` → resume → validated sections, retry visible in `job_events`.
- [ ] Review the centerpiece demo with you.

### Phase 4: Export, report, read API (slice S4)

- **T14 Templatize CBLM `.docx` `M`.** From the sanitized CBLM sample (T0): strip content, add docxtpl tags, keep styles/headers/footers/tables; resolve one combined template vs one per section type. *Accept:* fixed context renders with fidelity. *Deps:* T0 (can start in parallel with T6 to T8). Template lands in `backend/app/templates/`.
- **T15 Render and download `M`.** `docxtpl` render, store, `GET /documents/{id}/download`. *Accept:* the `.docx` matches the template and carries the disclosure. *Deps:* T13b, T14.
- **T16 `ReportOut` and report endpoint `S`.** `GET /jobs/{id}/report` returns `{criteria[{lo_id, ac, tr_ref, covered}], critical_aspects[], checks[{name, passed, lo_id}], retries}` as a Pydantic model; shows both pass and fail. *Deps:* T13b.
- **T17 Jobs and documents read API `S`.** `GET /jobs/{id}` (`status`, `events`, `error?`), `GET /projects/{id}/documents` (`doc_type`, `lo_id`, `status`, `download_url`). *Accept:* status answers quickly while a TR is being parsed. *Deps:* T11c, T15.

**Checkpoint 3: M6, minimum submittable**
- [ ] One competency runs end to end through `/docs`: upload → parse → review → resume → validate/retry → export → report → download.
- [ ] Stop here if everything after this slips; this is a complete submission.

### Phase 5: Nuxt chat UI (slice S5)

Design reference: `chat-ui-mockup/index.html` (structure, not exact look). Build order follows the
mockup spec: Activity, review card, downloads, Report.

- **T18a Scaffold, proxy, upload thread `M`.** Nuxt app in `web/`; Nuxt UI chat components from the template (verify which in this task); Nitro proxy to FastAPI (`API_BASE_URL`); install/verify Node; project open/create; three-file upload with guard errors shown. *Accept:* `npm run build` passes and the upload thread creates a project and three sources. *Deps:* T2, T5.
- **T18b Parse progress and Activity panel `M`.** `POST /projects/{id}/parse`, poll `GET /jobs/{id}` every 2 s; progress card with the loading animation; Activity panel shows the latest event per `(node_name, lo_id)`. *Accept:* parsing → `awaiting_review` shown from real events. *Deps:* T11b, T17, T18a.
- **T18c Review card and resume `M`.** Alignment table with unmatched rows, LO checkboxes, Generate → `POST /jobs/{id}/resume`. *Accept:* selection posts the right payload; a second click is harmless. *Deps:* T9, T11c, T18b.
- **T18d Drafting, done, failed; Documents and Report `M`.** Progress and retry note; outcome banner derived from the documents list (not `jobs.status` alone); Documents list with downloads; Report panel from `ReportOut`; failed state shows the verbatim error. *Accept:* the 5-minute demo path runs without `/docs`. *Deps:* T15, T16, T17, T18c.

**Checkpoint 4: Demo path in the UI**
- [ ] Upload the three sanitized files → parse → review and pick LOs → retry visible in Activity → Report → download `.docx`.
- [ ] `npm run lint && npm run build` pass.

### Phase 6: Runnable by a stranger, submit (slice S6)

- **T19 Seed and README `M`.** Seed script loading the sanitized fixtures; README with exact steps on a clean machine (`uv sync`, env, migrate, `inngest dev`, API, `web/` with Node), concept → code table, the 5-minute demo path, 10x number, Future ideas. *Accept:* someone who has not seen the repo runs it from the README alone. *Deps:* T18d, T2.
- **T20 Overview doc and demo GIF `S`.** `My 10x Solution - Joshua Klyne Pudadera.md` at repo root (1 to 2 pages: problem, who has it, 10x claim with a measured number, concepts, non-goal, run steps); ~2-minute GIF linked in the README. *Deps:* T19.
- **T21 Walkthrough and submit `S`.** Tick every brief requirement; secret scan; **institutional-file scan** (`git log --all --stat -- private '*.docx'` shows only sanitized files); link check; reproduce the `job_events` trace; push; submit. *Deps:* T20.

**Checkpoint 5: Submitted**

### Stretch (only after Checkpoint 4; cut first)

- **T22 Canvas read-only preview `M`.** Needs a new `GET /documents/{id}/content` (the mockup's contract gap 3). *Deps:* CP4.
- **T23 Run-history sidebar `S`.** Needs `GET /projects/{id}/jobs` (gap 1). *Deps:* CP4.

---

## 6. Mockup contract gaps: how each is handled

| Gap (`DESIGN_SPEC` §7) | Handling |
|---|---|
| 1 Listing runs | Stretch T23. Core UI shows the current project's latest run. |
| 2 Report shape | Settled: `ReportOut` in T16 (D6). |
| 3 Section content | Stretch T22. |
| 4 Previews during a run | Not needed; Canvas is stretch. Progress counts validated LOs. |
| 5 Second LO set | Out of scope. A new run restarts at parse. |
| 6 Information Sheet count | Decide in T12 (`PRD` §4 per LO vs `CBC_DOMAIN_RULES` §5 per topic). |
| 7 Fixing a bad match | Out of scope. Replace the source file and re-run. |
| 8 Tenancy | Out of scope (no auth by design). Mockup "later features" stay mock-only. |

## 7. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Free-tier model <9/10 on extraction | High | T4 gate runs before any graph work; fallback is a stronger drafter model or leaning on the retry edge |
| Validator cannot fill `criteria[].covered` | High | D6 makes T13b persist cited criteria; check in T13b, not T16 |
| Sanitized `.docx` leaks institution data via metadata | High | T0 grep check; T21 history scan |
| Nuxt work crowds out submission | Med | D4 fallback to `/docs`; CP3 is submittable; T22/T23 are stretch |
| Inngest unfamiliar | Med | T11a spike before graph code; `retries=0`; failure handler proven in T11c |
| Node toolchain missing or different on a stranger's machine | Med | T18a verifies Node; README lists exact versions |
| Docs drift reappears | Med | T1a rewrites docs first; checklist updated per task |
| Scope creep | Med | 5-feature table; stretch tasks isolated |

## 8. Open items

1. Which Nuxt UI chat components does the template use, and are they usable standalone? (T18a)
2. One combined CBLM template vs one per section type (T14, `CBC_DOMAIN_RULES` §7).
3. Information Sheet per topic or per LO (T12).
4. Which free-tier model and pacing strategy (T4 → T12).
5. Your 10x baseline: minutes to hand-write one LO's CBLM. Time one LO once; T20 needs the number.

---

## 9. Linear hand-off (`/recipe-decompose` format)

**Nothing has been published to Linear.** This section is only the task list in the shape
`linear-prism:task-decomposer-linear` returns (`[shared_prerequisite]` / `[value_unit]`, goal,
services, design docs, dependencies). You mentioned a project-manager agent tailored to Linear:
feed it this section or the whole file; the task bodies above carry acceptance and verification.

Services: `backend`, `web`, `docs`, `db`.

```
T0   [shared_prerequisite]: Fixture hygiene
     Goal: sanitized CBC/CBLM fixtures committed; institutional originals ignored
     Services: docs · Design Docs: PLAN §1 · Depends on: (none)
T1a  [shared_prerequisite]: Clean tree and docs truth
     Goal: docs describe the three-upload, Inngest, Nuxt scope; tree committed deliberately
     Services: docs · Design Docs: PLAN, SYSTEM_DESIGN · Depends on: (none)
T1b  [shared_prerequisite]: Schema truth and tr_cache
     Goal: live DB matches models; migration 0003 applied
     Services: db, backend · Design Docs: SYSTEM_DESIGN §3 · Depends on: T1a
T2   [value_unit]: Projects API
     Goal: create and list projects against the real model
     Services: backend · Depends on: T1b
T3   [shared_prerequisite]: Hand-label ground truth · Services: backend · Depends on: (none)
T4   [shared_prerequisite]: Extraction contract and 10x smoke run (gate)
     Services: backend, docs · Depends on: T3
T5   [value_unit]: Uploads and guards · Services: backend · Depends on: T0, T1b, T2
T6   [value_unit]: TR parser with Postgres cache · Services: backend, db · Depends on: T4, T5, T1b
T7   [value_unit]: CBC parser · Services: backend · Depends on: T0, T5
T8   [value_unit]: Session Plan parser · Services: backend · Depends on: T5
T9   [value_unit]: align_sources and structure endpoint · Services: backend · Depends on: T6, T7, T8
T10  [shared_prerequisite]: Grounding asserts and retriever seam · Services: backend · Depends on: T9
T11a [shared_prerequisite]: Inngest spike · Services: backend · Depends on: T1a
T11b [value_unit]: Graph to interrupt · Services: backend · Depends on: T9, T10, T11a
T11c [value_unit]: Resume, idempotency, failure handling · Services: backend · Depends on: T11b
T12  [value_unit]: CBLM drafter · Services: backend · Depends on: T11c, T4
T13a [value_unit]: House rules · Services: backend · Depends on: T12
T13b [value_unit]: Validator, bounded retry, report data, DEMO_FORCE_RETRY
     Services: backend · Depends on: T13a
T14  [shared_prerequisite]: Templatize CBLM .docx · Services: backend · Depends on: T0
T15  [value_unit]: Render and download · Services: backend · Depends on: T13b, T14
T16  [value_unit]: ReportOut and report endpoint · Services: backend · Depends on: T13b
T17  [shared_prerequisite]: Jobs and documents read API · Services: backend · Depends on: T11c, T15
T18a [value_unit]: Nuxt scaffold, proxy, upload thread · Services: web · Depends on: T2, T5
T18b [value_unit]: Parse progress and Activity panel · Services: web · Depends on: T11b, T17, T18a
T18c [value_unit]: Review card and resume · Services: web · Depends on: T9, T11c, T18b
T18d [value_unit]: Drafting/done/failed, Documents, Report · Services: web · Depends on: T15, T16, T17, T18c
T19  [value_unit]: Seed and README · Services: docs · Depends on: T18d, T2
T20  [value_unit]: Overview doc and demo GIF · Services: docs · Depends on: T19
T21  [value_unit]: Walkthrough and submit · Services: docs · Depends on: T20
T22  [value_unit, stretch]: Canvas read-only preview · Services: backend, web · Depends on: T18d
T23  [value_unit, stretch]: Run-history sidebar · Services: backend, web · Depends on: T18d
```

Coverage: every feature F1 to F5 and rubric concept above maps to at least one task; T22/T23 cover the
two mockup panels deliberately left out of the core.
