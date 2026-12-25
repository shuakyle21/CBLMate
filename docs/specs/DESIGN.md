# tesda-cbc-agent: Design

The visual source of truth for this project's UI.

Companion to `PRODUCT.md` (users and principles), `PLAN.md` (scope, milestones),
`SYSTEM_DESIGN.md` (architecture, API contracts), `TECHNICAL_DIAGRAMS.md` and
`USECASE_DIAGRAM.md`.

**Status (2026-12-23).** The design philosophy now follows `chat-ui-mockup/index.html`. It
replaces the earlier warm off-white, IBM Plex system inherited from TESDA TVI-CAMS, which
the old Next.js `frontend/` prototype used (removed 2026-12-24, still in git history). The active UI plan is the minimal Nuxt UI chat
frontend in `PLAN.md` §1, with the static mockup as its
visual reference. Nothing here widens that scope.

---

## 0. Design philosophy

**One job is one conversation.** The thread shows what the job needs from the trainer next.
The side panel holds the detail. Every message is a fixed template filled from `jobs`,
`job_events`, `parsed_structures` and `generated_documents`; the chat needs no LLM.

1. **The thread answers "what do I do next?"** Uploads, review, progress, outcome and
   downloads appear there, in the order they happen.
2. **Quiet chrome, one accent.** Zinc neutrals and inset panels. Blue marks activity and
   links. The primary action is the one solid inverse button.
3. **Show only what exists.** No control without an endpoint behind it.
4. **The decision stays in reach.** The action that moves a run forward is on screen
   together with what it acts on.
5. **Honest outcomes.** Gaps and failures name what broke and what to do about it.
6. **Traceable in place.** Assessment criterion chips open their CBC, TR and Session Plan
   sources without leaving the page.
7. **Motion explains a change of state.** It is never decoration.
8. **The trainer's words first.** Node names, LLM labels and raw events serve the assessor
   and belong behind a view the trainer does not see by default.
9. **The page is a page.** A section preview is white A4 set to the 2026 Style
   Specification Matrix, in both themes.

### Source of truth

1. **This file**, for anything it says.
2. `chat-ui-mockup/index.html`, for anything this file is silent on (CSS values, anatomy).
3. `chat-ui-mockup/DESIGN_SPEC.md`, for the reasoning, the endpoint mapping and the open
   contract gaps.

The look started from the Nuxt AI chat template (`chat-template.nuxt.dev`).

---

## 1. Product context

A trainer uploads a TR PDF, an Enhanced CBC `.docx`, and a Session Plan PDF, all three
required. A LangGraph pipeline (Parsers → `align_sources` → *(review + select
interrupt)* → CBLM Drafter → Validator with a bounded retry edge → Export) generates
one competency's worth of CBLM documents and exports them as `.docx` against real TESDA
templates. Neither the CBC nor the Session Plan is generated; CBLM is the only output.

A single run produces **20 documents**: 4 CBLM sections per selected LO (Information
Sheet, Task Sheet, Self-Check, Answer Key) × ~5 LOs. Topic numbering comes from the
uploaded Session Plan, not from generation. A full run takes **low single-digit minutes**
(`SYSTEM_DESIGN.md` §1).

The audience is any TESDA trainer (`PRODUCT.md`), on a laptop or desktop. They are a **Word user, not a web-app power user**. `PLAN.md` §1 is explicit that
final edits happen in Word, and the app is a generator, not an editor. There is no auth and
no multi-user story in the MVP.

**Scope honesty:** the UI is milestone M7 and `PLAN.md` §4 names it the first thing to cut.
This document exists so that whenever the UI *is* built, the hard decisions are already made.

---

## 2. The nine UX truths

**This is the load-bearing section.** Every component decision downstream derives from one of
these. A design that gets the tokens right and these wrong is a failed design.

### Truth 1: `done` ≠ success

A job's final status is `done` even when individual sections are `failed_after_retries`.
Only a total failure of every section yields `failed` (`SYSTEM_DESIGN.md` §5;
`TECHNICAL_DIAGRAMS.md` §4).

**Consequence:** the run outcome banner is derived from the **documents list**, never from
`jobs.status` alone. **There is no green "Done" state reachable without first checking
whether any document is `failed_after_retries`.** A green checkmark over 18 of 20 documents
is a lie the trainer discovers in Word, three days later.

### Truth 2: progress goes backwards

The validator→drafter retry edge moves status `validating` → `drafting` again
(`TECHNICAL_DIAGRAMS.md` §4). This is the graded conditional branching, not a bug.

**Consequence: no stepper.** A 6-step progress stepper encodes an ordering guarantee this
pipeline does not make. Rows update **in place**, ordered by pipeline stage then `lo_id`,
never by `created_at`, which would make rows jump around whenever a retry lands.

### Truth 3: long silent waits are normal

Token-bucket pacing (`TECHNICAL_DIAGRAMS.md` §8) deliberately sleeps to stay inside the LLM
provider's rate limits. Multi-second gaps with no visible progress are the system working correctly.

**Consequence:** after **20 s** with no new event on a non-terminal job, show a pacing
notice. After **90 s**, soften to "still working, longer than usual." **Never the word
"stalled", and never red or amber at these thresholds**. Nothing in the contract proves
failure. See §12 for why 20/90 are tunable guesses.

### Truth 4: transient backoff is invisible

Tenacity exponential backoff on 429s and timeouts is Layer 1 plumbing, and `SYSTEM_DESIGN.md`
§5 says it "should be invisible when it works."

**Consequence:** the UI **never** surfaces a tenacity retry. The only retry the trainer ever
sees is the Layer 2 validation retry, which is a different thing and is meaningful.

### Truth 5: collapse to the latest row per `(node_name, lo_id)`

`job_events` is append-only. The progress display collapses it, but the collapse key is the
**pair**, not `node_name` alone, because `job_events` carries `lo_id` and the drafters run
once per LO.

**Consequence:** collapsing on `node_name` alone makes LO-2's retry overwrite LO-1's success.
The correct collapse yields ~20 rows: parse_tr 1 + parse_cbc 1 + parse_session_plan 1 +
align_sources 1 + cblm_drafter ×5 + apply_house_rules ×5 + validator ×5 + export 1.

> Note: `job_events` has **no `section_type` column**. CBLM drafting collapses to one row per
> LO, not one per section. Do not design a row per CBLM section. The data does not exist.

### Truth 6: `jobs.error` is verbatim

`SYSTEM_DESIGN.md` §5 Layer 3: the error is "surfaced **verbatim**." That may be a raw Python
traceback.

**Consequence:** a plain-language header derived from **structured fields only** (the last
`job_events.node_name`), then the raw string in a collapsed monospace block.
**Never regex, truncate, or prettify the exception.** The trainer may need to paste it to
whoever can fix it.

### Truth 7: there is no per-section retry

The only retry API is whole-job re-trigger: `POST /projects/{id}/parse` for a fresh run
(there is no `/generate` endpoint any more; `SYSTEM_DESIGN.md` §4). `SYSTEM_DESIGN.md` §5
is explicit that the whole job is not auto-retried and the user re-triggers manually.

**Consequence:** a per-row, per-LO, or per-section "retry" control **would be a lie**. This is
an explicit anti-pattern. There is at most one re-run control per run, and its confirmation
copy says plainly that all 20 documents are regenerated. A failure that would repeat on the
same files offers no re-run at all (N5).

### Truth 8: upload rejection is synchronous and inline

`POST /projects/{id}/sources` runs a cheap format check in the request per source (TR
text-layer, CBC `.docx`, Session Plan table structure) and returns
`400 {error: "..."}` (`SYSTEM_DESIGN.md` §4, `TECHNICAL_DIAGRAMS.md` §2).

**Consequence:** rejection renders **in place, inside the dropzone**, not as a toast, not on
a separate screen. The file is not retained. The trainer's next action (pick a different file)
is one click from where they are looking.

### Truth 9: budget rejection happens before the job starts

`TECHNICAL_DIAGRAMS.md` §8: an oversized competency is rejected up front with
"competency too large for MVP."

**Consequence:** this surfaces on the **generate step**, before a job exists, not on a
progress screen for a job that instantly failed.

---

## 3. Foundations

Dark is the default theme. Light is a full second theme (`.light`, or `?theme=light`).

### Neutrals and text

| Token | Dark | Light | Usage |
|---|---|---|---|
| `--bg` | `#09090B` | `#F4F4F5` | App background, sidebar |
| `--surface` | `#141416` | `#FFFFFF` | Thread and side panel |
| `--raised` | `#1B1B1E` | `#F8F8F9` | Cards, composer, menus, hover |
| `--alt` | `#242427` | `#F0F0F2` | Inputs, user message, selected row |
| `--border` | `#27272A` | `#E4E4E7` | Panel and card edges, dividers |
| `--border-strong` | `#52525B` | `#A1A1AA` | Pill outlines, scrollbars |
| `--text` | `#FAFAFA` | `#18181B` | Titles and body |
| `--text-2` | `#A1A1AA` | `#5F5F69` | Secondary text, metadata |
| `--inv` / `--on-inv` | `#FAFAFA` / `#18181B` | `#18181B` / `#FFFFFF` | Primary button |

### Semantic

| Family | Dark base / text / tint | Light base / text / tint |
|---|---|---|
| Blue | `#51A2FF` / `#8EC5FF` / 12% of base | `#155DFC` / `#1447E6` / `#EFF6FF` |
| Green | `#4ADE80` / `#86EFAC` / 10% of base | `#15803D` / `#166534` / `#F0FDF4` |
| Amber | `#FBBF24` / `#FCD34D` / 10% of base | `#B45309` / `#92400E` / `#FFFBEB` |
| Red | `#F87171` / `#FCA5A5` / 10% of base | `#DC2626` / `#991B1B` / `#FEF2F2` |

### Type

`'Public Sans', system-ui, sans-serif` and `'Geist Mono', ui-monospace, monospace`.

| Size / line | Weight | Usage |
|---|---|---|
| 36/40 | 700 | Empty-state greeting (28/34 when narrow) |
| 18 | 700 | Brand |
| 16/26 | 400 | Lead sentence of a reply |
| 15/22 | 400 to 600 | User message, callout title |
| 14/20 | 400 | **Body.** Page title is 14/20 at 600 |
| 13/18 | 400 to 500 | Secondary text, small buttons |
| 12/16 | 400 to 600 | Metadata, badges, mono values |
| 11/16 | 600 | Criterion chips only. **Nothing below 11px** |

### Shape, depth and size

- Spacing steps of 2, 4, 6, 8, 10, 12, 14, 16, 24 and 32px. Panel gutter 12px.
- Radius: 6px small controls, 8px buttons and inputs, 10px panels and cards, 12px dialogs,
  full pills for chips and the account bar.
- Panels and cards are drawn with a 1px edge. Shadow (`--pop`) is only for things that
  float: menu, traceability card, search, dialog, toast.
- Button 34px (small 28px). Icon button 32px (small 28px). Progress bar 4px.
- Icons: inline SVG, 16px (18px in navigation), 1.75 stroke, round caps.

---

## 4. Colour meanings

Each colour means **one thing**. Variety is not a design goal.

| Colour | Means here, and only this |
|---|---|
| **Blue** | Active or in progress, links, focus, criterion chips |
| **Green** | Succeeded |
| **Amber** | Partial success, retrying, a budget warning |
| **Red** | Failed: `jobs.status = 'failed'`, `failed_after_retries`, upload rejection |

The primary button is **not** blue. It is the inverse of the theme, so blue stays a status.

A validation retry is amber because the pipeline is **working**. Red would present the
graded behaviour as an error.

---

## 5. Typography rules

Mono is a **semantic signal**: a value you might copy, compare or quote. Use it for IDs,
counts such as `14 / 16`, retry counters `(1/2)`, durations, API calls and the verbatim
error block. Never for titles, buttons, navigation or prose.

---

## 6. Standing rules

1. **No left-border accent** on anything as a severity signal. Use an icon, a label and
   tinted text.
2. **Never colour alone.** Every status carries an icon and a word.
3. **No nested cards**, and no stepper (Truth 2).
4. **Actions taken from the keyboard are instant.** Nothing plays on page load.
5. **Controls name their action**, for example "Generate 16 CBLM documents".

---

## 7. Domain → visual mapping

Four lookup tables a generator can implement directly. **Raw `snake_case` must never reach the
screen.**

### `jobs.status`

| Value | Display | Color | Icon |
|---|---|---|---|
| `parsing` | Parsing TR, CBC, Session Plan | Blue | loader |
| `aligning` | Aligning sources | Blue | loader |
| `awaiting_review` | Waiting for your review | Blue | eye |
| `drafting_cblm` | Drafting CBLM sections | Blue | pencil |
| `validating` | Checking output | Blue | list |
| `exporting` | Building .docx files | Blue | list |
| `done` | **see Truth 1: resolve against the documents list** | Green *or* Amber | check / triangle |
| `failed` | Run failed | Red | alert circle |

### `job_events.node_name`

| Value | Display name |
|---|---|
| `parse_tr` | Parse TR |
| `parse_cbc` | Parse CBC |
| `parse_session_plan` | Parse Session Plan |
| `align_sources` | Align Sources |
| `retriever` | Retriever *(insurance path only, off by default)* |
| `cblm_drafter` | CBLM Sections |
| `apply_house_rules` | House Rules |
| `validator` | Validator |
| `export` | Export |

### `job_events.status`

| Value | Badge variant | Color | Reads as |
|---|---|---|---|
| `started` | `started` | Blue | in progress |
| `succeeded` | `succeeded` | Green | done |
| `retried` | `retried` | **Amber** | **working, not broken** |
| `failed` | `failed` | Red | broken |

### `generated_documents`

| `doc_type` | Display name | Group |
|---|---|---|
| `info_sheet` | Information Sheet | per topic |
| `task_sheet` | Task Sheet | per topic |
| `operation_sheet` | Operation Sheet | per topic |
| `job_sheet` | Job Sheet | per topic |
| `self_check` | Self-Check | per topic |
| `answer_key` | Answer Key | per topic |

| `status` | Badge | Download link? |
|---|---|---|
| `ok` | Green `ok` | yes |
| `failed_after_retries` | Red `failed-after-retries` | **no, and no retry control (Truth 7)** |

---

## 8. Component inventory

| ID | Component | Anatomy and rules |
|---|---|---|
| N1 | **Activity list** (side panel) | Latest event per `(node_name, lo_id)`, grouped by stage: status icon, name, outcome phrase, mono duration or `(1/2)`. A row opens its raw events. A blue "working now" highlight moves between rows, including back to the drafter on a retry. Never shows tenacity backoff (Truth 4) |
| N2 | **Progress card** (thread) | Phase label, mono count, 4px bar, "You can close this page". The bar counts documents and never goes back (Truth 2). Blue while running, green when all `ok`, amber with any gap |
| N3 | **Pacing notice** | Blue callout with a clock, under N2. Never "stalled" (Truth 3) |
| N4 | **Outcome banner** | Tinted callout with icon and heading, derived from the documents list (Truth 1). Green, amber with one line per gap, or red. On arrival it is scrolled into view |
| N5 | **Verbatim error** | Under the red banner: a closed disclosure, "Show the error", then the string byte for byte in mono, scrolling after 240px (Truth 6). The banner heading comes from `job_events.node_name` only. A failure that repeats on the same files (`parse_cbc`, `parse_session_plan`) offers "Replace the …" as the primary button and no Re-run. An LLM failure keeps Re-run |
| N6 | **Re-run and confirm** | One secondary button for the whole job; the dialog states that every document is regenerated (Truth 7) |
| N7 | **Sources composer** | Greeting, a box holding the added files, one pill per missing source showing its accepted type, and a message box with "Send". "Send" is enabled by typed text or all three sources. With all three it starts the parse, otherwise it sends a chat message (no endpoint yet). A model selector sits in the box, with one provider for now (`PLAN.md` §1). A rejected file is explained in place, in red (Truth 8) |
| N8 | **LO group** | Disclosure per LO with its sheet rows, by sheet number: open, download. A failed section says "Not generated. Validation failed after 2 retries." and has no retry |
| N9 | **Alignment review card** | Unit select, table of CBC outcome, TR element and Session Plan topics, one checkbox per LO, unmatched rows disabled and labelled. The footer with Generate stays pinned while the card scrolls |
| N10 | **Criterion chip and trace** | `AC 2.2` chip opening CBC criterion, TR performance criterion and Session Plan topics |
| N11 | **Canvas** | White A4 preview, read-only in MVP, with traceability chips that do not print. The generated `.docx` is rendered with `docx-preview` (2026-12-24); page breaks may not match Word exactly, so the download is the real output |
| N12 | **Thinking toggle** | On LLM chat replies only: a closed disclosure above the answer, "Thought for N seconds", with a chevron that turns when open. Pipeline messages have none. It needs a model that returns reasoning |

---

## 9. Layout

| Region | Width | Answers |
|---|---|---|
| Sidebar | 236px, resizable 200 to 400 | Which run needs me? (Needs you, Active, Finished) |
| Thread | Fills, never under 400px; column 704px | What do I do next? |
| Side panel | 400px, resizable 340 to 860 | What went in and came out? Tabs: Documents, Activity (with Report), Canvas |

Documents is the panel a trainer should land on. The composer below the thread is a status
line in MVP, because typing questions is post-MVP.

| Window | Sidebar | Side panel |
|---|---|---|
| Over 1180px | Inline | Inline |
| 901 to 1180px | Drawer | Inline |
| 900px and under | Drawer | Drawer |

Drawers close on Escape and return focus. Contents respond to their panel's width
(container queries), not the window. There is no mobile design target.

---

## 10. Copy deck

**Upload**
- Idle: "Add your three sources to start a run."
- Count: "{n} of 3 added"
- Rejected: name the file, the reason and the accepted type

**Review**
- Footer: "Sheets for every topic in each outcome." · Button: "Generate {n} CBLM documents"
- Nothing picked: "Pick at least one learning outcome."

**Progress**
- "You can close this page. The run continues in the background."
- >20 s: "Pacing LLM calls to stay inside the provider's rate limit. This is expected. A full
  run takes a few minutes."
- >90 s: "Still working. This run is taking longer than usual."

**Outcome**
- Clean: "All {total} documents generated."
- Partial: "Completed with gaps: {ok} of {total} documents generated."
- Parse failure: "The {source} could not be read" / "No documents were generated. Fix the
  file and upload it again. The last line of the error says what was wrong; running the same
  file again will fail the same way." · Button: "Replace the {source}"
- Other failure: "Run failed. No documents were generated."

**Re-run confirm**
- Title: "Re-run generation?"
- Body: "This starts a completely new run. All {total} documents are regenerated, including
  the {ok} that succeeded. There is no way to retry just one section."

---

## 11. Motion and accessibility

### Motion

Easing `cubic-bezier(.23,1,.32,1)`. No bounce or elastic.

| What moves | Why | Time |
|---|---|---|
| "Working now" highlight between agents | Shows the hand-off and the retry loop | 420ms |
| A changed status icon | Points at what changed since the last poll | 260ms, staggered |
| Progress bar growth | Shows how much was added | 420ms |
| Tabs, drawers, disclosures | Keeps your place | 140 to 240ms |
| Menu, trace card, dialog, toast | Grows from its control, closes faster | 110 to 220ms |

With reduced motion only fades remain. In a real client, animate only the rows that differ
from the previous poll.

### Accessibility

WCAG AA. Focus ring 3px blue, 1px offset. The composer and resize handles replace the ring
with their own visible focus style.

| Pair (dark / light) | Ratio | Result |
|---|---|---|
| `--text` on `--surface` | 17.6 / 17.7 | pass |
| `--text-2`, worst of the four neutrals | 6.0 / 5.6 | pass |
| Semantic text on its tint, lowest of four | 8.5 / 6.3 | pass |
| Primary button | 17.0 / 17.7 | pass |
| `--border-strong` on neutrals | 2.0 to 2.6 / 2.3 to 2.6 | **below 3:1** |

- `--border-strong` must not be the only carrier of meaning or of a control's edge.
- The amber and red tints are indistinguishable (1.06 / 1.05). Retrying and failed are told
  apart by **icon and label**, never by fill.
- Announce state changes: `role="status"` on outcome and retry callouts, a polite live
  region for progress, diffed so a 2 s poll does not repeat itself.
- `role="progressbar"` with `aria-value*`; dialogs trap and return focus; a real file input
  behind every upload control; a pinned footer must not hide the focused control.

---

## 12. Open items

### Where the mockup does not yet meet this file

- The outcome banner starts off-screen when a run finishes (N4).
- Activity is the default panel and node names, LLM labels and run IDs show under messages
  (philosophy 8).
- Accepted upload types are unsettled: the mockup and `PLAN.md` §1 say `.pdf` or `.docx`,
  `PRODUCT.md` and `CLAUDE.md` say TR and Session Plan are PDF.
- The account menu uses 20px and 14px radii, outside the steps in §3.
- There is no "Download all". It needs an endpoint that does not exist.

### Contract gaps

The endpoints the mockup still lacks are listed in `chat-ui-mockup/DESIGN_SPEC.md` §7.
Naming the failing page and cells in the error banner would also need `jobs.error` to carry
structured fields.

### Tunable constants

The 20 s and 90 s pacing thresholds (N3) are guesses until a real run shows how the provider's
rate limit behaves. A `job_events` row written when the pipeline paces would replace the
guess with a fact; it is a proposal, not part of the contract.

### Deferred

Mobile layout, in-app editing, typed chat, accounts and header settings. `PLAN.md` governs
each of these.

### Building it in Nuxt

Use the Nuxt UI chat template's components and apply the tokens in §3 through its theme.
FastAPI stays the only API surface. `DESIGN_SPEC.md` §3 maps each state to its endpoint.
