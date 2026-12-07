# workshop-insights - shared conventions

Read once per session. Every skill of the plugin relies on this page.

## 1. Folders

```
<mission folder>/                      the project the user works in
  mission.yaml                         settings of the mission (see templates/mission.yaml)
  <workshop folder>/                   one per session; holds the transcript and/or the recording
    _analysis/                         transcript.txt, speakers.md, process-map.md, visual-notes.md,
                                       frame-notes.md, media_index.md, frames/, voices/, voices.json ...
  _context/                            working memory shared by all workshops:
                                       glossary.md, participants.md, agenda.md (if any), process-index.md, queue.log
  _knowledge/                          consolidated store (JSON), the single source of every deliverable
  QUESTIONS.md  DECISIONS.md  PROGRESS.md
  <deliverables_dir>/                  report/, registers/, screens/
```

Workshop id = the subject part of the folder name (`2026-11-30_14h05_claim-opening` -> `claim-opening`);
if the folder has no date prefix, the folder name itself. Use that id everywhere.

Private data (real values of personal data, untouched keyframes, voice prints, mappings) live OUTSIDE the
project in `<data home>/missions/<mission id>/`. Never copy anything from there into the project.

## 2. Running the scripts

All scripts are in `${CLAUDE_PLUGIN_ROOT}/scripts/`. Run them from the mission folder.

1. Find any Python 3.10+ (`python3`, `python`, or `py -3` on Windows). No admin rights are ever needed:
   if none exists, propose a user-level install (Windows: `winget install --scope user Python.Python.3.13`).
2. `<any python> "${CLAUDE_PLUGIN_ROOT}/scripts/setup_env.py" --check` shows what is installed;
   `... setup_env.py [--with frames|voices|ocr]` installs what a step needs (user level, in the data home).
3. `... setup_env.py --python` prints the interpreter of the environment: call it **PY** and use it for
   every other script. `extract_transcript.py`, `knowledge.py`, `guard.py` are standard-library only and
   also run with any Python.

Long runs (media pipeline with voices, OCR) go in the background; never run two recordings at once.

## 3. Languages

- Skills, file names, ids and JSON keys are English.
- **Working files** (`_analysis`, `_context`, `_knowledge`): `working_language` of mission.yaml (default `en`),
  whatever language the workshop was held in. One working language per mission, so that workshops compare.
- **Quotes** stay verbatim in the language spoken, followed by a translation when it differs from the working language.
- **Deliverables and replies to the user**: `deliverable_language`; `auto` means the language the user writes in.
- Never translate product names, tool names, screen labels, team names: keep them as said or shown.
- Workshops may be held in any language, or several. Check the `languages=` line of the extractor on every
  workshop; a transcription tool set to one language renders other languages as gibberish (see the media reference).

## 4. Traceability (non negotiable)

- Every statement carries its source: `[L045]` or `[L045-L052]` (transcript lines), `[kf_012]` (keyframe).
  A reference to ANOTHER workshop carries its id inside the brackets: `[eclaims L255-L261]`, `[eclaims kf_010]`.
  In the store: `"refs": [{"w": "<workshop id>", "lines": "L045-L052", "frames": ["kf_012"]}]`.
- Status of a fact: `stated` (said), `seen` (shown on screen), `inferred` (deduced: prefix the sentence with
  `Inferred:`), `to-confirm`, `confirmed` (validated by the user or seen written).
- Figures are copied as said. An ambiguous figure is reported as ambiguous, never resolved by guessing.
  Two figures that disagree are both kept and linked (`contradicts`), and a question is raised.
- Never invent a name, a step, a tool, a figure. An unknown speaker stays `<side>-?`.

## 5. The three layers

| Layer | Contains | Nature | Wording |
|---|---|---|---|
| `as-is` | processes, systems, organisation, rules, figures | sourced facts | "X does Y in tool Z [L..]" |
| `issues` | pain points | stated by participants or observed; **severity is an estimate** | say what the estimate rests on |
| `use-cases` | use cases, value / feasibility, building blocks | **proposals** of the analyst | "proposal", "to challenge" |

`layers` in mission.yaml says which are active. Never let a higher layer leak into a lower one: no
recommendation in a process map, no solution in an issue. An idea voiced by a participant during a workshop
is as-is material ("idea voiced in the session"), not a use case, until the use-cases layer picks it up.

## 6. Personal data

- Never copy personal data of customers, patients, insured persons, callers ... into any file of the
  project: no names, contract / claim / account numbers, IBAN, e-mail, phone, address, individual amounts
  or dates of a real case. Describe the field, not its value.
- Staff of the client: follow `staff_naming` (default: people who presented are named with their role,
  people merely mentioned are designated by role).
- Keyframes show real screens: they stay in `_analysis/frames/`, are never embedded in a deliverable and
  are not committed or published unless pseudonymised and checked (the anonymise skill). The plugin guard
  enforces this for commits and publications; do not work around a guard denial.
- Screens in deliverables are **reconstructed** mock-ups with fictitious, coherent data, labelled as such.
- Reports of sub-agents that looked at frames may quote real values: keep the structure, labels and rules,
  drop the values before writing anything down.

## 7. Open questions and decisions

Anything that needs a human (a name to confirm, a contradiction, a gap, a choice) becomes an open question
in the store, through `knowledge.py q add` (never by editing JSON or QUESTIONS.md by hand): questions are
global to the mission and historised. Do not stop the work to ask, unless the next step would be wasted.
Answers given by the user are recorded with `q answer`, and decisions that change how things are written go
to `DECISIONS.md` / `decisions.json`, then are applied everywhere (the questions skill).
