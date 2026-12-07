---
name: anonymise
description: Pseudonymise the keyframes extracted from workshop recordings (real names, numbers, IBANs on screen replaced by coherent fictitious values) and anonymise transcripts, so that analysis material can be shared or committed. Use when the user asks to anonymise, pseudonymise, blur or clean frames, screenshots or transcripts, before sharing or publishing anything derived from recordings, when the plugin guard refuses a commit or a publication, or when mission.yaml makes it mandatory.
argument-hint: "<workshop folder | all> [frames] [transcripts]"
---

# Anonymise workshop material

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first.

## When

| Situation (mission.yaml) | Frames | Transcripts |
|---|---|---|
| `audience` is not `internal`, or `publish: true`, or frames / transcripts are to be committed or sent to anyone | **mandatory**, before the sharing step | **mandatory** |
| internal only, nothing leaves the machine | **strongly recommended**: say why once (a laptop gets lost, a folder gets zipped and mailed, a repository gets shared later) and do it unless the user declines | recommended |
| `pseudonymise_frames: always` / `never` | as set | as set (`anonymise_transcripts`) |

Deliverables never embed keyframes anyway (screens are reconstructed with fictitious data). This skill
protects the *analysis material* itself.

Values are **replaced**, not just hidden: the same person or number gets the same fictitious value in every
frame and in the transcripts, so the material stays readable and coherent.

Everything that contains a real value (OCR text, untouched frames, mappings, reports) lives in the mission's
private folder outside the project: `PY "${CLAUDE_PLUGIN_ROOT}/scripts/pseudonymise_frames.py" where`.
Nothing from there is ever copied into the project, quoted in the conversation or in a report.

## Transcripts first (they give the mapping the frames reuse)

1. Read the transcript and list personal data of people who are **not** staff of the client or of the
   visiting team: names of customers and third parties, numbers of contracts / claims / accounts, addresses,
   dates of birth. Spoken numbers are often split or misheard: list the variants.
2. Write `<private folder>/anonymisation/<workshop id>.json` - a list of
   `{"real": "...", "fake": "...", "kind": "name|number|date|address|email|phone|iban|other", "context": "optional regex"}`.
   Reuse the fakes of the other workshops' mappings for the same person or number.
3. `PY "${CLAUDE_PLUGIN_ROOT}/scripts/anonymise_transcript.py" "<workshop>" "<mapping>" --dry`, read the counts, then without `--dry`.
   It rewrites the source transcript and the derived files in place. Tell the user once that the source
   file is modified (keep an untouched copy outside the project if they need one).
4. Analyses already written (`process-map.md` ...) must not contain these values in the first place; check
   with the scan below.

## Frames

Needs `setup_env.py --with ocr`. Per workshop:

1. `PY "${CLAUDE_PLUGIN_ROOT}/scripts/ocr_frames.py" "<workshop id>"` (background; 3 to 5 s per frame).
2. Delegate the review to one `frame-pseudonymiser` sub-agent per workshop (they read every frame, which
   must not fill the main context). Give it: the workshop id, the mission folder, PY, the plugin root, the two
   sides' labels and the kinds of personal data expected in this business. Its instructions are in
   `${CLAUDE_PLUGIN_ROOT}/skills/anonymise/references/frames-brief.md`; without sub-agents, follow that
   brief yourself, one workshop at a time.
3. The agent ends with `pseudonymise_frames.py check <workshop id>`. Result:
   - nothing left -> the marker `_analysis/frames/.pseudonymised` says checked and clean;
   - something left that is a false positive (a product code, a public number) -> add it to `keep` and re-run;
   - a residue a human accepts after looking -> `check <workshop id> --accept-remaining`, only on the user's
     explicit word.
4. Look yourself at three frames picked at random among the busiest ones (the report lists replacements per
   frame): a second pair of eyes is cheap here.

Re-extracting the frames (`media_pipeline.py --force frames`) restores real screens and removes the marker:
pseudonymise again.

## Final scan (before anything is shared)

`PY "${CLAUDE_PLUGIN_ROOT}/scripts/pii_scan.py"` scans the deliverables folder and the store for patterns (e-mail, IBAN, long
numbers, internal URLs, dates of birth) and for every real value of the mappings. Zero hits expected; each
hit is either fixed or shown to be fictitious (add the marker to `<private folder>/anonymisation/fictitious.txt`).
The scan is a safety net, not a proof.

## The guard

The plugin blocks `git commit` and MCP calls that include a recording, a voice extract, or a keyframe of a
workshop whose marker is not clean, and blocks artifact publication when `publish: false`. A denial is a
signal to run this skill or to leave the file out - never to rename, re-encode or otherwise route around it.

## Report

Per workshop, without quoting any real value: entries by kind, regions blurred, frames changed, kinds of
screens that held personal data, doubtful cases by frame name and position, result of the check and of the scan.
