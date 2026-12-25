# CBLMate: Build Checklist

*AI-powered CBLM drafting for TESDA trainers.*

Backend first. UI last.

**Rewritten 2026-12-23** from `chat-ui-mockup/PREPLAN.md`, which holds the task detail
(acceptance, verification, files, sizes). This file is the live tracker: tick items here as
they land. Task IDs (`T0` to `T23`) match the pre-plan and the capstone roadmap.

Product model: **TR (`.pdf`) + Enhanced CBC (`.docx`) + trainer's Session Plan (`.pdf`), all
three required inputs**; CBLM is the only generated output. Neither the CBC nor the Session
Plan is generated; both are parsed. Grounding is a traceability chain, not exemplar RAG.
Runtime: FastAPI + Inngest + LangGraph + Supabase. UI: a **Nuxt app in `web/`** using Nuxt UI
chat components. See `CBC_DOMAIN_RULES.md` for domain rules
and `docs/plan/PLAN.md` §1 for scope.

**Scope guard: five core features.** F1 upload/parse/align · F2 pipeline + human review ·
F3 drafter + validator + retry · F4 export + report · F5 runtime glue + UI. Anything else goes
to README "Future ideas". T22/T23 are stretch and are cut first.

**Fallback:** if the UI slips, FastAPI `/docs` is the demo surface. Checkpoint 3 is a complete,
submittable artifact without any UI.

---

## 0. Foundation: done

- [x] Python environment and locked dependencies.
- [x] FastAPI app skeleton.
- [x] Config loading for environment variables.
- [x] Formatting, linting and test commands.
- [x] `/health` endpoint.
- [x] `/docs` available.

## 1. Data model

Done:

- [x] `projects`, `source_uploads`, `parsed_structures`, `jobs` (with `checkpoint`),
      `job_events`, `generated_documents` (with `content jsonb`), `corpus_chunks`.
- [x] Initial migration `0001`, hand-written and applied to Supabase through the Session-mode
      pooler URI (the direct `db.*.supabase.co` host is IPv6-only).
- [x] Migration `0002_cblm_only`: dropped `jobs.kind` and the `session_plans` table.

Open:

- [ ] **T1b. Schema truth.** Compare the live DB with the models: `source_uploads.role`
      accepts `session_plan`; `generated_documents.lo_id` NOT NULL; no `session_plan` /
      `cbc_module` left in `doc_type` or `corpus_chunks.section_type`.
      *Comparison done 2026-12-24 (read-only), not yet fixed:* `generated_documents.lo_id` is
      still **nullable** in the live DB; no CHECK constraints on role/status/doc_type/section_type;
      id columns have no DB default. These are the drift fixes for `0003`.
- [ ] **T1b.** New migration `0003`: `tr_cache` (file SHA-256 → structure JSON), `generated_documents.sheet_number`, `jobs.selected_uc_id` and `selected_lo_ids`, the three `jobs.*_upload_id` columns, `parsed_structures.job_id`, nullable `generated_documents.content` and `storage_path`, plus any drift
      fixes. Do not edit `0001`/`0002`. Run on the throwaway Supabase project before the real one.
- [ ] **T1b.** `TrCache` model exported from `models/__init__.py`; pytest still collects.

## 1a. Truth and hygiene (do first)

- [ ] **T0. Fixture hygiene.** `private/` gitignored and holding the real CBC and CBLM `.docx`.
      *Checked 2026-12-24:* `.gitignore` has no `private/` entry and no `private/` folder exists yet.
- [ ] **T0.** *(Checked 2026-12-24: `fixtures/sanitized/` does not exist yet.)* Sanitized CBC and CBLM sample in `fixtures/sanitized/` (names, institution, logos,
      headers/footers, comments, tracked changes and document properties removed).
- [ ] **T0.** Grep of the unzipped XML finds no institution or person names; you opened both in Word.
- [ ] **T1a. Clean tree and docs truth.** Working tree committed as logical commits;
      `.idea/` unstaged and ignored; `stash@{0}` inspected.
      *Checked 2026-12-24:* `.idea/` is ignored. Still open: the local tree has untracked files
      and a modified `backend/alembic/versions/0001_initial.py` (an applied migration: revert,
      don't commit), and `stash@{0}` is still there.
- [x] **T1a.** `docs/plan/PLAN.md` carries the three-upload / parsed-Session-Plan /
      interrupt-after-align text from `HEAD:docs/plans/PLAN.md` plus Inngest, `tr_cache`,
      tagline and the Nuxt reversal.
- [x] **T1a.** UI references say Nuxt and stale paths are fixed in `CLAUDE.md`, `SYSTEM_DESIGN.md` §2,
      `ARCHITECTURE.md`, `DESIGN.md`, `chat-ui-mockup/DESIGN_SPEC.md`. The `grep` in the
      pre-plan T1a shows only intentional history notes. (Verified 2026-12-24; the last
      Redis/RQ/Gradio leftovers in `SYSTEM_DESIGN_GUIDE.md` were fixed with the stack update.)

## 1b. Project API

*(`GET /projects` is still a hardcoded stub.)*

- [ ] **T2.** Real `GET /projects` via `get_db` and the `Project` model, with
      `ProjectCreate`/`ProjectOut` in `backend/app/schemas/project.py`.
- [ ] **T2.** `POST /projects {title, qualification_code?} → {id}`.
- [ ] **T2.** `backend/tests/test_projects.py` (create + list round-trip). Confirm
      `DATABASE_URL` first: `db/session.py` builds the engine at import time.
- [ ] No CORS middleware: Nuxt proxies server-side. The `api-contract-sync` agent is dropped;
      `ReportOut` and typed Nuxt calls cover contract drift.

## 2. M0 smoke test (gate before any graph code)

- [x] **T3.** Hand-label one competency as ground truth (TR Elements → performance criteria).
      Done: `fixtures/m0_ground_truth.json` ("Work in Team Environment", unit `500311106`), on `main`.
- [ ] **T4.** Nested Pydantic contract and a throwaway 10× script against the chosen model.
- [ ] **T4.** `LLM_BASE_URL` added to `core/config.py` and `.env.example` beside `LLM_API_KEY`/`LLM_MODEL`, so any OpenAI-compatible endpoint is set by env vars alone (`PLAN.md` §1 LLM row, 2026-12-24).
- [ ] **T4.** Gate on **criteria attaching to the correct LO**, not just schema validity.
- [ ] **T4.** Record rate-limit behaviour in `docs/m0-smoke-test.md`; it drives pacing in T12.
- [ ] **T4.** Decision written down: ≥9/10 proceed, else stronger drafter model or lean on the retry edge.

## 3. Parsers (F1)

- [ ] **T5.** `POST /projects/{id}/sources` for `tr | cbc | session_plan`, storing the file and
      its SHA-256.
- [ ] **T5.** Guards: TR text layer present; CBC is `.docx`; Session Plan is a PDF with a
      recognizable Learning Content column. Error text from `SYSTEM_DESIGN.md` §4.
- [ ] **T5.** 3 accept + 3 reject tests.
- [ ] **T6.** TR: `pdfplumber.extract_tables()` → whitespace repair → LLM structuring →
      Pydantic, parsed in full.
- [ ] **T6.** `tr_cache` lookup by file hash; a repeat parse makes zero LLM calls (tested).
- [ ] **T7.** CBC with `python-docx`, deterministic, tested on the sanitized fixture.
- [ ] **T8.** Session Plan with `pdfplumber.extract_tables()` into `TopicRow`, no LLM; numbering
      normalized to `1.1-1`; verified against `reference/SAMPLE-session-plan.pdf`.
- [ ] **T9.** `align_sources`: TR Element ↔ CBC LO ↔ Session Plan heading; unmatched surfaced,
      never guessed; `parsed_structures` persisted.
- [ ] **T9.** `GET /projects/{id}/structure` returns UCs → LOs → topics plus `unmatched`.

**Checkpoint 1: Parsing works**
- [ ] T0 to T9 green, M0 note committed, ruff clean.
- [ ] Three sanitized files uploaded through `/docs` and the structure read back.
- [ ] Reviewed with you before the pipeline starts.

## 4. Grounding

- [ ] **T10.** Assert every CBC assessment criterion traces to a TR performance criterion or
      critical aspect (passes, and fails on a broken fixture).
- [ ] **T10.** Assert every Critical Aspect is assigned to ≥1 LO.
- [ ] **T10.** `RetrieverProtocol` + `FewShotRetriever` (MVP default).
- [ ] **T10.** `PineconeRetriever` as an env-var-activated stub, insurance only.

## 5. LangGraph + Inngest pipeline (F2, F3)

- [ ] **T11a. Inngest spike.** Install the CLI; run `inngest dev -u http://localhost:8000/api/inngest`;
      start the API with `INNGEST_DEV=1`; serve one trivial function and see it in the dev UI
      (port 8288). **Before any graph code.**
- [ ] **T11b.** `PipelineState`, `LOState`, `TopicRow` (topics come from `parse_session_plan`;
      no `session_plan` fields).
- [ ] **T11b.** Nodes for the three parsers and `align_sources`; `interrupt_before` +
      checkpointer right after align; checkpoint persisted to `jobs.checkpoint`.
- [ ] **T11b.** `cblm/job.requested` function, `retries=0`, concurrency 1; `POST /projects/{id}/parse`.
- [ ] **T11b.** Per-node `job_events` writes.
- [ ] **T11c.** `POST /jobs/{id}/resume {uc_id, lo_ids}`, valid only while `awaiting_review`;
      a double resume is a no-op. `cblm/job.resumed` function.
- [ ] **T11c.** A crashed run sets `jobs.status = failed` with the verbatim error. Prove it by
      raising on purpose.
- [ ] **T12.** `HOUSE_RULES` and `STYLE_SPEC` prompt constants (STYLE_SPEC is drafter-only).
- [ ] **T12.** CBLM drafter loops the **selected** LOs' Session Plan topics only.
- [ ] **T12.** **Pace LLM calls** (sequential vs semaphore) using T4's rate-limit notes. A topology
      decision, not a tuning knob. Record token/call log.
- [ ] **T12.** Decide Information Sheet per topic vs per LO (`CBC_DOMAIN_RULES.md` §5 vs `PRD.md` §4).
- [ ] **T13a.** `apply_house_rules`, including the AI-use disclosure.
- [ ] **T13b.** Validator: numbering integrity, traceability, Style Spec §8.
- [ ] **T13b.** Bounded retry (max 2) back to the failing drafter; exhausted retries mark the
      document `failed_after_retries` and the run continues (partial success).
- [ ] **T13b.** Persist per-section cited criteria and per-check results so the report can be
      filled.
- [ ] **T13b.** `DEMO_FORCE_RETRY` env flag makes one section fail validation once. Test hook only.

**Checkpoint 2: Graph runs**
- [ ] Parse → `awaiting_review` → resume → validated sections, retry visible in `job_events`.
- [ ] Centerpiece demo reviewed with you.

## 6. Export and report (F4)

- [ ] **T14.** Templatize the CBLM `.docx` from the **sanitized** sample: strip content, add
      docxtpl tags, keep styles, headers, footers and tables. Decide one combined template vs one
      per section type (`CBC_DOMAIN_RULES.md` §7). Template lives in `backend/app/templates/`.
      *(Startable now, in parallel with T6 to T8.)*
- [ ] **T15.** Render with `docxtpl`; store the file; `GET /documents/{id}/download`.
- [ ] **T15.** Rendered `.docx` matches the template and carries the AI-assistance disclosure.
- [ ] **T16.** `ReportOut` Pydantic model and `GET /jobs/{id}/report`:
      `{criteria[{lo_id, ac, tr_ref, covered}], critical_aspects[], checks[{name, passed, lo_id}], retries}`.
      Additive changes only. Pass and fail cases both shown.
- [ ] **T17.** `GET /jobs/{id}` → `{status, events, error?}`; `GET /projects/{id}/documents` →
      `[{doc_type, lo_id, status, download_url}]`.
- [ ] **T17.** Status still answers quickly while a TR is being parsed.

**Checkpoint 3: M6, minimum submittable artifact**
- [ ] One competency runs end to end through `/docs`: upload → parse → review → resume →
      validate/retry → export → report → download.

## 7. Nuxt chat UI (F5): `web/`

Design reference: `chat-ui-mockup/` (structure, not the exact look). Core panels: chat thread
with review card, Activity, Report, Documents. The old Next.js `frontend/` was removed 2026-12-24 (see git history).

- [ ] **T18a.** Nuxt app in `web/` with Nuxt UI chat components from the template (verify which
      ones are usable standalone); skip streaming, auth and database parts.
- [ ] **T18a.** Nitro proxy to FastAPI via `API_BASE_URL`; Node verified/installed; project
      open/create; three-file upload thread showing guard errors.
- [ ] **T18b.** Start parse; poll `GET /jobs/{id}` every 2 s; progress card with loading
      animation; Activity panel shows the latest event per `(node_name, lo_id)`.
- [ ] **T18c.** Review card: alignment table with unmatched rows, LO checkboxes, Generate →
      `POST /jobs/{id}/resume`; a second click is harmless.
- [ ] **T18d.** Drafting progress and retry note; outcome banner derived from the documents
      list, not `jobs.status` alone; Documents list with downloads; Report panel from
      `ReportOut`; failed state shows the verbatim error.
- [ ] `npm run lint && npm run build` pass in `web/`.

**Checkpoint 4: Demo path in the UI**
- [ ] Three sanitized files → parse → review and pick LOs → retry visible in Activity → Report →
      download `.docx`, without touching `/docs`.

**Stretch (only after Checkpoint 4, cut first)**
- [ ] **T22.** Canvas read-only preview; needs a new `GET /documents/{id}/content`.
      Library chosen 2026-12-24: `docx-preview` (preview only, no editing; `PLAN.md` §1
      Output preview row). Still stretch: build after T18, cut first.
- [ ] **T23.** Run-history sidebar; needs a new `GET /projects/{id}/jobs`.

## 8. Packaging and submission

- [ ] **T19.** Seed script loading the sanitized fixtures.
- [ ] **T19.** `README.md`: problem one-liner, exact run steps on a clean machine (`uv sync`, env,
      migrate, `inngest dev`, API, `web/`), concept → code table, 5-minute demo path, 10x number,
      Future ideas. A stranger runs it from the README alone.
- [ ] **T20.** `My 10x Solution - Joshua Klyne Pudadera.md` at the repo root (1 to 2 pages) and a
      ~2-minute demo GIF linked from the README. Needs your timed hand-written-LO baseline.
- [ ] **T21.** Tick every brief requirement; secret scan; **institutional-file scan**
      (`git log --all --stat -- private '*.docx'` shows only sanitized files); link check;
      reproduce the `job_events` trace; push; submit.

**Checkpoint 5: Submitted**

## 9. Done criteria

- [ ] One competency runs end to end, including the review pause and resume.
- [ ] CBLM output matches the **parsed** Session Plan's topic numbering exactly: no invented,
      skipped or renumbered topics.
- [ ] The job trace is visible in `job_events`.
- [ ] Partial failures are represented honestly.
- [ ] The export matches the TESDA template.
- [ ] Generated documents carry the AI-assistance disclosure.
- [ ] The UI can start a job, review the TR↔CBC↔Session-Plan alignment, resume, and download output.
- [ ] No institutional file is in the repo or its history.
- [ ] Rubric check: ≥5 of {API, database, background jobs, LLM integration, caching, reporting}
      implemented and demoable (`docs/plan/PLAN.md` §1).

## Next three moves

1. **T0 and T1a** in parallel: fixtures and a clean tree with honest docs.
2. **T3 → T4**: the M0 smoke test, before any graph code.
3. **T1b → T2 → T5**: schema truth, projects API, uploads. Start **T14** (templatize) alongside
   the parsers; it needs no pipeline code.
