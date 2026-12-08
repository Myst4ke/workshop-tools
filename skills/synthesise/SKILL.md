---
name: synthesise
description: Build the upper layers of a workshop mission from its consolidated knowledge store - a catalogue of issues (pain points with an explicit severity estimate) and, if enabled, use-case proposals with a value / feasibility view and building-block trees. Use when the user asks for the pain points, irritants, problems, the diagnosis, improvement ideas, use cases, opportunities, quick wins or a prioritisation, and the mission's layers allow it.
argument-hint: "[issues | use-cases | all]"
---

# Synthesise: issues, then use cases

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` (section 5, the three layers) and
`${CLAUDE_PLUGIN_ROOT}/references/knowledge-schema.md` first.

Works **from the store only** (`_knowledge/`, layer as-is). If it is empty or stale, run `consolidate` first.
Check `layers` in mission.yaml: build only the active ones. If the user asks for a layer that is not active,
do it and say that mission.yaml should be updated for it to appear in the report (offer to change it).

**Facts that are not settled.** Before writing anything, list the store items with status `inferred` or
`to-confirm` and the open `contradiction` questions (`knowledge.py q list --open`). An issue or a proposal
may rest on one of them, but never silently:

- the issue's `description` states both versions ("handlers re-key policy data by hand [eclaims]; local IT
  says there is no feed at all [it-interview] - open, Q-066") instead of picking one, and its severity is
  capped at 2 until the question is answered (`severity_basis` says so);
- the proposal's `basis` names the question and says what each answer would do to value and feasibility;
  its value is the one that holds under the less favourable answer;
- the question gets the issue or proposal in `--blocks` (`q note` if it already exists), so that the
  register shows what an answer unlocks;
- an issue whose only source is a deduction is `observed / inferred`, severity 1 or 2, and its
  `description` starts by saying so;
- `impact` and `gains` quote only figures of status `stated`, `seen` or `confirmed` whose nature is known.
  A figure `to-confirm` or of unknown nature is not a volume: leave the impact "not quantified" and point to
  its question;
- a link between two systems that is `to-confirm` is drawn and described as such, never as automatic.

The value of this skill is the separation. A reader must always be able to tell what the client said, what
the analyst estimates, and what the analyst proposes.

## Layer `issues`

1. **Collect** every "issue stated" of the process steps, every manual link between systems, every
   workaround, every contradiction that reveals an unclear rule, every wait on a third party. Add what was
   *observed* on screen but not said (a queue counter, a field filled by hand), marked as observed.
2. **Merge** what is the same pain seen from several workshops (one issue, several refs). Do not merge two
   pains because one solution would fix both: that is the next layer's job.
3. **Describe** each: `title` (the pain, not the fix: "Manual indexing of incoming documents", never "Lack of
   automatic indexing", "No shared reporting", "Missing interface": the absence of a solution is not a
   pain - write what people do or suffer because of it), `description` (what happens, in the participants' terms), `impact` (volumes and
   frequency as said, with figure ids), `domain` and `nature` (short keys; choose a handful of each that fit
   this mission and reuse them - they become the filters of the report).
4. **Severity 1-3 is an estimate**, and is labelled as such everywhere. Base it on volume, frequency, and
   customer / compliance / dependency-on-one-person risk, and write the basis in `severity_basis`.
   "Not quantified" is a valid impact; an unquantified issue is rarely a 3, and raises a `figure` question.
5. Ids `<DOMAIN>-<n>`, stable. Link back from process steps (`issues`).

No cause analysis beyond what was said, no solution wording.

## Layer `use-cases`

Lens: `use_case_lens` of mission.yaml (`any`, `data-ai`, `automation`, `process`, `organisation` ...). If it
is `any`, do not default to technology: a rule to write down or a queue to reprioritise is a use case too.

1. **Group issues by lever of solution**, not by process. Aim at eight to fifteen proposals; every issue of
   severity 3 is covered by at least one, or you say why not.
2. For each: `title`, `description` (what it would do, for whom), `issues`, `gains` (tied to figures of the
   store: quote the as-is figure, never an invented benefit or percentage), `dependencies`, `constraints`
   (what the client's IT or organisation said is hard or already planned), `overlap` with projects the
   client announced - to avoid duplicating them.
3. **Value and feasibility (1-5) are indicative**: write in `basis` what each rests on and what would change
   it (real volumes, an IT interview). Feasibility must reflect the constraints stated in the workshops
   (a saturated team, a legacy system nobody wants to touch) more than generic difficulty.
4. **Building blocks**: one tree per foundation that at least two proposals share (a data access, an
   interface, a document pipeline, a rule base ...), so that every proposal appears as a leaf of at least
   one tree; a proposal that needs nothing built first goes under a "no prerequisite" tree. Trees that read
   top-down "what must be built -> intermediate steps -> use cases enabled", each node with a difficulty
   (1-4) and one line of why, each leaf with its use cases, the issues covered and the gains. They show which
   foundation unlocks the most, and which use case is cheap only once something expensive exists.
5. Keep ideas voiced by participants distinguishable: mention in `description` when a proposal started as
   an idea of the session (with its ref).

Every item of this layer is a proposal to challenge. Use that vocabulary; never write "the client must".

## Finish

- `PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" validate` (links issue <-> use case are symmetrical).
- New unknowns found while estimating (a volume, an owner, a constraint) go to the question register with
  `--blocks "<the use case or issue it conditions>"`.
- Report in the user's language: issues by severity and domain, the proposals in one line each, which
  figures are missing to size them, and the reminder that severities and scores are estimates.
