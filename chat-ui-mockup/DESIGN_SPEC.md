# Chat interface: design spec

**Status: static mockup. Nothing here is wired to the backend.** It is the visual reference
for the minimal Nuxt UI chat frontend in `PLAN.md` §1. The old Next.js `frontend/` was removed 2026-12-24.

Open `index.html` in a browser. It needs no server and no build. Public Sans and
Geist Mono load from Google Fonts and fall back to a system font offline.

The dashed bar at the top is a mockup control, not part of the product. It switches the run
state, switches the scope, and shows the API call behind the last action. The left and
right arrow keys also step through states. Links work too, for example
`index.html#retry/activity/mvp`. The app opens in dark mode. The moon button switches
themes, and `index.html?theme=light` opens in light mode.

## 1. The idea

One job is one conversation. The chat shows what the job needs from the trainer, and the
right panel shows the detail.

| Reference app (Rem) | Here | Backed by |
|---|---|---|
| Folder | Project | `projects` |
| Conversation | One run | `jobs` |
| Active, Waiting, Archived | Needs you, Active, Finished | `jobs.status`. Needs you means `awaiting_review` |
| Documents inherited from the folder | The three sources | `source_uploads.project_id` |
| Conversation documents | CBLM sections from this run | `generated_documents.job_id` |
| Citations `[1, 30]` | `AC 2.2` chips | CBC criterion, its TR criterion, and the Session Plan topics |
| Model label under a reply | Node name, and whether it used an LLM | `job_events.node_name` |

## 2. What each panel is for

| Panel | Question it answers | Contents |
|---|---|---|
| Chat | What do I do next? | Uploads, alignment review, progress, outcome, section cards |
| Documents | What went in and what came out? | Project sources, then generated sections by LO |
| Activity: Agents live | What is the pipeline doing? | Latest event per `(node_name, lo_id)`. Open a row for its raw events |
| Activity: Report | Can I trust the output? | Criteria coverage, critical aspects, validator checks |
| Canvas | What does this section say? | One section, with traceability chips and a download |

Tab counts are the number of files, `job_events` rows, and sections that can be opened.

Both side panels resize. Drag the handle between panels, or focus it and use the arrow
keys, Home and End. Double-click resets it. The sidebar runs from 200 to 400px and the
right panel from 340 to 860px, and the chat never drops below 400px. Canvas remembers its
own width. Widths reset on reload.

| Window | Sidebar | Right panel |
|---|---|---|
| Over 1180px | Inline, resizable | Inline, resizable |
| 901 to 1180px | Drawer, closed by default | Inline, resizable |
| 900px and under | Drawer, closed by default | Drawer, closed by default |

Escape closes a drawer and returns focus to the button that opened it. Contents respond to
the width of their own panel (container queries), not the window, because either can be
narrow on a wide screen.

**Motion.** Motion explains a change of state. It is never decoration, and most of it lasts
110 to 260ms.

| What moves | Why | Time |
|---|---|---|
| The blue "working now" row slides from one agent to the next, and back up to the drafter on a retry | Shows the hand-off, and shows the retry loop as a loop | 420ms |
| A changed status: checks draw, a retry icon turns back, others settle in | Points at what changed since the last poll | 260ms, 40ms apart, 240ms cap |
| Progress bar grows from its old value | Shows how much was added | 420ms |
| Tab and Agents/Report highlight slides; the new content fades in | Shows where you came from | 200ms, 140ms |
| Sidebar, side panel and Canvas open from their edge | Keeps your place in the chat | 220 to 240ms, drawers close in 160ms |
| Collapsible rows open and close | Shows what the row contains | 200ms |
| Menu, traceability card, dialog, toast | Grow from their control, and close faster than they open | 160 to 220ms, 110 to 140ms |
| A reply you triggered rises 8px; an added file settles in | Confirms the action | 240ms, 180ms |

Rules: actions taken from the keyboard are instant. The document page never moves while you
edit it. Nothing plays on page load. With reduced motion on, only fades
remain. In a real client, compare each poll with the last one and animate only the rows that
differ, as `motion()` does in the mockup.

## 3. States and endpoints

Endpoints are from `SYSTEM_DESIGN.md` §4, except the report, which is from `PLAN.md` §1.
Only a stub of `GET /projects` exists in code today.

| Mockup state | `jobs.status` | Chat shows | Call |
|---|---|---|---|
| Empty | no job | Greeting, prompt box, one button per source | `POST /projects` |
| Upload | no job | Added files as attachments, with the rejected one explained | `POST /projects/{id}/sources`, once per file |
| Parsing | `parsing`, `aligning` | Four parse steps | `POST /projects/{id}/parse`, then `GET /jobs/{id}` every 2 s |
| Awaiting review | `awaiting_review` | Alignment table, LO checkboxes, Generate button | `GET /projects/{id}/structure`, then `POST /jobs/{id}/resume` with `{uc_id, lo_ids}` |
| Drafting | `drafting_cblm` | Progress bar and pacing notice | `GET /jobs/{id}` |
| Validating | `validating` | Same card, new phase label | `GET /jobs/{id}` |
| Retry | `drafting_cblm` again | Amber note with the validator's reason | `GET /jobs/{id}`, `detail.retry_count` and `detail.reason` |
| Done | `done`, every document `ok` | Green banner and section cards | `GET /projects/{id}/documents`, `GET /documents/{id}/download` |
| Done with gaps | `done`, a document `failed_after_retries` | Amber banner naming the gap | Same, plus `GET /jobs/{id}/report` |
| Failed | `failed` | Red banner and the verbatim error | `GET /jobs/{id}`, `error` |

`exporting` has no separate state in the mockup. It uses the same card with the label
"Building .docx files".

## 4. Rules kept from `docs/specs/DESIGN.md`

- The outcome banner comes from the documents list, never from `jobs.status` alone.
- There is no stepper. On a retry the phase label moves back, but the bar does not.
- There is no retry button for a single section. Re-run covers the whole job and says so.
- Amber means retrying or partial. Red means failed. An icon and a label always carry the
  difference, not colour alone.
- The error text is shown exactly as the backend returned it.
- The 12px maximum card radius, no left-border accents, and the meaning of the four
  semantic colours are unchanged.

## 5. Where this differs

**Visual style.** The look follows the Nuxt AI chat template (chat-template.nuxt.dev):
near-black zinc neutrals, inset rounded panels, a greeting above a prompt box, pill
buttons, white primary buttons and one blue accent. It replaced the earlier warm off-white and IBM
Plex system; `docs/specs/DESIGN.md` adopted this look on 2026-12-23.

**Left out of the reference on purpose.** Each of these would be a control with nothing
behind it:

- Fork and Regenerate on a message: no per-section retry exists.
- Archive and file removal: no endpoint deletes or archives anything.
- Save to Chat Knowledge: retrieval is cut from the MVP.

**Scope switch.** Three requested features conflict with locked decisions, so the mockup
shows them behind "With later features":

| Feature | Locked decision | In MVP scope |
|---|---|---|
| Typing questions in chat | Conversational layer is post-MVP (`PLAN.md` §6) | The composer becomes a status line. Buttons in the thread drive the run |
| Account bar, institution switcher, sign in and out | No auth, no multi-tenancy (`PLAN.md` §1 and §6, `PRD.md`) | No account bar. The greeting says "Trainer" |
| Header and footer settings | Not in the plan. No endpoint or table stores them | The template's own header is used |
| Editing in Canvas, Improve with AI, Save version | No in-app rich editor, no versioning (`PLAN.md` §1) | Canvas is a read-only preview. Edits happen in Word |

In the later scope, Canvas edits in place:

- Edits survive switching tabs, sections and themes. A new run replaces them.
- The toolbar shows the formatting at the cursor. Table, formula and image insert a
  starting block. Paste is plain text, so Word styles stay out of the template.
- The content rules in the matrix table below run as you type, plus one of our own: every
  criterion must still be linked. Problems show above the footer. Saving is still allowed, so half-finished work is never lost.
- Save version (Ctrl or Cmd S) numbers each save. Restore original asks once, then
  discards the edits.

If editing is built later, every saved edit must go back through the validator
(`SYSTEM_DESIGN.md` §9).

**The page follows the 2026 Style Specification Matrix**
(`reference/2026-STYLE-SPECIFICATION-MATRIX-CBLM-CARAVAN-2026.pdf`). Canvas shows white A4
paper in both themes, in real units, scaled to fit or at 100%.

| Matrix row | In Canvas |
|---|---|
| A4, 1 inch margins, justified, page number at the bottom | Fixed |
| Heading 1, 2, 3 at 16, 14, 12 pt bold | Fixed. The H1, H2, H3 buttons apply them |
| Arial or Bookman Old Style, 11 to 12 pt, 1.15 to 1.5 spacing | Chosen in the Header dialog, which offers nothing else |
| Images 7.5 x 10 cm, "Figure 1" captions below | Placeholder size fixed, captions checked |
| Information Sheet and Task Sheet parts | Checked: present and not empty |
| Performance Criteria Checklist in the Task Sheet | Checked: present, numbered like its sheet, one row per procedure step |
| 10 to 20 Self-Check items, one answer each | Checked |
| At least 2 assessment methods | Checked |
| APA 7th, (Author, Year) in the text | Presence of an in-text citation checked, not its accuracy |
| AI-use disclosure | Checked |

When the panel is too narrow to show a page at 60% or more, Fit switches to a reading view:
the same font, size and spacing at full size, without the page around it. 100% still shows A4.

Page breaks are an estimate, because Word decides the real ones. The AC chips are a screen
aid and do not print.

**Header button.** In Canvas, Header opens a dialog with a live page preview. One setting
covers every document in the run. `CBC_DOMAIN_RULES.md` decides the required fields:

| Field | Where | Source |
|---|---|---|
| Qualification, unit of competency | Header | The TR. Shown but locked |
| Institution, version no., revision date | Footer | Trainer. All required |
| Logo, extra line, layout | Header | Trainer. Optional, not in the matrix |

The header sits outside the editable text, so editing a section cannot break it. The version
no. here is the printed one and is separate from Canvas save versions. A build would pass
these fields to `docxtpl` and needs somewhere to store them.

**Account bar.** The rounded bar at the foot of the sidebar shows an icon, the person's name,
their role and their institution. It opens a menu to switch institution or sign out. If the
sidebar is hidden, a round button in the header opens the same menu.

- Role belongs to the membership, so one person can be a Trainer in one institution and an
  Administrator in another.
- Switching institution opens a new chat and replaces the run list. Nothing carries over.
- Signing out hides every run and source.
- The mockup only displays the role. It does not change what the person can do.

## 6. Fit with the capstone

The MVP scope needs no LLM call for the chat. Every message is a fixed template filled
from `jobs`, `job_events`, `parsed_structures` and `generated_documents`.

The build target is Nuxt with the Nuxt UI chat template's components (`PLAN.md` §1). That mapping is untested.

If time is short, build in this order: Activity, the review card, downloads, Report,
Canvas. The first two show the retry edge and the interrupt, which are the graded parts.

## 7. Contract gaps to settle before building

1. **Listing runs.** The sidebar needs the runs in each project. No endpoint returns them.
2. **Report shape.** `GET /jobs/{id}/report` has no defined response. The mockup assumes
   `{criteria: [{lo_id, ac, tr_ref, covered}], critical_aspects: [...], checks: [{name, passed, lo_id}], retries}`.
3. **Section content.** Canvas needs `generated_documents.content`, but
   `GET /projects/{id}/documents` does not return it.
4. **Previews during a run.** `storage_path` is `NOT NULL`, so a section row cannot exist
   before export. Canvas therefore stays empty until the end, and live progress counts LOs
   that passed the validator, times four.
5. **Second LO set.** `USER_FLOWS.md` §4 lets a returning trainer skip parsing. The only
   way to start a job is `/parse`, which stops at review again.
6. **Information Sheet count.** `CBC_DOMAIN_RULES.md` §5 says one per topic. `PRD.md` §4
   counts one per LO. The mockup follows the PRD and puts the topics in one sheet.
7. **Fixing a bad match.** `/resume` accepts only `uc_id` and `lo_ids`, so an unmatched
   row can be shown but not corrected. The trainer has to replace the source file.
8. **Tenancy.** `projects` has no owner or institution column. The account bar needs users,
   institutions, a membership table holding the role, `projects.institution_id`, and an
   access check on every endpoint. It also needs a decision on what each role may do.

## 8. Mock data

The unit, its four elements, all 19 performance criteria and the critical aspects are
from `reference/TR-Organic-Agriculture-Production.pdf`, PDF pages 32 to 34. The CBC
wording, Session Plan topics, timings, file sizes other than the TR's, the other
projects, the person and both institutions are invented. Only LO-2 has full section text.

File pickers, search and downloads are simulated.
