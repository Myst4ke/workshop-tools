---
name: analyse-workshop
description: Analyse one recorded business workshop (transcript, video and/or audio) into a sourced as-is process map with speaker attribution and, when there is a video, notes on what was shown on screen. Use when the user asks to analyse, summarise, map or exploit a workshop, a transcript, a meeting recording or a video, to know who said what, or names a workshop folder. "all" processes every workshop not analysed yet.
argument-hint: "<workshop folder | all> [--voices] [--no-frames]"
---

# Analyse a workshop

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first (folders, PY, languages, traceability, personal data).
No `mission.yaml` in the folder or its parents: run the `mission-init` skill first.

**Input**: a workshop folder. **Output** in `<workshop>/_analysis/`, in the working language:
`transcript.txt`, `speakers.md`, `process-map.md`, and with a video `visual-notes.md` + `frame-notes.md`.
**Scope**: as-is only. What was said and shown, nothing else: no recommendation, no use case, even when the
mission's layers go further (that is the `synthesise` skill, later, from the store).

With several workshops ("all"): the mechanical steps (1-2) run through the queue of the `run` skill; then
launch one `workshop-analyst` sub-agent per workshop for steps 3-6, a few at a time, and do step 7 yourself
after each one returns (the shared context files must not be edited by several agents at once).

## 1. What is there

| Found | Path |
|---|---|
| transcript only | steps 1, 3-7 |
| transcript + video | all steps; keyframes by default (`keyframes: true`) |
| transcript + audio | as transcript only, plus voices if enabled |
| recording without transcript | needs `--voices`: the local speech-to-text becomes the text (`asr_diarized.txt`); say that its quality is below a meeting-tool transcript |

`PY "${CLAUDE_PLUGIN_ROOT}/scripts/extract_transcript.py" "<workshop>"` writes `transcript.txt` (lines
`L001 | text`, the traceability reference) and prints the mode and the languages. Read the `languages=` line:
it drives everything that follows.

A note left by the user in the workshop folder (`README.md`, `NOTES.md`, `notes.txt`) is an instruction about
that session (a break to ignore, languages used, who was there): read it first and follow it. It is not a
transcript; mention in the workshop card what it changed.

## 2. Recording (when there is one)

Read `${CLAUDE_PLUGIN_ROOT}/skills/analyse-workshop/references/media.md` before the first run of a session.

- **Light profile (default)**: `PY "${CLAUDE_PLUGIN_ROOT}/scripts/media_pipeline.py" "<workshop>" [--interval N]`
  -> keyframes of the stable scenes and `media_index.md` (scene table: time, keyframe, transcript lines).
- **Voices (optional, `voices: true` or `--voices`)**: add `--voices --num-speakers N` -> acoustic voice
  detection, audio alignment, `transcript_diarized.txt` with `[S#]` voice tags. Long: run in the background
  and go on with step 3 on what is available; one recording at a time.
  Then name the voices: the `name-voices` skill (the user listens to short extracts), or from the text (step 3A).

Quality control (read `media_index.md`): one keyframe only = audio-only recording, skip step 5 and say so;
line timing "proportional estimate" = scene-to-line links are rough, widen the line ranges you give to the
frame analysts; alignment coverage under 50 % = the transcript does not match the recording, see the reference.

## 3. Speakers

Read once: `_context/participants.md`, `_context/glossary.md`, `_context/agenda.md` if present.
Read the transcript in one pass (`transcript_diarized.txt` when it exists, instead of `transcript.txt`).
Never rewrite the transcript.

Follow `${CLAUDE_PLUGIN_ROOT}/skills/analyse-workshop/references/speaker-attribution.md` (case A acoustic
tags, case B multi-speaker labels, case C single microphone inferred). Write `speakers.md`:
method used, share of ranges in confidence H / M / L, then

`| Lines | Speaker | Side | Conf. | Evidence |` - one row per range dominated by one speaker.

## 4. `process-map.md`

Follow `${CLAUDE_PLUGIN_ROOT}/skills/analyse-workshop/references/process-map.md` (nine sections, writing rules).

**Completeness pass (do not skip).** A map that reads well can still have dropped things. Once it is written,
go through the transcript a second time, start to end, with only this question: is each of these in the map?
every figure said (in section 7, written in digits even when said in words: "eighty" -> 80); every tool,
file or mailbox named; every question asked by the visiting side and the answer it got, including "no
answer"; every statement about capacity, workload, backlog or a planned change; every "it depends" and
every exception. Add what is missing **in the section where it belongs** (a row, a variant, a line of the
register): no appended list of questions and answers, no second telling of something already in the map.
State in the workshop card: "completeness pass done, n additions".
A fact is written once, in its section, and referred to elsewhere by a few words. As an order of size, a
one-hour session gives 4,000 to 6,000 words; well beyond that, look for repetition before adding.

## 5. Keyframes (video only)

Never read all images in the main context. Split the keyframes of `media_index.md` in batches of 8 to 10
consecutive frames and launch one `frame-analyst` sub-agent per batch, in parallel. Give each: image paths,
for each its time window and transcript line range (table "Scenes"), the path of the transcript, the path of
the glossary, the working language.

Their reports may quote real personal data seen on screen. Before writing anything: keep structure, labels
and rules; drop every value (conventions, section 6).
- `frame-notes.md`: the cleaned notes, one block per keyframe.
- `visual-notes.md`: one entry per scene - time, keyframe, type of screen, what is shown, matching lines,
  speaker, what the image **adds** to the speech. Unless the line timing of `media_index.md` is an audio
  alignment, its line ranges are estimates that drift: give the lines where the screen is actually talked
  about (found by content: a label read aloud, a figure, "here you see"), not the range copied from the index.
- Update `process-map.md`: screens and fields per step, diagrams and slides reproduced as structure,
  `[kf_012]` next to `[Lxxx]`.

## 6. Open questions

Every gap, contradiction, doubtful term, name to confirm or figure heard two ways goes to the mission's
register, not only into section 8 of the map:
`PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" q add --text "..." --kind gap|contradiction|figure|name|term|scope --workshop <id> --refs "L045-L052" --for "<who can answer>" --blocks "<what it conditions>"`
Before adding, `q list --open`: a question already raised by another workshop is raised again with the same
wording (the register records the event instead of duplicating). If this workshop answers an open question
of another one, record it: `q answer <id> --text "..." --source "<workshop id> [Lxxx]"`.

The register is what gets sent to people: keep it to what someone must answer. **Aim at eight to twelve
questions per workshop**, the ones that condition a process, a link between tools, a rule or a sizing figure.

- One question per subject: who owns a tool, what feeds it and what it feeds is ONE question per tool.
- Stays in the map and does not go to the register: a word you could not make out (section 9), a small
  discrepancy that changes nothing, a check you can do yourself (a computation, a look at another keyframe,
  a term the next lines explain). Do the check instead of asking.
- At most one `term` question per workshop gathers the unintelligible words that hide a fact, with their lines.
- Every question carries its lines (`--refs`); the script refuses a question without a source and one that
  looks like an open question (raise that one again with its exact text, or `--new` if it truly differs).
- Questions to the mission team itself (who was in the room, name of a colleague) are `name` questions,
  two or three at most.

Do not raise what the session itself answers: a spelling shown on a screen, a term explained ten lines later.
Always raise, when the session leaves them unsaid, the questions the landscape depends on: who owns each
tool, what feeds it and what it feeds, automatically or by hand. `--for` takes one of a short list of
addressees reused across workshops: the mission team, client business (name the team when known), client IT,
client management, a named third party. Do not coin a new addressee per question.

## 7. Capitalise (do not skip)

- `_context/glossary.md`: new terms, new transcription errors, spellings confirmed by a screen, `ASR-HINTS:` line.
- `_context/participants.md`: new people who took part, how to recognise them; `to confirm` until the user
  validates. People merely mentioned follow `staff_naming` (by role with `presenters`); check whether a
  first name is already in the file before adding a line.
- When this workshop settles a spelling or a tool name that earlier maps wrote differently (a screen shows
  it), list it under "Spellings to realign" in the glossary: the consolidation applies it to the earlier maps.
- `_context/process-index.md`: one line per process mapped -> workshop, detail level, gaps.
- `PROGRESS.md`: tick the workshop.

## 8. Report to the user

Five lines, in the user's language: processes mapped; how speakers were attributed and how reliable; what the
video added (frames analysed out of sampled); the three main gaps; names and terms to confirm.
If the attribution was inferred from text on a single-microphone recording, mention once that `--voices`
plus the `name-voices` skill would make it reliable, and what it costs.
