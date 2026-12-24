# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Any TESDA trainer preparing to deliver a qualification. Design for the trade, not one
training centre: no centre-specific names in the UI. They already hold the Training
Regulation, the Enhanced CBC and a Session Plan, and they are Word users rather than
web-app power users.

The capstone assessor is a second audience, who needs to inspect a real run.

## Product Purpose

AI-powered CBLM drafting. The trainer uploads a TR PDF, an Enhanced CBC `.docx` and a
Session Plan PDF, and gets per-Learning-Outcome CBLM sections as editable `.docx` files.
Success means the trainer edits a draft instead of authoring from scratch.

## Positioning

Days saved: the work of copying, restructuring and re-voicing a competency by hand becomes
reviewing a draft.

What keeps the draft trustworthy: every generated item traces to a CBC assessment
criterion and a TR performance criterion or critical aspect.

## Operating Context

- Laptop or desktop, with the source files on the machine. No mobile layout.
- Flow: upload three sources, wait for parsing, review the TR, CBC and Session Plan
  alignment, pick the Unit of Competency and Learning Outcomes, wait for drafting,
  download, finish editing in Word.
- A run is a background job that takes minutes and pauses for the trainer's review.

## Capabilities and Constraints

- CBLM is the only generated document. The TR, CBC and Session Plan are trainer-owned.
- Four sections per Learning Outcome: Information Sheet, Task/Job/Operation Sheet,
  Self-Check, Answer Key.
- A section that still fails validation after its retries is shown as failed. The other
  sections stay available.
- MVP: single user, no authentication, one competency (about 4 to 5 LOs) per run, typed
  PDFs only (no OCR), no in-app rich-text editor.
- The active UI plan is a minimal Nuxt UI chat frontend (not built yet), with
  `chat-ui-mockup/` as its visual reference. The old Next.js `frontend/` was removed
  2026-12-24.
- This is a capstone project: the graded artifact is the agent workflow, not the UI.
  `docs/plan/PLAN.md` governs scope.

## Evidence on Hand

- `reference/`: 2026 Style Specification Matrix and a sample Session Plan.
- `fixtures/`: sample data.
- No testimonials, usage figures or measured time savings exist. Do not state a number of
  days or hours saved until one is measured.

## Product Principles

1. Lead with the work the trainer no longer has to do.
2. Never present a draft as finished: show what failed or needs review.
3. Ask the trainer only for decisions that are theirs.
4. Keep every generated item traceable to its source criterion.
5. Speak TESDA's terms and leave pipeline internals out of the trainer's way.

## Accessibility & Inclusion

WCAG AA contrast and visible focus, as set in `docs/specs/DESIGN.md` §11.
