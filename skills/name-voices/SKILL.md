---
name: name-voices
description: Let the user name the voices detected in a workshop recording by listening to short audio extracts ("this one is A, that one is B"), then apply the names to the analysis; optionally remember the voices to recognise them in the next workshops. Use when the user wants to identify or confirm who speaks, says a speaker attribution is wrong or uncertain, asks to hear the voices, or after a run with voice detection that left voices unnamed.
argument-hint: "<workshop folder> [S1=Name|side; S2=...]"
---

# Name the voices by ear

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first.

Needs a workshop processed with voice detection (`_analysis/diarization.json`). If it is missing, explain
that naming by ear needs the `--voices` run of `analyse-workshop` (cost: 0.5x to 1x the recording duration)
and offer to launch it.

## 1. Build the listening page

```
PY "${CLAUDE_PLUGIN_ROOT}/scripts/voices.py" clips "<workshop>" --names "<known participants separated by ;>" --sides "<client_label>,<consultant_label>,other"
```
Take the names from `_context/participants.md` (they feed the autocomplete). The command cuts up to three
extracts of about ten seconds per voice into `_analysis/voices/` and writes `index.html` there. If voice
prints exist for the mission, suggestions are pre-filled (strong ones) or shown as hints (weak ones).

Give the user the full path of the page and tell them, in their language, in three lines: open it in a
browser, play the extracts, type who each voice is (same name twice = same person; leave blank if unknown),
then either copy the result line and paste it in the conversation, or download `voices.json` and say where it is.

The extracts are real voices and may contain personal data: they stay local (git-ignored), never attach,
upload or publish them. Then wait for the user's answer - this is the one step that needs them.

## 2. Apply

```
PY "${CLAUDE_PLUGIN_ROOT}/scripts/voices.py" apply "<workshop>" "S1=Ana Diaz|Client; S2=Ben|Consultant; S5=S1"
PY "${CLAUDE_PLUGIN_ROOT}/scripts/voices.py" apply "<workshop>" --file "<path of the downloaded voices.json>"
```
The user may also just say it in words ("S1 is Ana, S3 too, S2 is Ben from our side"): build the line yourself.
`S5=S1` merges two clusters of one person. Names given here are `confirmed`: they override any name inferred
from the text.

Then propagate, in this workshop only:
- `speakers.md`: voice table and line ranges, confidence `H`, evidence "confirmed by ear".
- `process-map.md`: attribution of quotes and of "said by" in the figures register; the workshop card
  (attribution method: acoustic, voices confirmed by ear).
- `_context/participants.md`: the person, their role, "voice confirmed in <workshop id>"; status `confirmed`.
- Close the matching `name` questions: `knowledge.py q answer <id> --text "..." --by "<user>" --source "by ear"`.
- If the store already holds items of this workshop with a `said_by`, correct them.

A voice the user could not name stays `S# (<side>-?)`.

## 3. Voice prints (optional)

Only when `voiceprints: true` in mission.yaml, or when the user asks. A voice print is biometric data:
it is computed locally by a small speaker model, stored outside the project in the mission's private folder,
never shared, and can be deleted at any time.

- After naming: `voices.py enroll "<workshop>"` (or `apply ... --enroll`).
- On the next workshops: `voices.py match "<workshop>"` prints suggestions; `clips` shows them on the page.
  A suggestion is a hint, **not** an identification: only "strong" ones may be used to pre-name a voice with
  confidence `M` and evidence "voice print, to confirm"; the user confirms by ear. Room, microphone and a cold
  change a voice enough to mislead the model.
- Deleting: `voices.py forget [--name "..."]`. Offer it at the end of the mission.

## 4. Report

Two lines: voices named / total, merges, what changed in the analysis; voices still unknown.
