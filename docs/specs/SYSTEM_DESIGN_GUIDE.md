# tesda-cbc-agent — System Design Guide

**Who this is for:** you, while building. `SYSTEM_DESIGN.md` is the contract (schema, API
shapes, error rules). This guide explains *how the parts fit and why*, in plain words,
and separates what you need **now** from what can **wait**. Where this guide disagrees
with another doc, §9 lists it as an open issue to decide — it does not silently override
`PLAN.md`'s locked decisions.

**Status (2026-12-24):** only the FastAPI skeleton, `/health`, and the live Supabase schema
exist. Everything below the API layer is design, not code.

---

## 1. The problem in one paragraph

A trainer has three documents they already own: the **TR** (the official standard), the
**Enhanced CBC** (their course structure), and their **Session Plan** (their topic list
with `1.1.1`-style numbers). They want **CBLM** sections (Information Sheet, Task Sheet,
Self-Check, Answer Key) for each topic, as Word files that match TESDA templates, and every
generated sentence must trace back to an assessment criterion. The system reads the three
documents, lines them up, lets the trainer check the line-up and pick which Learning
Outcomes to generate, then drafts, checks and exports.

## 2. Requirements and constraints

### What it must do (functional)

1. Accept three uploads per project and reject bad files right away (scanned TR, non-`.docx`
   CBC, Session Plan with no Learning Content column).
2. Parse all three into typed data, then join TR Element ↔ CBC Learning Outcome ↔ Session
   Plan LO heading. Show anything that did not match. Never guess a match.
3. Pause so the trainer can review that join and pick a Unit of Competency + LO(s).
4. For the picked LOs only, draft the 4 CBLM sections for every Session Plan topic.
5. Apply house rules, validate deterministically, retry a failing section (max 2), keep
   going if one section still fails.
6. Export `.docx` through real TESDA templates and let the trainer download them.
7. Show progress while it runs, and a coverage/validation report at the end.

### How well it must do it (non-functional)

| Quality | Target | Why this target |
|---|---|---|
| Cost | Low LLM spend: the LLM is a paid API, so every call costs money. Supabase is the only free tier | Capstone budget |
| Correctness | No silent wrong output; a bad section is marked, not hidden | Compliance documents — a missing LO is worse than a slow run |
| Latency | Minutes per run is fine | One user, background job, not a chat |
| Visibility | Every node step is visible mid-run | It is the evidence that the agent workflow is real |
| Availability | None beyond local dev | Single user, demo |

### What limits the design (constraints)

- **Solo builder, learning as you go** → prefer the simplest tool that does the job.
- **LLM provider rate limits** → this is the single biggest technical constraint. It
  shapes the graph (§6), not just a config value.
- **Graded on the agent workflow** → the LangGraph graph must keep explicit state, the
  interrupt, and the validate→retry loop. Don't flatten it into one long function.
- **Stack is locked** (`PLAN.md` §1): FastAPI, LangGraph, Inngest, Supabase Postgres +
  Storage, a Nuxt UI chat app, and an OpenAI-compatible LLM API set by `LLM_BASE_URL`,
  `LLM_API_KEY` and `LLM_MODEL`. TR parsing uses `pdfplumber`.

## 3. The components

Think of the system as **two processes doing work** and **two places that hold things**,
plus Inngest, which only decides *when* the graph runs.

```
  ┌───────────┐  HTTP via Nitro server routes  ┌───────────┐
  │   Nuxt    │ ─────────────────────────────▶ │  FastAPI  │
  │  (UI)     │ ◀───────────────────────────── │  (API)    │
  └───────────┘   polls status every few s     └─────┬─────┘
                                                     │ ① write rows / files
                                                     │ ② send event {job_id}
                       ┌─────────────────────────────┼──────────────────────┐
                       ▼                             ▼                      ▼
                ┌─────────────┐              ┌──────────────┐       ┌──────────────┐
                │  Postgres   │              │   Inngest    │       │   Storage    │
                │ (Supabase)  │              │ (dev server  │       │ (Supabase)   │
                │ app state,  │              │  or hosted)  │       │ PDFs, .docx  │
                │ checkpoints,│              └──────┬───────┘       └──────▲───────┘
                │  tr_cache   │                     │ ③ calls the function  │
                └──────▲──────┘                     ▼   served by FastAPI   │
                       │ ④ status, events,  ┌──────────────────┐            │
                       │   checkpoints      │  Inngest function│            │
                       └────────────────────│  runs LangGraph  │────────────┘
                                            └────────┬─────────┘ ⑤ read sources,
                                                     │ ⑥ LLM calls (paced) write outputs
                                                     ▼
                                            ┌──────────────────┐
                                            │ OpenAI-compatible│
                                            │     LLM API      │
                                            └──────────────────┘
```

| Component | Its one job | Why it exists as a separate piece |
|---|---|---|
| **Nuxt UI** | Upload, show status, show review step, download | Its own process, reaching FastAPI through Nitro server routes, so no CORS middleware is needed. Not mounted into FastAPI. |
| **FastAPI** | Accept requests, validate input, create rows, send Inngest events, answer status | Must stay fast. **No client-facing route calls the LLM.** A 3-minute LLM job inside an HTTP request would time out and block other requests. |
| **Inngest** | Receive the event and call the function that runs the graph | Gives background execution without a queue service or a separate worker process. It only *starts* the graph; the retry edge, interrupt and checkpoint stay in LangGraph. Functions use `retries=0`. |
| **Inngest function** | Run the LangGraph graph for one job | Served by the FastAPI app itself (`/api/inngest`). Blocking work must stay off the event loop so status polling stays responsive. |
| **LangGraph graph** | The pipeline: nodes, typed state, branching, interrupt | This is the graded artifact. |
| **Postgres** | Source of truth: projects, uploads, parsed structure, jobs, events, documents, graph checkpoints, and the TR-parse cache (`tr_cache`) | Survives restarts. Events carry only `job_id`; everything else is read from here. |
| **Storage** | The actual files (inputs and generated `.docx`) | Databases are bad at big binary files; store the path in Postgres, the bytes in Storage. |
| **LLM provider** | Turn text + instructions into structured output | Any OpenAI-compatible endpoint, behind one small client wrapper so retries, pacing and model choice live in one place. Swapping models means changing env vars, not code. |

**The rule that keeps this clean:** each component talks to the others through *one*
channel. UI ↔ API is HTTP only. API ↔ graph is an Inngest event plus shared Postgres —
the API never runs the graph inside a request. That way you can test the graph without
running either the API or Inngest.

## 4. How a run flows, step by step

| # | Who | Does what | Writes |
|---|---|---|---|
| 1 | UI → API | `POST /projects` | `projects` row |
| 2 | UI → API | `POST /projects/{id}/sources` ×3 (`role=tr｜cbc｜session_plan`). API checks the file *before* saving (text layer, `.docx`, table column) and returns 400 if bad | file in Storage, `source_uploads` row |
| 3 | UI → API | `POST /projects/{id}/parse`. API creates the job, sends `cblm/job.requested {job_id}` to Inngest, returns `job_id` immediately | `jobs` row (`status=parsing`) |
| 4 | Inngest fn | Runs `parse_tr`, `parse_cbc`, `parse_session_plan`, then `align_sources` | `parsed_structures`, `job_events`, checkpoints |
| 5 | Inngest fn | Hits the **interrupt**. Saves the checkpoint, sets `status=awaiting_review`, and the Inngest run **ends** | `jobs.status` |
| 6 | UI → API | `GET /projects/{id}/structure` — trainer sees the join and the unmatched items, picks UC + LOs | nothing |
| 7 | UI → API | `POST /jobs/{id}/resume {uc_id, lo_ids}`. API checks status is still `awaiting_review`, flips it to `drafting_cblm` in the same transaction, sends `cblm/job.resumed {job_id}` | `jobs.status` |
| 8 | Inngest fn | Loads the checkpoint, continues: draft → house rules → validate (→ retry) → export | `job_events`, `generated_documents`, files in Storage |
| 9 | UI → API | Polls `GET /jobs/{id}` the whole time; on `done`, gets `GET /jobs/{id}/report` and download links | nothing |

**Two words that are easy to mix up:** the **job** is the Postgres row — one per run,
lives from step 3 to step 9. An **Inngest run** is one call of the function. One job
uses **two** Inngest runs: one up to the interrupt, one after resume. That is how "one
job, one graph run" and "resume sends a new event" in `SYSTEM_DESIGN.md` §2 and §5 are
both true.

**Why polling, not websockets:** a status check every 2–3 seconds from one user costs
nothing, and a timer in the Nuxt page is a few lines. Websockets add connection handling for no gain
at this scale.

## 5. The pipeline (LangGraph)

### The nodes

| Node | LLM? | Input | Output | If it fails |
|---|---|---|---|---|
| `parse_tr` | Yes (structuring only) | TR PDF | `TRData` (UCs, Elements, PCs, Critical Aspects) | Job fails — nothing works without the TR |
| `parse_cbc` | No | CBC `.docx` | `CBCData` (LOs, assessment criteria) | Job fails |
| `parse_session_plan` | No | Session Plan PDF | `TopicRow`s per LO, numbering normalized to `1.1.1` | Job fails |
| `align_sources` | No | the three parsed results | joined structure + `unmatched` list | Never fails on a mismatch — it reports it |
| ⏸ review | — | — | trainer's `uc_id`, `lo_ids` | Not a failure; a waiting state |
| `draft_cblm` | Yes | one (LO, topic, section) at a time + TR grounding + house rules + style spec | draft section | transient errors → backoff (§7) |
| `apply_house_rules` | No | draft | corrected draft | deterministic, should not fail |
| `validate` | No | corrected draft | pass / fail + reasons | routes to retry or onward |
| `export` | No | all passing (and failed-marked) sections | `.docx` files | job-level failure |

**Why only two nodes use the LLM:** every LLM call costs rate-limit budget and can be
wrong. The CBC and Session Plan already have literal structure on the page, so code reads
them exactly. The validator checks rules, so code checks them exactly. Use the LLM only
where reading meaning is truly needed: structuring messy TR tables and writing prose.

### The three branches that make it an agent workflow

```
parse_tr ─┐
parse_cbc ─┼─▶ align_sources ─▶ ⏸ review ─▶ pick next (LO, topic, section) ◀───────────┐
parse_sp ─┘                                        │                                    │
                                                   ▼                                    │
                                              draft_cblm ─▶ apply_house_rules ─▶ validate
                                                   ▲                                │
                                                   │ fail, retries < 2              │
                                                   └────────────────────────────────┤
                                                                                    │ pass, or fail
                                                                     more items? ───┘ with retries = 2
                                                                         │ no         (mark failed,
                                                                         ▼             keep going)
                                                                       export
```

1. **Interrupt** — the graph stops and hands control to a person, then continues from
   saved state.
2. **Retry edge** — `validate` sends a failing section back to `draft_cblm` with the
   failure reason added to the prompt. Bounded, counted **per section**, so one bad
   section can't burn the whole budget.
3. **Work loop** — "more items?" routes back until every selected (LO, topic, section)
   is done.

### What goes in graph state vs the database

**Graph state** (`PipelineState`, saved in every checkpoint) holds what the *next node
needs to do its work*: parsed TR/CBC/Session Plan, selected LOs, per-section drafts,
validation results, retry counts.

**The database** holds what *people and the API need to see*: job status, events, final
documents.

Keep them separate. If the API had to open a LangGraph checkpoint to answer "what's the
status?", the API would depend on the graph's internal format. So every node writes a
`job_events` row and updates `jobs.status` — the API reads only those.

**Why this split matters for you:** it means `PipelineState.job_status` (in `PLAN.md` §2)
and `jobs.status` are two copies of one fact. Decide which one is the truth — this guide
recommends `jobs.status` is the truth and the graph does not carry its own copy (§9,
issue 4).

## 6. Rate limits: the design decision that comes first

**Count the calls honestly.** Drafting is 4 sections **per topic**, not per LO. One
competency is about 5 LOs; if each LO has about 3 topics:

```
5 LOs × 3 topics × 4 sections   = 60 draft calls
+ retries (say 1 in 5 sections) ≈ 12
+ TR structuring                ≈ 1–5 (depends on chunking)
                                ≈ 75 LLM calls per full run
```

`SYSTEM_DESIGN.md` §6 says ~30, which counts 4 drafts per LO. The real number is likely
2–3× that (§9, issue 1). LLM providers usually limit both **requests per minute** and
**tokens per minute**, and long grounded prompts usually hit the token limit first.

**Decision: draft sequentially, through one paced LLM client.**

- The work loop in §5 processes one (LO, topic, section) at a time. No parallel fan-out.
- The LLM client wrapper waits a minimum gap between calls and backs off on `429`.

**Why sequential and not parallel:** parallel drafting finishes faster only until it hits
the rate limit, then everything gets `429`s at once and retries pile up. Sequential is
slower on paper but predictable, and under a rate limit it is often not slower in practice.
If you later pay for a model, switching to parallel (LangGraph's `Send`) is a topology
change in one place.

**What M0 must measure** to confirm this: requests/min and tokens/min you actually get,
average tokens per draft prompt, and how often a draft fails validation.

## 7. Failure handling, in plain terms

| Kind | Example | Who handles it | What happens |
|---|---|---|---|
| Bad input | Scanned TR, wrong file type | FastAPI, at upload | 400 error, no job starts. Cheapest place to catch it. |
| Transient | `429`, timeout, `5xx` from the LLM | LLM client wrapper | Backoff and retry, 3–5 times. Invisible when it works. |
| Bad draft | Missing section, broken numbering, untraceable claim | `validate` → retry edge | Up to 2 retries, then mark `failed_after_retries` and continue. |
| Crash | Parser gets nothing usable, bug | Inngest failure handler | `jobs.status=failed`, error saved. No automatic whole-job retry. |
| Waiting | Trainer hasn't reviewed yet | nobody — it's normal | `awaiting_review` can last forever; exclude it from any timeout sweep. |

**Why no automatic whole-job retry:** re-running from the start re-spends every LLM call
already made. With a checkpointer you can later add "resume from last good step" instead,
which is cheaper — but that is a *later* feature.

**Idempotency, in one sentence:** pressing "resume" twice must not start two drafting
runs. The guard is: in one database transaction, check `status = awaiting_review` and
change it; if the check fails, return `409 Conflict`.

## 8. Now vs later

### Needed now (to reach M6, the minimum submittable artifact)

| Piece | Why it can't wait |
|---|---|
| M0 smoke test, incl. rate-limit numbers | Decides model choice and §6 pacing before code depends on them |
| `tr_cache` migration (`0003`, `BUILD_CHECKLIST.md` §1) | The TR-parse cache table does not exist yet |
| Three parsers + `align_sources` | Everything downstream reads their output |
| Traceability checks | The validator is built on them |
| Graph with interrupt, checkpointer, sequential draft loop, validate/retry | The graded artifact |
| Paced LLM client with backoff | Without it the first full run fails on `429`s |
| `job_events` writes per node | Progress, debugging, and capstone evidence in one |
| Templatized `.docx` + `docxtpl` export | The output the trainer actually uses |
| `POST /parse`, `GET /structure`, `POST /resume`, `GET /jobs/{id}`, downloads | Lets you drive the whole thing from `/docs` |

**Build-order tip:** get the graph running **in a plain Python script first** (no
Inngest, no API), with the Postgres checkpointer and a fake "trainer picks LO 1" resume.
Once that works end to end, wrapping it in an Inngest function and two endpoints is
small. Debugging the graph *through* a background runner is much harder than debugging
it directly.

### Needed for the rubric, but small

| Piece | Why small |
|---|---|
| Postgres cache on TR structuring (`tr_cache`), keyed by file hash | Reuses Supabase Postgres; one lookup before `parse_tr`'s LLM call |
| `GET /jobs/{id}/report` | A read of `job_events` + validation results — no new logic |
| Minimal Nuxt chat UI (M7) | First thing to cut if time runs out |

### Can wait (do not build before M6)

| Piece | When it becomes worth it |
|---|---|
| Parallel drafting (`Send`) | Only with a paid model or higher limits |
| Higher Inngest concurrency | Only with more than one user |
| Auth + `user_id` scoping | Only if this becomes a multi-trainer product |
| Resume-after-crash from last checkpoint | If manual re-runs after crashes become painful |
| Pinecone / `RetrieverProtocol` vector backend | Only if the rubric names RAG |
| LangSmith tracing | Nice for the writeup; env vars only, add any time |
| Full-qualification runs | After one competency works; then split into one sub-job per competency |
| Chat / "Improve with AI" | Post-MVP (`SYSTEM_DESIGN.md` §9); keep `generated_documents.content jsonb` so it stays possible |
| Deployment | After the pipeline works locally |

## 9. Open issues found while writing this guide

These are places where the docs disagree with each other or with how the libraries work.
Each one needs a decision from you; none has been changed in the other docs yet.

1. **LLM call estimate is too low.** `SYSTEM_DESIGN.md` §6 counts 4 drafts per LO
   (~30 calls). Drafting is 4 sections per *topic*, so expect ~60–75 (§6 above). This
   makes rate-limit pacing more important, not less.
2. **Where checkpoints live.** The docs say the checkpoint is stored in `jobs.checkpoint`
   (a JSONB column). LangGraph's ready-made Postgres checkpointer
   (`langgraph-checkpoint-postgres`, `PostgresSaver`) creates and manages **its own
   tables** (you call `.setup()` once) and looks checkpoints up by a `thread_id`.
   **Recommendation:** use `PostgresSaver` in the same Supabase database, set
   `thread_id = str(job.id)`, and drop the `jobs.checkpoint` column in the §1a migration.
   Writing your own saver into one JSONB column is extra code that the graded workflow
   gains nothing from. Two notes if you take this route: the library asks you to set
   `LANGGRAPH_STRICT_MSGPACK=true` (safer deserialization), and it needs a connection
   with `autocommit=True` and `row_factory=dict_row`. Use the Supabase *Session* pooler
   (port 5432), which you already use — the *Transaction* pooler can break this kind of
   long-lived connection.
3. **Which interrupt style.** The docs name `interrupt_before`. Current LangGraph also
   offers calling `interrupt()` inside a node and resuming with `Command(resume={...})`,
   which passes the trainer's `uc_id`/`lo_ids` straight into the graph. Check the current
   LangGraph human-in-the-loop docs when you build M3 and pick one; both keep the
   capstone's "real interrupt" point.
4. **Two copies of job status.** `PipelineState.job_status` and `jobs.status` hold the same
   fact. Recommendation: keep only `jobs.status`; nodes update it as they run.
5. **Stale lines in `SYSTEM_DESIGN.md`:** §5 point 3 mentions a `POST /generate` call
   (that endpoint no longer exists); §5 point 1 mentions embeddings (cut); §3's
   `generated_documents.section_type` comment refers to `doc_type = 'cblm_section'`,
   which is no longer a value; §6 lists "single Supabase project" twice.
6. ~~**Two `PLAN.md` files.**~~ Resolved: only `docs/plan/PLAN.md` remains;
   `docs/plans/` now holds only the project-management docs.

## 10. Questions to think through before you build

These don't have one right answer — work them out, then check against this guide.

1. **Interrupt:** the Inngest run ends at the interrupt. If the FastAPI process is restarted
   while a job is `awaiting_review`, what still exists, and what does resume need to find
   it?
2. **Retry edge:** when `validate` fails a section, what exactly should go back into the
   drafter's prompt so the second try is *different* from the first?
3. **Partial success:** if 2 of 60 sections end `failed_after_retries`, what should the
   job's final status be, and what should the report show so the trainer knows which
   ones to write by hand?
4. **Cache:** the TR cache key is the file hash. What happens if you change the TR
   structuring prompt — should old cache entries still be used?

## Sources

- LangGraph Postgres checkpointer README (setup, connection settings, msgpack note):
  <https://github.com/langchain-ai/langgraph/tree/main/libs/checkpoint-postgres>
- LangGraph interrupts / human-in-the-loop docs:
  <https://docs.langchain.com/oss/python/langgraph/interrupts>
