# tesda-cbc-agent: Project Plan

**Tagline:** AI-powered CBLM drafting for TESDA trainers.

**What this is:** A backend-first AI application that takes three trainer-supplied
documents, a TESDA Training Regulation (TR) PDF, an Enhanced CBC `.docx` and the trainer's
Session Plan, and generates the CBLM (Competency-Based Learning Material) sections for each
Learning Outcome, via an explicit multi-agent LangGraph pipeline. CBLM is the only
document the system generates.

**Why it exists:** Capstone project for Flyrank's Backend AI Engineering track. The
graded artifact is the agent workflow, not the product and not the UI. Every scope
decision below optimizes for a working, demo-able, reliable agent pipeline first.

**Deadline:** none fixed. Treat this as the highest-risk fact in the plan: unbounded
timelines are how projects don't finish. Countermeasures are built into the milestones
below. Each one is independently demo-able, and a "minimum submittable artifact" line
is defined so scope has a floor to stop drifting at.

**Rubric constraint (added 2026-08-21):** the capstone brief requires implementing at
least 5 of {API endpoints, database, authentication, background/cron jobs, reporting,
caching, LLM integration}, with up to 2 swappable for other concepts learned. As
originally scoped this plan hit 4 (API, database, background jobs, LLM) and explicitly
excluded auth by design (single-user MVP, and reversing that would fight the actual
product need). Caching and reporting are added below to reach 5 without reopening the
auth decision. Both slot into work already planned rather than adding new surface
area.

---

## 1. Scope decisions (locked)

| Decision | Choice | Why |
|---|---|---|
| Primary user | Individual trainer, single-user MVP | Capstone, not a product launch |
| Input | **Three required uploads: official TESDA TR PDF, Enhanced CBC `.docx`, trainer's Session Plan (PDF, format to be confirmed at M1)** | All three are trainer-owned. TRs are digitally-typed text PDFs, so no OCR or vision is needed. REVISED 2026-08-22: the Session Plan changed from generated output to required input |
| MVP document volume | **One competency (~4 to 5 LOs)**, not a full qualification | A full qualification multiplies the CBLM sections in one job several times over. That proves nothing extra about the agent design and raises LLM cost and rate-limit risk |
| Session Plan | **Not generated. Required input, parsed without an LLM.** | REVISED 2026-08-22. `parse_session_plan` reads the topic list and numbering, and `draft_cblm` keeps them, printed as `1.1-1`. See `CBC_DOMAIN_RULES.md` §9 |
| CBLM scope | Per Session Plan topic, grouped by LO: Information Sheet, Task/Job/Operation Sheet (each with its Performance Criteria Checklist), Self-Check, Answer Key | Standard CBLM section set |
| CBC Module | **Not generated. Required input.** | REVERSED AGAIN 2026-08-18 (final). The Enhanced CBC is uploaded alongside the TR, not derived. This deletes the pipeline's hardest node and its compounding-error chain. Deterministic string rules and the Style Specification Matrix still apply to generated output. See `CBC_DOMAIN_RULES.md` |
| Output | Generate → export to `.docx` via **docxtpl** against real TESDA template files | No in-app rich editor to build; trainer does final edits in Word |
| Output preview | **Read-only preview of the generated `.docx` in the Nuxt canvas**, then download to edit in Word. Library: [`docx-preview`](https://github.com/VolodymyrBaydalka/docxjs) (npm, Apache-2.0) | ADDED 2026-12-24. Preview only, so the "no in-app rich editor" decision stands: no edited versions to save, and no need to re-run the validator on trainer edits. Known limit: `docx-preview` renders HTML, so page breaks may not match Word exactly. The downloaded file is the real output |
| Pipeline order | **TR + Enhanced CBC + Session Plan → parse → align → ⏸ trainer reviews the alignment and picks UC + LO(s) → CBLM** | REVISED 2026-08-22. One job with one interrupt, right after `align_sources`. CBLM is the only generated output |
| Grounding | **TR-grounded traceability, not exemplar RAG** | LOCKED 2026-08-18. The TR is the foundational, core reference document dictating the content, standards, and evaluation framework for the enhanced CBC, so it is parsed in full and treated as the grounding authority. Style is supplied deterministically by the 2026 Style Specification Matrix + Caravan house rules (`CBC_DOMAIN_RULES.md` §1, §8), which displaced retrieval's original job. The Validator asserts the chain: generated CBLM content → CBC assessment criterion → TR performance criterion / critical aspect |
| Vector store / RAG | **Cut from MVP (assumption: reverse if the rubric requires RAG)** | Pinecone + embeddings existed to supply style; style is now rules. The retrieval interface is kept as a seam in the graph (few-shot lookup by section type) so a vector backend can be swapped in without touching state or node contracts |
| Corpus | Self-collected exemplar CBLMs/Session Plans, **already in hand**. TRs deliberately excluded | Confirmed available now, so retrieval is testable from day one. TRs are excluded so retrieval structurally *cannot* return TR content: the uploaded TR supplies facts via the prompt, the corpus supplies style. Including TRs would let a chunk of one qualification's TR leak facts into another's draft. **SUPERSEDED. See Grounding row. Exemplar corpus not required for MVP.** |
| Vector store | Pinecone free tier | Dedicated vector service, keeps retrieval separate from app state. **SUPERSEDED. See Vector store / RAG row.** |
| Embeddings | Free-tier embeddings API (Cohere or Jina, picked during setup, no local GPU needed). **SUPERSEDED. Not required for MVP.** |
| LLM | **An OpenAI-compatible chat-completions API.** Provider and model are set only through env vars: `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | REVISED 2026-12-24, replacing Groq/OpenRouter as the named choice. It is a paid API, not a free tier: Supabase is the only free-tier service. Calls cost money, so call count and the TR cache matter, and the provider can still rate-limit. The model is deliberately not named in the docs yet. Any OpenAI-compatible endpoint plugs in through the same client, so switching models is a config change, not a code change. No hardware to manage |
| TR parsing | **`pdfplumber.extract_tables()`** (CONFIRMED 2026-12-24) → whitespace repair → LLM structuring → Pydantic | TRs are table-structured: ELEMENT/PERFORMANCE CRITERIA and the Evidence Guide live in cell boundaries. Flat text extraction (pypdf, MarkItDown) loses the column boundary and fails *silently*, so criteria attach to the wrong element. Verified against *TR, Organic Agriculture Production NC II*: 91 pages, text layer present, tables recovered cleanly. Vision-per-page would multiply LLM calls and cost for no accuracy gain; Docling's layout model breaks the no-GPU constraint |
| TR text hygiene | Whitespace-repair pass before LLM structuring | The text layer carries OCR-era spacing damage (`"Pre pared"`, `"preven tive"`, `"i nformal"`). It is harmless for retrieval, but it would otherwise be copied verbatim into generated CBLM text |
| Agent orchestration | **LangGraph** | Purpose-built for a graph of agent nodes with explicit state and conditional branching. This *is* the graded artifact |
| Job execution | **Inngest** (background functions, not synchronous request). `inngest dev` locally; hosted option decided with Deployment | Since 2026-12-22. Multi-minute multi-LLM-call jobs still need async execution + progress visibility. Inngest calls functions served by the FastAPI app, so there is no queue service and no separate worker process to run or pay for. LangGraph still owns the workflow: nodes, retry edge, interrupt and checkpoint stay in the graph, and Inngest only starts it. See `SYSTEM_DESIGN.md` §2 |
| Backend | FastAPI, Python, sole API surface | |
| Database + file storage | **Supabase** (Postgres + Storage) | CONFIRMED 2026-12-24: stays on Supabase; a move to Neon was considered and dropped. Migrations `0001` and `0002` are already applied there. Render's free Postgres is not used because it expires 30 days after creation |
| Frontend | **Minimal Nuxt UI chat frontend** (Nuxt + Nuxt UI, based on the `chat-template.nuxt.dev` prompt bar), separate process, calls FastAPI over HTTP: file uploads (`.pdf` or `.docx`), AI-model selector in the chat bar (provider list extensible, one provider for now), submit, polled job-status view (incl. `awaiting_review`), alignment review + UC/LO selection as a conditionally-visible step, one download link | Chosen 2026-12-23. The UI is the Nuxt UI chat template's components, not a trainer dashboard. Deploy as its own service hitting FastAPI's public URL; FastAPI stays the sole API surface. The old Next.js `frontend/` was removed on 2026-12-24 and is recoverable from git history. The static `chat-ui-mockup/` is the visual reference |
| Chat without documents | **A trainer can send a chat message with no files attached** (`POST /chat`, proposed). One LLM reply per message, same LLM provider as the pipeline. No stored history, no retrieval, no LangGraph run | ADDED 2026-12-23. The chat bar's Send button sends a message, or starts the parse when the required files are attached. Replies are general help: they are not grounded in any TR, not validated, and not CBLM output. Built with M7, so it does not move the M6 minimum |
| Auth | **None for MVP.** Supabase used only for Postgres + file storage | Google OAuth was scoped for a multi-trainer product; with a single-user minimal UI it's pure overhead. Revisit post-MVP if this becomes a real product |
| Document management | `projects` table (multiple saved document-sets) kept in schema | Nearly free to include now; no versioning |
| Output validation | Basic structural checks (required sections present, no empty placeholders, LO count matches TR). Deterministic, not another LLM call | |
| Caching | **Postgres-backed cache on TR structuring** (`tr_cache` table), keyed by uploaded-file hash. Re-parsing an identical TR skips both `pdfplumber` extraction and the LLM structuring call | ADDED 2026-08-21 for rubric coverage. REVISED 2026-12-22: Supabase Postgres is already there, so there is no new infra. A trainer re-uploading the same TR across projects also doesn't pay for the LLM structuring call again |
| Reporting | **Per-job traceability/validation report** (`GET /jobs/{id}/report`): LO/Assessment-Criterion coverage, validator pass/fail detail, surfaced in the Nuxt job-status view | ADDED 2026-08-21 for rubric coverage. Restates data the Validator node and `job_events` already produce (§4, §5 pipeline) as a structured report rather than raw event rows. No new domain logic, just a read model over existing state |
| Deployment | None yet. Local dev only | Decide hosting after the pipeline works |
| Repo | `~/tesda-cbc-agent`, separate from `web_portfolio` | Unrelated project |

---

## 2. The agent workflow (capstone centerpiece)

**Revised 2026-08-18** after the CBLM Caravan rules landed. See `CBC_DOMAIN_RULES.md`.

```
Upload TR (.pdf)  +  Enhanced CBC (.docx)  +  Session Plan      ← all required
        │
        ▼   one job: POST /projects/{id}/parse
┌────────────────┐  ┌────────────────┐  ┌────────────────────┐
│  parse_tr      │  │  parse_cbc     │  │ parse_session_plan │
│  pdfplumber →  │  │  python-docx   │  │ pdfplumber tables  │
│  repair → LLM  │  │  (no LLM)      │  │ (no LLM)           │
└───────┬────────┘  └───────┬────────┘  └─────────┬──────────┘
        └───────────────────┼─────────────────────┘
                            ▼
                   ┌────────────────┐
                   │ align_sources  │  TR Element ↔ CBC Learning Outcome ↔
                   │ (no LLM)       │  Session Plan LO heading.
                   └───────┬────────┘  Unmatched pairs surfaced, never guessed
                           ▼
        ╔═════════════════════════════════════╗
        ║  ⏸ INTERRUPT: trainer reviews the   ║   LangGraph interrupt_before
        ║    alignment, picks UC and LO(s),   ║   + checkpointer;
        ║    POST /jobs/{id}/resume           ║   jobs.status = awaiting_review
        ╚═════════════════════════════════════╝
                           ▼   same job, resumed from the checkpoint
                ┌──────────────────────┐
                │ draft_cblm (agent)   │  listed sheets per topic; topics and
                │                      │  numbering come from the Session Plan
                └──────────┬───────────┘
                           ▼
                ┌──────────────────────┐
                │ apply_house_rules    │  deterministic: "this unit"→"this module",
                │ (no LLM)             │  "Lecture"→active lecture, italics,
                └──────────┬───────────┘  portfolio default, AI-use disclosure
                           ▼
                ┌──────────────────────┐
                │ validate (no LLM)    │  numbering integrity + traceability
                └──────────┬───────────┘  + Style Spec §8
                   fail ┌──┴──┐ pass
                        ▼     ▼
                retry         ┌──────────┐
                draft_cblm    │  export  │  docxtpl → real TESDA templates
                (max 2)       └──────────┘
```

**Two things make this an agent workflow rather than a script:** the bounded
validation-retry edge, and the mid-graph interrupt that hands control to a human and
resumes from a checkpoint. Call both out in the capstone writeup.

**State object (shape, refine during build):**

```python
class TopicRow(BaseModel):            # parsed from the Session Plan, never generated
    number: str                       # printed "1.1-1", binds InfoSheet/SelfCheck/AnswerKey
    content: str
    subtopics: list[str] = []         # italicized in output

class LOState(BaseModel):
    lo_id: str                        # CBC "Learning Outcome"
    tr_element_id: str | None         # TR "Element", None if align_sources failed
    title: str
    assessment_criteria: list[str]
    topics: list[TopicRow]
    cblm_sections: CBLMSectionSet | None = None
    validation: ValidationResult | None = None
    retry_count: int = 0

class PipelineState(BaseModel):
    tr: TRData                        # parsed in full, the grounding authority
    cbc: CBCData                      # per-LO structure, drives generation
    session_plan: SessionPlanData     # per-LO topic list
    los: list[LOState]
    job_status: Literal["parsing","aligning","awaiting_review",
                        "drafting_cblm","validating","exporting","done","failed"]
```

---

## 3. Milestone 0: do this before building the graph

**Structured-output smoke test.** Models can be unreliable at strict
JSON/schema output, and if that's discovered mid-build it looks like "the pipeline is
flaky". That reads as a failure of the exact thing being graded. De-risk it in an
hour:

1. Write a Pydantic schema with real nesting (`Competency` → `list[LearningOutcome]` →
   `list[AssessmentCriterion]`).
2. Run one throwaway script against the chosen OpenAI-compatible model (`LLM_MODEL`), ~10 times, with
   the same structured-extraction prompt.
3. Count clean, schema-valid parses.

- **≥9/10 clean:** proceed as planned.
- **<9/10:** two options. (a) Use a paid/stronger model for the Drafter and Validator
  nodes only (parsers can stay on the cheaper model), or (b) keep the chosen model
  and add the validation-failure retry edge as the fix, which is *better* for the
  capstone rubric, since it's exactly the kind of conditional branching an agent-workflow
  grader wants to see. Either way, this is learned before the graph is built, not during.

---

## 4. Milestones (each independently demo-able)

**Revised 2026-08-18.** M2 changed meaning (retrieval → traceability); the interrupt and
templatization are new.

1. **M0: Structured-output smoke test.** Gate on **criteria attaching to the correct LO**,
   not merely schema-valid JSON. Requires one hand-labeled competency as ground truth.
2. **M1: Three parsers + `align_sources`.** TR (pdfplumber), CBC (python-docx) and Session
   Plan (pdfplumber) parsed, three-way join demonstrable. Demo: the JSON, showing no
   cross-attached criteria and a complete join with unmatched pairs surfaced rather than
   guessed.
3. **M2: Traceability assertable.** Every CBC assessment criterion traces to a TR
   performance criterion or critical aspect; every Critical Aspect assigned to ≥1 LO.
   *(This replaces the former Retriever milestone.)*
4. **M3: CBLM drafter.** The sheets for one LO, topics and numbering taken from the
   parsed Session Plan. *(This replaces the former Session Plan drafter milestone.)*
5. **M4: Interrupt + resume.** Job reaches `awaiting_review`; trainer reviews the alignment
   and picks UC and LO(s); resume produces CBLM for the **selected** LOs only.
6. **M5: Validator + retry edge.** Deliberately break a draft and show the graph catching
   and retrying it. **Centerpiece demo.**
7. **M5.5: Templatize the TESDA `.docx` files.** Both are in hand but are *filled
   documents, not templates*: strip sample content, insert docxtpl Jinja tags, preserve
   every style, header, footer, and table structure. **Schedulable in parallel with M1 to M3**
   (needs no pipeline code) and de-risks M6.
8. **M6: Export working.** `.docx` matching the real templates, downloadable.
9. **M7: Minimal UI + Inngest job wiring**, including chat without documents (§1).

**Minimum submittable artifact = M6.** A working LangGraph pipeline (parse → align →
interrupt → CBLM → validate/retry → export) runnable via FastAPI's `/docs`,
producing correct `.docx` for one competency, with the M0 smoke-test note. M7 (the UI) is
the first thing to cut if time runs out.

---

## 5. Open items to resolve during build, not before

- ~~Cohere vs Jina for embeddings~~. Moot; RAG demoted (see Grounding row).
- Exact model(s) for each node. Settled by the M0 smoke test.
- ~~Source real TESDA templates~~. **In hand**; they need templatizing (M5.5).
- Confirm whether the capstone rubric names RAG explicitly. Handled by a two-implementation
  retriever either way, but confirm **before M7**. Seeding a corpus late is cheap;
  discovering the requirement on submission day is not.
- Numbering convention: **resolved 2026-12-24**. The CBLM prints `1.1-1`; `1.1.1` in a
  source means the same sheet (`CBC_DOMAIN_RULES.md` §9).
- Rate-limit pacing is a **graph topology** decision (sequence drafters or semaphore), not
  a tuning knob. Decide it when building the graph, not after.

---

## 6. Explicitly post-MVP (do not build before M6)

- **Conversational layer / "Improve with AI"** over parsed and generated content. Designed
  in `SYSTEM_DESIGN.md` §9; today's only obligation is `generated_documents.content jsonb`.
  Most of it is structured query and targeted regeneration, not RAG. The genuine RAG case
  is cross-document search over the user's own finished CBLMs. Plain chat without documents
  is in the MVP (§1); everything in this bullet stays post-MVP.
- Full-qualification runs (all competencies).
- Auth / multi-tenancy.
- Deployment.

Scope creep is named in this plan as the top risk. Items here are recorded so the schema
does not foreclose them, **not** as work to pull forward.
