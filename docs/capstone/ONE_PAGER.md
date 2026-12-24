# CBLMate: M1 one-pager

*AI-powered CBLM drafting for TESDA trainers.*

Draft for the FlyRank "Your 10x Solution" capstone, milestone M1. This page becomes the
submission document later. Lines marked **DECIDE** are Shua's call and must be filled in
before M1 is done.

## The problem

TESDA trainers must turn a Training Regulation (TR), an Enhanced CBC and their Session
Plan into Competency-Based Learning Materials (CBLM) for every Learning Outcome they
teach. Today that is days of copying, restructuring and re-voicing by hand, per
competency. The work is repetitive, but it still has to trace back to the TR's
performance criteria, so a generic chatbot draft can't be trusted as-is.

## Who has it

Any TESDA trainer preparing to deliver a qualification. They already hold the TR, the
Enhanced CBC and a Session Plan, and they work in Word.

## 10x claim

**DECIDE.** One sentence, one number, before vs after. Template:

> Drafting the CBLM sections for one Learning Outcome took about ___ by hand; with
> CBLMate it takes ___ of review.

Measure the "before" yourself: time one hand-written LO (needed for T20 anyway). Do not
state a number until it is measured (`PRODUCT.md`, Evidence on Hand).

## Concepts (5 from the first table, 0 swaps required)

| # | Concept | Where it will live |
|---|---|---|
| 1 | API endpoints | FastAPI routers in `backend/app/api/` (projects, sources, jobs, resume, report, download) |
| 2 | Database | Supabase Postgres via SQLAlchemy models in `backend/app/models/` and Alembic migrations |
| 4 | Background jobs | Inngest function that runs the LangGraph pipeline off the request path (T11) |
| 6 | Caching | `tr_cache` table: TR file SHA-256 → parsed structure, so a repeat parse makes zero LLM calls (T6) |
| 7 | LLM integration | TR structuring and CBLM drafting nodes, Pydantic-validated, with a per-call token/cost log (T4, T12) |

**Optional sixth (buffer):** *Agent with guardrails* (swap). The LangGraph pipeline with a
human review pause, a deterministic validator and a bounded retry (max 2) is an AI that
acts inside strict limits. It replaces Authentication, which does not fit: this is a
single-user MVP with no accounts.

**Not counted:** Reporting. The brief requires a PDF or an emailed report. The planned
`GET /jobs/{id}/report` returns JSON, and the CBLM export is `.docx`, so neither counts
unless the report is also rendered as a PDF.

## Non-goal

**DECIDE.** One thing you will NOT build. Candidates already implied by `PLAN.md`:

- User accounts and login (single-user MVP).
- Generating the CBC or the Session Plan (both are trainer-supplied inputs).
- An in-app rich-text editor (the trainer finishes editing in Word).
