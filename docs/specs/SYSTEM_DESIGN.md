# tesda-cbc-agent: System Design

Companion to `PLAN.md` (scope, decisions, milestones). This document covers the
technical architecture: data model, API contracts, error handling, and what changes as
the system grows. Where `PLAN.md` made a product/scope call, this document treats it as
fixed input. Where a decision below is an implementation detail not covered by the
planning interviews, it's marked **(assumption)**. Flag it if you'd choose differently.

**What exists today:** the FastAPI skeleton, `/health`, a stub `GET /projects`, the data model
and migrations `0001` and `0002`. Everything else here (parsers, graph nodes, Inngest
functions, the Nuxt app) is planned. Terms: TESDA is the Technical Education and Skills
Development Authority; TR is Training Regulation; CBC is Competency-Based Curriculum; CBLM is
Competency-Based Learning Material.

## The trainer's journey

1. **Upload** the TR, CBC and Session Plan. A wrong file type is rejected on upload.
2. **Parse** all three. A source that can't be parsed stops the run; the trainer replaces
   the file and parses again.
3. **Review and pause.** `align_sources` matches them and the trainer picks one Unit of
   Competency and its Learning Outcomes. A mismatch warns but doesn't stop: an unmatched LO
   can't be picked, the matched ones go ahead. A wrong match is fixed by replacing a source.
4. **Generate:** draft, house rules, validate. A sheet still failing after two retries is
   named as a gap and the rest still ships.
5. **Deliver:** the trainer downloads the `.docx` and the traceability report, and finishes
   any edits in Word.

---

## 1. Requirements

### Functional
**Revised 2026-08-18, then twice more on 2026-08-22.** See `CBC_DOMAIN_RULES.md` and
`PLAN.md` §1.

- Accept **three required uploads**: a TR PDF, an Enhanced CBC `.docx`, and a trainer's
  Session Plan (PDF), scoped to one competency (~4 to 5 LOs) for MVP.
- Parse the TR **in full** (grounding authority), the CBC (per-LO structure), and the
  Session Plan (per-LO topic numbering), then join TR *Element* ↔ CBC *Learning Outcome*
  ↔ Session Plan LO heading.
- Present the parsed structure so the trainer can **review the TR↔CBC↔Session-Plan
  alignment and select a Unit of Competency and its Learning Outcomes** before generation
  begins.
- Generate **CBLM sheets only**: for each topic, the sheets the Session Plan lists
  (Information, Task, Operation or Job Sheet, Self-Check, Answer Key). Every Task, Operation
  and Job Sheet includes its Performance Criteria Checklist (`CBC_DOMAIN_RULES.md`). This is the system's only
  generated output. Neither the CBC Module nor the Session Plan is generated; both are
  required, parsed inputs.
- **Pause once, right after `align_sources`** (a genuine LangGraph interrupt, not a plain
  job boundary, see §2), for the trainer to review the alignment and pick UC + LO(s),
  then generate CBLM using the topic numbering read directly from the parsed Session Plan.
- Ground generated content by traceability (topic → CBC criterion → TR criterion), not by
  exemplar retrieval.
- Validate generated content structurally; retry the specific failing draft (bounded)
  before giving up on that section.
- Export everything to `.docx` matching real TESDA templates.
- Surface job progress to the client; provide downloadable output on completion.
- Persist multiple document-sets ("projects") even though MVP is single-user.

### Non-functional
- **Cost:** low LLM spend. The LLM is a paid OpenAI-compatible API, so every call costs
  money; Supabase is the only free-tier service. No embeddings in the MVP.
- **Reliability:** the agent graph must not silently produce malformed output, and a
  single bad LO/section must not sink the entire run (partial success, not all-or-nothing).
- **Observability:** every node transition is inspectable, mid-run. This is also the
  capstone's evidence that the "agent workflow" is real orchestration, not a black box.
- **Latency:** not real-time. A full competency run (~60 LLM calls, see §6) completing in
  low single-digit minutes is acceptable; this is a background job, not a request.
- **Availability:** none required beyond local dev. There is one user and one machine.

### Constraints
- Solo build, no fixed deadline (see `PLAN.md` §"Deadline" for why that's treated as a risk).
- Stack fixed by `PLAN.md`: FastAPI + LangGraph + Inngest + Supabase (Postgres +
  Storage) + Nuxt UI (minimal UI, separate process) + an OpenAI-compatible LLM API
  (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`). **Pinecone/embeddings cut
  from MVP**. Retrieval sits behind `RetrieverProtocol` with a few-shot default.

---

## 2. High-level design

```
┌────────────┐  upload TR (.pdf) + CBC (.docx) + Session Plan (.pdf)  ┌──────────────┐
│    Nuxt    │ ─────────────────────────────────────────────────────▶│   FastAPI    │
│ (minimal   │                                                        │  (sole API   │
│  UI, own   │ ◀───────────────────────────────────────────────────  │   surface)   │
│  process)  │   status / review / download                          └──────┬───────┘
└────────────┘                                                               │
       ▲                                                                     │ event
       │  awaiting_review                                                    ▼
       │  ──────────────▶ trainer reviews the                       ┌──────────────┐
       │       TR↔CBC↔Session-Plan alignment,                       │   Inngest    │
       │       picks UC + LO(s), resumes                            └──────┬───────┘
       │                                                                    │ invoke
       │                                                                    ▼
       │                                                             ┌───────────────┐     ┌────────────────┐
       └──────────────────────────────────────────────────────────  │  Inngest fn   │────▶│ OpenAI-compat. │
                                                                     │ runs LangGraph│     │ LLM API        │
                                                                     └───────┬───────┘     └────────────────┘
                                                                             │
                                                                             ▼
                                                                     ┌──────────────┐
                                                                     │  Supabase    │
                                                                     │  Postgres +  │
                                                                     │  Storage     │
                                                                     └──────────────┘
```

**One job, one interrupt.** A single job runs the whole graph. It parses (all three
sources), align, **[interrupt]**, `draft_cblm`, house rules, validate, export. There is no
`parse`/`generate` job-kind split: `POST /projects/{id}/parse` starts the only job, and
`POST /jobs/{id}/resume` continues that **same** graph run from its checkpoint rather than
starting a new one. The job pauses at the interrupt (checkpoint persisted to
`jobs.checkpoint`); only the Inngest run ends there. No run is held open waiting on a human.

**What Inngest does here (since 2026-12-22).** "Job" means the `jobs`
row, which spans the pause. One job is two Inngest runs:

| Event | Sent by | The function |
|---|---|---|
| `cblm/job.requested` `{ job_id }` | `POST /projects/{id}/parse` | runs the graph to the interrupt, saves the checkpoint, returns |
| `cblm/job.resumed` `{ job_id }` | `POST /jobs/{id}/resume`, after it saves `uc_id` and `lo_ids` | loads the checkpoint and runs the graph to the end |

- **Events carry only `job_id`.** Events are capped at 256 KiB, and Postgres is the source
  of truth.
- **`retries=0` on both functions.** Inngest retries four times by default, which would
  break §5's rule against re-running a whole job.
- **The graph runs whole, not one Inngest step per node.** Inngest would otherwise duplicate
  the retry edge and checkpointing that LangGraph exists to show.
- **The pause is not `step.wait_for_event`.** That call only sees events sent after it
  starts listening, and it would move the interrupt out of LangGraph.
- **A failure handler must set `jobs.status = failed`.** Otherwise a crashed run leaves
  the UI polling forever.
- **Concurrency is limited to 1.** Two jobs running at once would share one LLM rate limit.

**No vector store.** Retrieval will sit behind `RetrieverProtocol`; the MVP implementation is a
few-shot lookup, with a Pinecone adapter kept as a fallback. Planned, not built yet. See
`PLAN.md` §1.

### Data flow
1. Client uploads **all three** sources → `POST /projects/{id}/sources` (×3,
   `role=tr｜cbc｜session_plan`) → FastAPI streams each to Supabase Storage, creates a
   `source_uploads` row, and *synchronously* validates (TR: text layer present? CBC:
   really `.docx`? Session Plan: really a PDF with the expected table columns?).
2. `POST /projects/{id}/parse` → the **only** job-start endpoint → parses all three,
   joins TR *Element* ↔ CBC *Learning Outcome* ↔ Session Plan LO heading, writes
   `parsed_structures` (with any `unmatched` pairs; how the join decides a match is **not yet
   decided**), then **hits the interrupt**: persists
   the checkpoint, sets `status = awaiting_review`, and exits.
3. Client reads `GET /projects/{id}/structure` and the trainer reviews the alignment and
   picks a Unit of Competency and Learning Outcomes.
4. `POST /jobs/{id}/resume` with `{ uc_id, lo_ids }` → resumes the **same** job from its
   checkpoint → `draft_cblm` reads topic numbering straight from the parsed Session Plan
   for the selected LO(s) → house rules → validate/retry → export.
5. Client polls `GET /jobs/{job_id}`; on `done`, fetches `GET /projects/{id}/documents`
   for signed download URLs.

The proposed `POST /chat` is the only client-facing route that calls the LLM. All CBLM work
happens inside Inngest functions running the LangGraph graph. They share the FastAPI process, so blocking work must stay off the
event loop to keep status polling responsive (`ARCHITECTURE.md` §1). **(assumption)** One
process for MVP; see §6 for scaling this.

---

## 3. Data model (Postgres, via Supabase)

```sql
projects (
  id            uuid primary key,
  title         text not null,          -- e.g. "BPP NC II, Prepare Bakery Products"
  qualification_code text,
  created_at    timestamptz default now()
)

source_uploads (                        -- was tr_uploads; three required sources now
  id            uuid primary key,
  project_id    uuid references projects(id),
  role          text not null,           -- 'tr' | 'cbc' | 'session_plan' | 'reference'
  mime_type     text not null,           -- TR = application/pdf, CBC = .docx,
                                          -- Session Plan = application/pdf (assumed,
                                          -- confirm at M1, see PLAN.md §1 Input row)
  storage_path  text not null,
  created_at    timestamptz default now()
)

parsed_structures (                      -- cache + the source of the UC/LO dropdown
  id            uuid primary key,
  project_id    uuid references projects(id),
  job_id        uuid references jobs(id), -- the parse this came from. Not migrated yet (0003)
  structure     jsonb not null,          -- Pydantic-validated: UCs -> LOs -> criteria
                                           -- -> topics (number, content, subtopics),
                                           -- with TR Element <-> CBC LO <-> Session Plan
                                           -- heading join results
  unmatched     jsonb,                   -- join failures, surfaced to the human
  created_at    timestamptz default now()
)

-- session_plans table REMOVED 2026-08-22. Session Plan is a parsed, required upload,
-- not an editable artifact this system produces or the trainer edits in-app. Its
-- per-LO topic list lives directly in parsed_structures.structure. There is nothing
-- left for a separate table to track (no approved_at: nothing here to approve, only to
-- read).

corpus_chunks (                          -- RAG INSURANCE ONLY, unused by default.
                                          -- Retrieval is behind RetrieverProtocol; the
                                          -- MVP's planned FewShotRetriever needs no vector DB.
                                          -- See PLAN.md "Vector store / RAG" row.
  id            uuid primary key,
  section_type  text not null,           -- 'info_sheet' | 'task_sheet' | 'self_check'
                                          -- | 'answer_key'
  content       text not null,
  vector_id     text unique,             -- null unless a vector backend is enabled
  source_doc    text,                    -- provenance, for corpus auditing
  created_at    timestamptz default now()
)
-- unused by default; kept so enabling a vector backend is an adapter swap

jobs (                                   -- one job kind now. No more parse/generate
  id            uuid primary key,        -- split (removed 2026-08-22, see §2)
  project_id    uuid references projects(id),
  status        text not null,           -- parsing|aligning|awaiting_review
                                          -- |drafting_cblm|validating|exporting
                                          -- |done|failed|cancelled
  tr_upload_id  uuid references source_uploads(id),           -- the three files this job
  cbc_upload_id uuid references source_uploads(id),           -- read. Not migrated yet
  session_plan_upload_id uuid references source_uploads(id),  -- (0003)
  checkpoint    jsonb,                   -- LangGraph checkpointer state; required to
                                          -- resume after the align_sources interrupt
  selected_uc_id  text,                  -- saved by /resume. Not migrated yet (0003)
  selected_lo_ids jsonb,                 -- saved by /resume. Not migrated yet (0003)
  error         text,
  created_at    timestamptz default now(),
  updated_at    timestamptz default now()
)

job_events (                             -- per-node trace, drives both UI progress
  id            uuid primary key,        -- and the agent-workflow demo/debug story
  job_id        uuid references jobs(id),
  node_name     text not null,           -- 'parse_tr' | 'parse_cbc' | 'parse_session_plan'
                                          -- | 'align_sources' | 'draft_cblm'
                                          -- | 'apply_house_rules' | 'validator' | 'export'
  lo_id         text,                    -- null for job-level nodes (parsers, align_sources)
  status        text not null,           -- started|succeeded|failed|retried
  detail        jsonb,                   -- e.g. {"retry_count": 1, "sheet_number": "1.1-1",
                                          -- "reason": "..."}
  created_at    timestamptz default now()
)

generated_documents (
  id            uuid primary key,
  project_id    uuid references projects(id),
  job_id        uuid references jobs(id),
  doc_type      text not null,           -- 'info_sheet' | 'task_sheet' | 'operation_sheet'
                                          -- | 'job_sheet' | 'self_check' | 'answer_key'
  lo_id         text not null,
  sheet_number  text not null,           -- as printed, e.g. '1.1-1'. With lo_id and doc_type it
                                          -- names one sheet. Not migrated yet (0003)
  section_type  text,                    -- unused, duplicates doc_type; leave null
  content       jsonb,                   -- null only on a failed sheet (0003). STRUCTURED content, not just the rendered file.
                                          -- A task, operation or job sheet holds its checklist
                                          -- here, so both are drafted and retried together.
                                          -- Required so post-MVP chat / "Improve with AI"
                                          -- can read and patch a section without
                                          -- re-parsing the .docx. See §9.
  storage_path  text,                    -- rendered .docx; null only on a failed sheet (0003)
  status        text not null,           -- 'ok' | 'failed_after_retries'
  created_at    timestamptz default now()
)

tr_cache (                              -- planned (0003): skips re-structuring the same TR
  file_sha256   text primary key,
  structure     jsonb not null,
  created_at    timestamptz default now()
)
```

**Why `job_events` as its own table (assumption):** a single `jobs.progress` JSON blob
would work for the status view, but a normalized event log is what lets the minimal UI
(or a debug endpoint) show "Parser succeeded in 4s → align_sources succeeded → CBLM LO-2
Info Sheet failed validation, retrying (1/2) → ..." That trace *is* the agent-workflow
evidence for the capstone, not an afterthought.

---

## 4. API contracts

```
POST   /projects
       { title, qualification_code? }              → { id }

POST   /projects/{id}/sources                       (multipart; call three times)
       { role: "tr" | "cbc" | "session_plan" }
       → { source_upload_id }
       or 400 { error: "no text layer detected" }        (TR, PDF)
       or 400 { error: "CBC must be .docx" }             (CBC, format guard)
       or 400 { error: "Session Plan must be a PDF with a Learning Content column" }
                                                          (Session Plan, format guard)

POST   /projects/{id}/parse                         → { job_id }
       The only job-start endpoint. Parses all three sources and pauses at the
       align_sources interrupt (status = awaiting_review). See §2.
       Uses the newest upload for each role, records the three on the job, and cancels the
       project's older awaiting_review jobs, so a resume never drafts from replaced files.

GET    /projects/{id}/structure                     → { job_id, ucs: [{ id, title,
         los: [{ id, title, tr_element_id,
                 topics: [{ number, content, subtopics }] }] }], unmatched: [...],
         warnings: [...] }          (a topic or LO that is missing or has no
                                    listed activities; a sheet number used twice)
       Returns the newest job's parse. Drives the UC / Learning Outcome dropdown and the alignment-review view; `topics`
       is what was parsed from the Session Plan for that LO.

POST   /jobs/{job_id}/resume                        → { job_id }
       { uc_id, lo_ids: [...] }
       Valid only for the project's newest job while its status = awaiting_review (an older
       job may still have been parsing when the files were replaced). 400 on an unmatched LO. Resumes the **same** graph from its
       checkpoint; `draft_cblm` reads topic numbering for the selected LO(s) straight
       from `parsed_structures`. There is nothing to approve or edit, so no separate
       approve/edit payload shape.

GET    /jobs/{job_id}
       → { status, events: [job_event...], error?, failed_sheets: [{ lo_id, doc_type,
           sheet_number }] }        (status is done even with gaps)

GET    /jobs/{job_id}/report
       → LO and assessment-criterion coverage, validator pass/fail detail

POST   /chat                                         (proposed, see PLAN.md §1)
       { message } → { reply }      (no files, no graph run)

GET    /jobs/{job_id}/events                         (optional, if events list grows large)
       → [job_event...]

GET    /projects/{id}/documents                      (newest job only, so runs never mix)
       → [{ doc_id, doc_type, lo_id, sheet_number, status, download_url }]

GET    /documents/{doc_id}/download
       → signed Supabase Storage URL (redirect) or streamed file
```

No auth middleware for MVP (per `PLAN.md`: single user, local dev). **(assumption)**
`project_id`/`job_id` are UUIDs, not sequential. This is a cheap guard against casual URL
guessing even without real auth, at zero cost.

---

## 5. Deep dive: error handling and retry logic

There are three separate retry and failure layers. Don't conflate them.

1. **Transient API failures** (LLM API 429s, timeouts, 5xxs).
   Wrap every external call with exponential backoff (`tenacity`, 3 to 5 attempts). This is
   plumbing, not part of the graded agent logic. It should be invisible when it works.

2. **Validation failure → LangGraph retry edge** (the graded conditional branching).
   Validator fails a specific sheet (LO, type, number) → route back to that sheet's Drafter
   with the validation failure reason appended to its prompt context. A sheet the Session
   Plan lists but the draft lacks is such a failure; the matching rules are in
   `CBC_DOMAIN_RULES.md` §9. A Session Plan
   that can't be parsed (e.g. an unexpected table layout) is not a validation failure: it
   belongs to point 3 below, like a TR or CBC parse failure.
   Bounded at **2 retries per sheet** (confirmed 2026-12-24). On exhausting retries: mark that
   `generated_documents` row `status = 'failed_after_retries'`, log a `job_events` entry,
   and **let the rest of the pipeline continue**. One bad LO does not fail the whole
   competency run. The job's final status is `done`, with the gaps in `failed_sheets`, not
   `failed`, unless *everything* failed.

3. **Job-level failure** (the Inngest run crashes: Parser can't extract anything usable, out of
   retries on a transient error, uncaught exception). Job status → `failed`, error
   surfaced verbatim in `jobs.error`. **Do not auto-retry the whole job.** Nodes have
   side effects (Storage writes, database rows) and re-running from scratch on a partial
   failure pays for every LLM call again. **(assumption, revisit if it becomes
   annoying):** the trainer fixes the cause and calls `POST /projects/{id}/parse` again, which
   starts a new job. Resuming a failed job from its checkpoint is not in the MVP.

**A fourth state that is not a failure: `awaiting_review`.** The `align_sources` interrupt
suspends the graph mid-run. It must not be modelled as an error, a timeout, or a stalled
job. The UI shows it as a state requiring action, and the Inngest run **ends** at the interrupt
(the checkpoint is persisted in `jobs.checkpoint`) rather than staying open for
however long the trainer takes. `POST /jobs/{id}/resume` sends an event that starts a *new*
Inngest run, which resumes the graph from that checkpoint. Consequences worth stating: a job may sit in
`awaiting_review` indefinitely, so any job-timeout sweep must exclude that status; and
resuming twice must be idempotent. Guard on `jobs.status` still being `awaiting_review` at
resume time (transition it away from that status inside the same handler that starts the
resume), since there's no separate editable artifact left to carry an `approved_at` flag.

**Fail-fast vs partial-success is the one design call here worth flagging explicitly:**
partial success (continue past a failed LO, mark it, keep going) was chosen over
fail-fast (abort the whole run on first validation failure) because a capstone demo
where "one LO's task sheet had a formatting hiccup" doesn't want to also mean "you get
zero output for the other four LOs." This also happens to be the more realistic
behavior for a real tool.

---

## 6. Scale and reliability

### Load estimate (MVP)
One competency run ≈ 1 Parser call (TR structuring) + (5 LOs × ~3 topics × 4 sheet drafts)
≈ **~60 LLM calls per run**, single user, essentially zero concurrency. Three topics per LO is
an **assumption** from the sample Session Plan, as is four sheets per topic (one Information
Sheet each); the real counts come from the parsed plan.
Retries add up to two calls per failed sheet, so the worst case is about three times that. The
few-shot retrieval lookup is not an LLM call. The real constraint isn't throughput, it's
the LLM provider's **rate limits** and per-call cost, so a run may need pacing (stagger Drafter
calls, don't fan them all out at once). Milestone 0's smoke test should also note observed rate-limit behavior.

### What doesn't need solving now, and why
- **Horizontal scaling / multiple workers:** not needed at single-user MVP. If this
  became a real multi-trainer tool, raise the concurrency limit and consider splitting
  "interactive" work (Parser, cheap) from "heavy" work (Drafters) into separate Inngest
  functions with their own limits.
- **Failover/redundancy:** none. There is one local Inngest server, one Supabase project. A capstone demo doesn't need HA; note it as a known, deliberate gap
  rather than an oversight.
- **Auth/multi-tenancy:** deferred per `PLAN.md`. Re-enabling Google OAuth via Supabase
  is the first thing to reintroduce if this becomes a real product, at which point every
  query in §3 needs a `user_id` scope added.
- **Full-qualification scope (all competencies, not one):** the milestone structure in
  `PLAN.md` treats this as a config change once the single-competency loop is proven,
  but at that volume (~4× the calls above), rate limits and cost stop being a minor
  pacing concern and become the dominant design constraint; likely needs chunking into
  one sub-job per competency rather than one job for the whole qualification.

### Observability
Structured logging on every node entry/exit (timing, retry count) plus the
`job_events` table covers MVP observability. **Worth considering (not required):**
LangGraph has native LangSmith integration (free tier, near-zero code change, env vars
+ existing graph), and gives a visual trace of every run. For a capstone graded on the
agent workflow specifically, a LangSmith trace screenshot/link is a strong piece of
evidence to include in the writeup. Flagging as optional, not folding into the milestone
list. It's additive, not a blocker.

---

## 7. Trade-off summary

| Decision | Chosen | Alternative | Why not the alternative |
|---|---|---|---|
| Partial vs fail-fast on validation failure | Partial success, mark failed sections | Fail-fast, abort whole run | One bad LO shouldn't zero out four good ones; also more realistic |
| Job-level retry | Manual re-trigger, no auto-retry-whole-job | Inngest automatic retries (on by default, so set `retries=0`) | Side-effecting nodes (Storage writes) make blind re-runs wasteful and non-idempotent |
| Background jobs | Inngest starts the run, LangGraph owns the workflow (since 2026-12-22) | A separate queue and worker | A queue needs its own service and an always-on worker, and Render has no free worker. The cost: the pipeline shares the API's process |
| Progress tracking | Normalized `job_events` table | Single `jobs.progress` JSON blob | Event log doubles as the agent-workflow trace/demo evidence, not just a progress bar |
| Corpus scope | Global `corpus_chunks`, not per-project | Per-project corpus | Exemplars are reusable style references across qualifications; no reason to silo them |
| TR validity check | Fail fast at upload (before job enqueue) | Discover failure inside the job | Cheap check, avoids burning a job slot and rate-limit budget on unusable input |
| Human-in-the-loop shape | One job, one LangGraph interrupt right after `align_sources` | A plain two-job boundary (parse job ends, client starts a separate generate job), with no checkpoint needed | A plain boundary works too and is simpler, but the pipeline would then have zero mid-graph interrupts. `PLAN.md` names the interrupt as one of only two things that make this an agent workflow rather than a script, so it's kept even though Session Plan drafting, the original reason for a mid-graph pause, is gone (REVISED 2026-08-22) |
| Grounding | TR-grounded traceability chain | Exemplar RAG over a vector store | The Style Specification Matrix supplies style as *checkable rules*; retrieval's original job disappeared. Traceability is assertable, RAG similarity is not |
| CBC handling | Required `.docx` input, parsed deterministically | Generated by an LLM node from the TR | Generating it means inventing course structure the human has already authored, and every downstream artifact inherits its errors |
| Session Plan handling | Required PDF input, parsed deterministically (no LLM) | Generated by this system, or kept as an out-of-band reference doc | Parsing it directly lets `draft_cblm` reuse the trainer's real topic numbering instead of guessing one. See `CBC_DOMAIN_RULES.md` §9 (REVISED 2026-08-22, twice) |

---

## 8. What to revisit as the system grows

1. Reintroduce auth (Supabase Google OAuth) + `user_id` scoping. This comes first, if this
   becomes multi-trainer.
2. Split into separate Inngest functions with their own concurrency, likely by node weight
   (parsers cheap, drafters heavy).
3. Chunk full-qualification runs into per-competency sub-jobs once single-competency is
   proven, driven by measured rate-limit and cost reality rather than assumption.
4. Add checkpoint/resume to jobs if manual re-triggering after a job-level failure
   proves costly in practice.
5. Consider a stronger model for the Drafter/Validator nodes specifically (not a full
   swap) if Milestone 0's smoke test shows the chosen model is unreliable at structured
   output. See `PLAN.md` §3.
6. Add LangSmith tracing if the capstone writeup would benefit from visual run traces.

---

## 9. Post-MVP: conversational layer over parsed + generated content

**Not in scope for the capstone.** Recorded so today's schema does not block it.

The idea: a chat surface and an "Improve with AI" control over a project's own content.
*"what are the LOs in UC 1"*, *"add more learning content to this info sheet"*.

### Three mechanisms, only one of which is RAG

| Ask | Mechanism | Not this |
|---|---|---|
| "What are the LOs in UC 1?" | **Structured query** over `parsed_structures.structure` | Not vector search, which can return 4 of 5 LOs and sound certain. Silently dropping an LO from a compliance document is the worst available failure |
| "Add more content here" / "Improve with AI" | **Targeted regeneration.** Assemble context by ID (section + CBC criteria + TR grounding + house rules), then re-run the drafter with the existing draft in the prompt | Not retrieval at all |
| "How did I phrase this in my other CBLMs?" | **Genuine RAG** across the user's own finished output | none |

The third is where a vector store finally earns its keep. Note that it retrieves the
user's *own* material, so the cross-qualification leakage problem that shaped the original
corpus rules does not arise.

### What today's design must not foreclose

1. **`generated_documents.content jsonb`**: structured content stored alongside the
   rendered `.docx`. Without it, every edit means re-parsing your own Word output.
2. **Per-section regeneration.** `USER_FLOWS.md` §3 states *"There is no per-document retry
   endpoint… the refusal is the design."* That refusal is correct **for MVP**. A retry
   button that could only restart the whole run would be lying. But "Improve with AI" *is*
   per-section regeneration, so record this as **not in MVP**, not *never*.
3. **`RetrieverProtocol`** is the planned seam for mechanism 3.

### What must stay true if it is built

Every regenerated section re-enters the **same validator**: numbering integrity,
traceability, `CBC_DOMAIN_RULES.md` §8. An "Improve with AI" path that bypasses validation would let
a human-in-the-loop feature quietly break the compliance guarantees the pipeline exists to
enforce. And the AI-assistance disclosure (§8 of `CBC_DOMAIN_RULES.md`) still applies.
