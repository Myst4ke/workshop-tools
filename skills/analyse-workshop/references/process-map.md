# `process-map.md` - structure and writing rules

Written in the working language. As-is only. This file is the reference of the workshop: the consolidation
reads it, not the transcript.

## Sections

1. **Workshop card** - date, duration, source files, participants, languages spoken, attribution method and
   its reliability, limits (truncated transcript, audio only, passages in another language, timing quality).
2. **Scope & context** - five lines at most.
3. **Process maps** - one block per process discussed: trigger, outcome, then

   `| Step | Actor / team | System | Input -> Output | Rules & controls | Volumes / SLA | Issues stated | Ref |`

   then variants and exceptions (by product, portfolio, country, channel ...) and handoffs.
   When a screen was shown for a step: the screen name, the fields used, `[kf_xxx]`.
4. **Organisation & roles** - teams, headcount, split of tasks.
5. **Systems & data flows** - tool, role, what it holds and does not hold, interfaces
   (automatic: API, file, link; manual: re-keying, copy-paste, e-mail, spreadsheet).
6. **Business rules & definitions** - rules stated, business vocabulary.
7. **Figures register** - `| Figure | What it measures | Said by | Ref | Confidence |`.
   Every figure of the transcript and every figure read on a screen (mark those `seen`).
   A number read on a screen enters the register as a measure only after a coherence check, written in the
   row: does the transcript say what it is; do the parts add up to the total shown; does it move between
   frames as a stock would; is its size plausible beside the other figures of the session (a family of
   documents cannot hold 2 items when the stock shown is thousands). A number that fails or cannot be
   checked is recorded as `seen, nature unknown (identifier?)`, confidence L, with a `figure` question: it
   is not a volume and nothing may be sized on it.
8. **Gaps & contradictions** - steps not described, statements that disagree (inside the workshop or with
   another one), points to confirm. Each one is also raised in the question register.
9. **Transcription doubts** - terms probably mis-transcribed and the proposed reading.

Optional, clearly labelled, never elaborated: **Ideas voiced in the session** (who, what, ref).

## Writing rules

- Every statement carries its reference `[Lxxx]`; every quote is verbatim, attributed, with its confidence.
- Separate **stated** from **inferred**: prefix deductions with `Inferred:`. Two cases are deductions even
  though a line number can be cited, and they are where wrong facts come from:
  - **the sentence does not name what it is about** ("that was for ...", "it migrated here after"): choosing
    the tool, team or product it refers to is your reading. Write `Inferred:`, give the other possible
    reading, raise a `term` or `gap` question;
  - **an extension of what was said** ("others do the control" becomes "the experienced ones do the control
    queue"): keep to the words, or mark the extension.
- Separate **stated by the client** from **relayed**: when the visiting side describes the client's
  operations (something heard in another session, a rephrasing, an assumption put as a question), prefix with
  `Relayed:` unless a client-side speaker confirms it in the following lines (then cite the confirmation).
  A relayed statement never fills a rule, a system property or a figure on its own: it goes to section 8.
- One table row per step. Never pack several steps in one cell; variants with their own steps get their own
  numbered table.
- One tool = one row in section 5, whatever the number of names it was given in the session; the other
  names go to section 9.
- A tool only used to run the session (screen translation, an assistant, a remote session) is listed in
  section 5 with the role "session tool", so that it is not taken for a tool of the process.
- "Issues stated" are the participants' words about their pain points, reported as their statements.
  No severity, no cause analysis, no solution here.
- Figures: copy as said. If the sentence is ambiguous ("4020 is temporary disability, 40%"), report the
  ambiguity instead of deciding.
- Describe a diagram or a slide by its structure (boxes, arrows, rows, columns), not by its look.
- No personal data of end customers: describe the field, not the value. No amount or date of a real case.
- Staff naming follows `staff_naming` of mission.yaml.
- Keep it dense: tables over prose. A two-hour workshop usually gives 150 to 300 lines.
