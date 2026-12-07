---
name: report
description: Produce the main deliverable of a workshop mission - an interactive, single-page HTML assessment report (context, key figures, application landscape with diagram, macro-processes, and depending on the mission's layers a filterable issue catalogue, use-case proposals with a value / feasibility matrix, building-block trees, constraints, open questions) built from the knowledge store. Use when the user asks for the report, the assessment, the synthesis page, the wrap-up, the debrief, the "bilan", a support for the internal or client restitution meeting, or to refresh it after answers or new workshops.
argument-hint: "[--layers as-is,issues,use-cases] [--audience internal|client] [--refresh]"
---

# The assessment report

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first, then
`${CLAUDE_PLUGIN_ROOT}/skills/report/references/section-catalogue.md` (what the report may contain, what
is fixed and what is free).

**Source**: the knowledge store only. If `knowledge.py validate` has errors, fix them first; if the store
is stale (workshops analysed since the last consolidation, answers not applied), update it first.
**Output**: `<deliverables_dir>/report/index.html`, one self-contained file, in the deliverable language.

The report is a working document for a meeting where people decide what to do next. It must let someone
who attended nothing understand how the organisation works, and let someone who attended everything find
any fact and its source in seconds. It is not a slide deck and not a transcript of the store.

## 1. Decide the content (before writing)

- **Layers**: `--layers`, else mission.yaml. Sections of inactive layers do not exist in the page - not
  hidden, absent. A report limited to `as-is` contains no judgement at all.
- **Audience**: an `internal` report may show severity estimates, proposals and the list of things to obtain
  from the client; a `client` report needs the user's go on each of those, a neutral tone, and no internal
  remarks. When unsure, ask once.
- **Outline**: from the catalogue, choose the sections this mission needs, in an order that tells its story.
  Add the mission-specific sections the material calls for (a product or portfolio structure, a regulatory
  timeline, a comparison of two sites ...). State the outline to the user in three lines and go on; do not
  wait for approval unless the audience is the client.

## 2. Build

1. Copy `${CLAUDE_PLUGIN_ROOT}/skills/report/assets/report-skeleton.html` to the output path. It carries
   the design tokens (light and dark), the components and the renderers of the data-driven sections.
2. Inject the data: `PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" report-data --inject <output path>`
   (replaces the block between `/*DATA-START*/` and `/*DATA-END*/`; re-runnable at will).
3. Fill `LABELS` (interface strings, domain and nature labels) in the deliverable language.
4. Write the narrative sections in the marked slots: header and lead, context panels, the "to remember"
   call-out, one short paragraph per macro-process, the constraints. This is where the report earns its
   keep: write for a reader, with the client's vocabulary, short sentences, figures in context.
5. Diagrams (application landscape, one flow per macro-process, a sequence for a back-and-forth with a
   third party): Mermaid sources in `<pre class="mermaid">`, built from `systems.links` and process steps.
   Solid lines = automatic, dashed = manual; highlight the steps that concentrate issues (only if the
   issues layer is active). Keep each diagram under about fifteen nodes; split otherwise.
   Expected, not optional: the application landscape; **one flow per macro-process** that has at least
   three sourced steps; one sequence diagram per back-and-forth with a third party or between two teams.
   A macro-process without a diagram is said so in its section, with the reason (only outlined).
   `publish: false` means the folder stays local: put the Mermaid library next to the page
   (`report/mermaid.min.js`, downloaded once) or inline the rendered SVG, instead of loading it from a CDN;
   if neither is possible, say in the hand-over that diagrams need the network.
6. Remove from the page the slots and renderers you do not use. Free composition is expected: the skeleton
   is a kit, not a form. Keep its tokens and components so that reports stay recognisable; change the
   accent colours if the mission has a brand to follow.

## 3. Invariants (check each before delivering)

- Every row, card and figure shows its **source** (workshop id; refs available on hover or in a column).
- **Estimates and proposals are labelled** where they appear (severity, value, feasibility, difficulty,
  gains), with one sentence saying what they rest on. Oral figures are called orders of magnitude.
- Contradictory figures are shown as such ("218 or 280, to confirm"), never silently resolved.
- **No personal data, no real keyframe**. Screens, if any, are reconstructed mock-ups labelled
  "reconstructed screen - fictitious data" (the `deliverables` skill builds them).
- Readable on a laptop and on a phone, in light and dark; tables and diagrams scroll inside their own
  container; filters work with the keyboard.
- The page says what it is: mission, dates, number of workshops, generation date, and that the analyses
  were produced with AI assistance from transcripts and recordings.

## 4. Verify

- `PY "${CLAUDE_PLUGIN_ROOT}/scripts/pii_scan.py" <output folder>` -> zero hits.
- Launch the `report-verifier` sub-agent with the output path and the store path only (not your reasoning):
  it checks figures, names and claims of the narrative against the store, the layer separation, and broken
  internal links. Fix what it confirms. Save its findings and what you did with each (fixed / rejected,
  why) in `<deliverables_dir>/report/verification.md`: the next reader must be able to see what was checked.
- Statements resting on an `inferred` / `to-confirm` item or on an open contradiction are worded as such in
  the narrative, with the question id.
- Count what the page holds against the store and write it in `PROGRESS.md`: diagrams / macro-processes,
  trees / foundations, issues, proposals, key figures. On `--refresh`, compare with the previous counts and
  explain every decrease.
- Open the page (a browser tool if one is available, else ask the user to look) and check that diagrams
  render; a Mermaid syntax error shows as raw text.

## 5. Deliver

- `publish: false` (default): give the full path of the HTML file. Offline, diagrams need the Mermaid
  library from a CDN; say so, or inline the diagrams as SVG if the report must work without network.
- `publish: true`: publishing sends the content to claude.ai. Confirm with the user the first time, follow
  the artifact tool's own guide for pages and diagrams, publish privately, give the link. The plugin guard
  refuses publication when mission.yaml says `publish: false`: do not route around it, ask.

`--refresh`: re-inject the data, then reread the narrative against what changed (answers, new figures,
renamed items) - a refreshed table under a stale paragraph is worse than no refresh.

Report to the user: path or link, sections included, what was left out and why, open questions that weaken
the report most.
