# workshop-insights

A Claude Code plugin that turns recorded business workshops (transcripts, videos, audio) into sourced
process maps, a historised register of open questions, and an interactive assessment report.

Built for consultants who spend days in workshops with business teams and then need to understand - and
explain - how the organisation really works.

## What it does

```
transcripts + recordings
   │  mission-init        settings, shared context, environment
   ▼
per workshop  ── analyse-workshop ──  speakers.md · process-map.md · visual-notes.md   (as-is, every line sourced)
   │             name-voices           the user names detected voices by ear             (optional)
   │             anonymise             frames and transcripts pseudonymised              (before any sharing)
   ▼
knowledge store ── consolidate ──      processes · systems · organisation · rules · figures · coverage
   │               synthesise          issues (severity = estimate) · use cases · building blocks   (optional layers)
   ▼
deliverables ── report ──              interactive HTML assessment report
                deliverables           registers (xlsx / md) · reconstructed screens (fictitious data)
across all ──── questions ──           one global, historised register of open questions and decisions
                run                    the whole pipeline, unattended
```

Principles:

- **Traceable.** Every statement points to transcript lines `[L045]` or a keyframe `[kf_012]`.
- **Three separable layers.** `as-is` (facts) / `issues` (pain points, severity is an estimate) /
  `use-cases` (proposals). Choose per mission how far to go; a layer never leaks into the one below.
- **Local media processing.** Audio, images and voice models run on the machine. Nothing is uploaded.
- **Confidential by default.** Recordings, voice extracts and raw keyframes never reach git or a
  publication: a guard hook checks. Screens in deliverables are reconstructed with fictitious data.
- **Any language.** Workshops can be held in any language or several; working files default to English;
  deliverables follow the language you write in.
- **No admin rights.** Everything installs at user level.

## Install

```
claude plugin marketplace add https://github.com/Myst4ke/workshop-tools.git
claude plugin install workshop-insights@workshop-tools
```
(in a session: `/plugin marketplace add ...`, then `/plugin install workshop-insights@workshop-tools`).

Requirements: Python 3.10+ available as `python3`, `python` or `py`. The first skill that needs it creates a
private environment in the user data folder (`setup_env.py`); optional parts are downloaded only when used:

| Part | For | Size |
|---|---|---|
| base | registers, .docx handling | small |
| frames | keyframes from videos | ~150 MB |
| voices | acoustic voice detection, audio alignment, voice prints | ~600 MB |
| ocr | pseudonymising keyframes | ~250 MB |

## Use

Put each session in its own folder (transcript and/or recording), open Claude Code in the parent folder:

| Say | Skill |
|---|---|
| "Set up this mission" | `/workshop-insights:mission-init` |
| "Analyse the claims workshop" | `/workshop-insights:analyse-workshop <folder>` |
| "Let me name the voices" | `/workshop-insights:name-voices <folder>` |
| "Anonymise the frames" | `/workshop-insights:anonymise <folder or all>` |
| "Give me the overall picture" | `/workshop-insights:consolidate` |
| "What are the pain points / use cases?" | `/workshop-insights:synthesise` |
| "Build the report" | `/workshop-insights:report` |
| "Export the registers / the screens" | `/workshop-insights:deliverables` |
| "What is still open?" / "Here are the answers" | `/workshop-insights:questions` |
| "Process everything" | `/workshop-insights:run` |

Inputs: transcripts `.docx` (Teams), `.vtt`, `.srt`, `.txt`; recordings `.mp4 .mkv .mov .webm .m4v .avi`
and audio `.m4a .mp3 .wav .ogg .flac`. A recording without transcript works with voice detection enabled.

### Settings (`mission.yaml`)

Created by `mission-init` from `templates/mission.yaml`. The ones that matter:

| Key | Default | Meaning |
|---|---|---|
| `layers` | `as-is, issues, use-cases` | how far the synthesis goes |
| `voices` | `false` | acoustic voice detection: much better "who said what", 0.5x-1x the recording time |
| `voiceprints` | `false` | recognise named voices in later workshops (biometric, stored outside the project) |
| `audience` / `publish` | `internal` / `false` | who will see the deliverables; whether the report may be published as an artifact |
| `pseudonymise_frames` | `auto` | mandatory as soon as anything is shared, strongly recommended otherwise |
| `working_language` / `deliverable_language` | `en` / `auto` | analysis files / deliverables |

## Where things live

- In the mission folder: `<workshop>/_analysis/`, `_context/`, `_knowledge/`, `QUESTIONS.md`,
  `DECISIONS.md`, `PROGRESS.md`, `deliverables/`.
- Outside any repository, in the user data folder (`%LOCALAPPDATA%\workshop-insights`,
  `~/Library/Application Support/workshop-insights`, `~/.local/share/workshop-insights`, or
  `$WORKSHOP_INSIGHTS_HOME`): the Python environment, models, media cache, and per mission the private
  data - real values of the pseudonymisation mappings, untouched keyframes, voice prints.

## Repository layout

```
.claude-plugin/     plugin.json, marketplace.json
skills/             one folder per skill (SKILL.md + references / assets)
agents/             frame-analyst, workshop-analyst, frame-pseudonymiser, report-verifier
hooks/hooks.json    PreToolUse guard (scripts/guard.py)
scripts/            Python tools (portable, user level)
references/         conventions.md, knowledge-schema.md - shared by all skills
templates/          mission.yaml, mission.gitignore
```

## Limits to know

- One room microphone: voice detection confuses close voices and overlapping speech; boundaries are
  accurate to about two seconds. Naming by ear fixes names, not boundaries.
- A meeting tool transcribes in one configured language: passages in another language come out as noise
  and are recovered only by the local speech-to-text (`voices`).
- Pseudonymisation relies on OCR plus a reviewing agent that looks at every frame; the final check is a
  safety net, not a proof. A human should look before material leaves the team.
- The guard fails open (it never blocks when it cannot decide) and needs a shell that can run Python.
- Severity, value, feasibility and difficulty are the analyst's estimates. The report says so; so should you.
