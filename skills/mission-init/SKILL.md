---
name: mission-init
description: Set up a folder of recorded business workshops as a workshop-insights mission - mission.yaml, shared context (participants, glossary, agenda), knowledge store, .gitignore and environment check. Use at the start of a mission, when the user says "set up / initialise / start the mission", drops transcripts or recordings in a folder and wants them analysed, or when another skill finds no mission.yaml.
argument-hint: "[mission folder]"
---

# Mission set-up

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first.

**Goal**: a mission folder ready for the other skills, with as few questions to the user as possible.

## 1. Look before asking

- List the folder: sub-folders with transcripts (`.docx .vtt .srt .txt`) or recordings (video or audio) are
  workshops. Files lying at the root: propose one folder per session, named `<date>_<time>_<subject>` when a
  date is known (from the file name or its metadata), else `<nn>_<subject>`. Move files only after the user agrees.
- Read anything that describes the mission: an agenda (image, PDF, e-mail, calendar export), a brief, a
  list of participants. An agenda is optional: many missions have none in advance.
- If `mission.yaml` already exists, do not overwrite it: complete what is missing and report.

## 2. Settle the settings (one round of questions at most)

Copy `${CLAUDE_PLUGIN_ROOT}/templates/mission.yaml` to the mission folder and fill it. Infer what you can;
ask (AskUserQuestion, one call) only what changes the work and cannot be inferred:

1. **Layers**: as-is only, as-is + issues, or up to use cases - and for use cases, the lens (`use_case_lens`).
2. **Audience and publication**: internal only, shared with the client, or wider; may the report be published
   as a private claude.ai artifact (`publish`)? If the audience is not internal or `publish` is true, say that
   keyframes and transcripts will be pseudonymised before anything is shared (`pseudonymise_frames: auto`).
   If internal only, pseudonymisation stays strongly recommended: say so once, do not insist.
3. **Voices**: off by default. Offer `voices: true` when sessions were recorded with one room microphone
   (the meeting tool then labels everything with one name) and the user cares about who said what; give the
   cost (0.5x to 1x the duration of each recording, about 600 MB of models). `voiceprints` only if they want
   voices recognised from one workshop to the next.

Languages: leave `working_language: en` and `deliverable_language: auto` unless the user says otherwise.
Names of the two sides: use the client's name and the visiting team's name if known.

## 3. Create the skeleton

- `_context/participants.md` - table `Name | Side | Role | Scope | How to recognise | Status` (status
  `to confirm` until the user validates). Fill from what you read; never guess.
- `_context/glossary.md` - header, the line `ASR-HINTS: <comma-separated proper nouns, tool and product names>`
  (used by the speech model), then tables `Term | Meaning | Seen transcribed as | Status`.
- `_context/agenda.md` - only if an agenda exists: `Slot | Subject | Planned presenter | Workshop folder`.
  The planned presenter is a hint, not a proof.
- `_context/process-index.md` - table of workshops (id -> folder) and empty table
  `Process | Workshop(s) | Detail | Main gaps`.
- `PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" init` - empty knowledge store.
- `.gitignore`: append the content of `${CLAUDE_PLUGIN_ROOT}/templates/mission.gitignore` (create the file if
  absent, never drop existing lines). If the folder is not a git repository, propose `git init`, do not do it unasked.
- `PROGRESS.md` - table of workshops x steps (extract, media, analysis, context updated), all empty.

## 4. Environment

Run `setup_env.py --check`. Install only what the settings need (`--with frames` when a video exists and
`keyframes: true`; `--with voices` when `voices: true`; `--with ocr` when frames will be pseudonymised).
Tell the user the download size before starting a large one.

## 5. Report

In the user's language, short: workshops found (count, total duration if known, languages), settings chosen
and why, what is missing (no transcript for X, no recording for Y), and the next step
(`/workshop-insights:run` for everything, or `/workshop-insights:analyse-workshop <folder>` for one).
