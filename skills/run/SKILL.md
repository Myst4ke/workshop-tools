---
name: run
description: Run the whole workshop-insights pipeline autonomously on a mission folder - process every recording in a background queue, analyse each workshop, consolidate, synthesise the enabled layers, build the report and the other deliverables, without interrupting the user (doubts go to the open-question register). Use when the user asks to process everything, run the full pipeline, "do the whole mission", work unattended or overnight, resume an interrupted run, or asks where the run stands.
argument-hint: "[status | resume | until <step>]"
---

# Run the mission end to end

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first. No `mission.yaml`: run `mission-init` (its one
round of questions is the only planned interruption of the whole run).

**Principle**: work without asking. Every doubt becomes an open question (`knowledge.py q add`), every
choice you make without validation is written in `PROGRESS.md` under "Choices made without validation" so
the user can overturn it. Stop only for what cannot be decided for them: naming voices by ear, publishing,
an action the guard refused, a change of the mission's settings.

`PROGRESS.md` is the state of the run: a table of workshops x steps and a table of deliverables, updated
after every step. `status` = read it and summarise. `resume` = read it, check the queue, continue at the
first step not done. Never redo a step whose output exists unless its inputs changed.

## Steps

1. **Queue the recordings** (skip if there is none).
   `PY "${CLAUDE_PLUGIN_ROOT}/scripts/queue_run.py" [--voices] --items "<folder>|<speakers>|<language>;..." --detach`
   - `--voices` only if mission.yaml says `voices: true`; speakers from `participants.md` or `default_speakers`.
   - Detached: it survives the session. Progress in `_context/queue.log`; `queue_run.py --status` summarises.
     Pass 1 (transcripts + keyframes of every workshop) is fast; pass 2 (voices) takes 0.5x to 1x the total
     duration, one recording at a time. Never start a second queue while one runs.
   - Do not poll in a tight loop. Work on what is ready; if nothing is, check back every few minutes
     (a long sleep in the background, or a scheduled wake-up when available).
2. **Analyse each workshop** as soon as its inputs are ready (`analyse-workshop`): transcript-only analysis
   can start at once; frames after pass 1; with voices, wait for that workshop's `transcript_diarized.txt`
   before attributing speakers (or attribute from text now and correct later - say which in `PROGRESS.md`).
   One `workshop-analyst` sub-agent per workshop, three or four at a time; chronological order, because
   later sessions rely on vocabulary introduced earlier. After each: update `_context/` yourself, tick `PROGRESS.md`.
3. **Voices left unnamed** (voices mode): do not block. Raise `name` questions, continue with `S# (<side>-?)`,
   and prepare the listening pages (`voices.py clips`) so the user can settle them in two minutes later
   (`name-voices`). With `voiceprints: true`, run `voices.py match` on each new workshop.
4. **Pseudonymise** when mission.yaml makes it mandatory (see the `anonymise` skill's table), before
   step 8 at the latest; when only recommended, do it while the queue runs unless the user declined.
5. **Consolidate** (`consolidate`) once all available workshops are analysed.
6. **Synthesise** the active layers (`synthesise`).
7. **Deliverables**: `report`, then `deliverables` (registers, reconstructed screens) as enabled.
8. **Checks before handing over**: `knowledge.py validate` clean; `pii_scan.py` zero hits; the report
   verified by the `report-verifier` agent; `QUESTIONS.md` rendered.
9. **Hand-over message**, in the user's language: what was produced (full paths or link), what was not and
   why, the choices made without validation, the number of open questions and the five that matter most,
   how to answer them (`/workshop-insights:questions`), and what answering would change.

`until <step>` stops after that step (e.g. `until consolidate` at the end of the workshops' day, before any
synthesis).

## Incremental use

New workshops arrive during the mission: re-run. Steps 1-2 touch only the new folders; `consolidate
--update <workshop id>` merges them; synthesis and report are refreshed from the store. Answers from the user
in between go through the `questions` skill and are applied before the next refresh.

## When something fails

- The queue stopped (no `QUEUE END`, no pipeline process alive): restart it with the same items; cached
  steps are skipped.
- A recording fails repeatedly: analyse that workshop from its transcript alone, note it in the workshop
  card and in `PROGRESS.md`, go on.
- A workshop has neither transcript nor recording that can be read: list it as not analysed; do not guess
  its content from the agenda.
- The guard denied a commit or a publication: that is a finding, not an obstacle. Report it and take the
  path it names (pseudonymise, leave out, or ask about `publish`).
