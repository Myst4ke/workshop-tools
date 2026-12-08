---
name: consolidate
description: Consolidate the per-workshop analyses of a mission into one sourced knowledge store - macro-processes, application landscape and data flows, organisation, business rules, figures register, contradictions and coverage. Use after workshops have been analysed, when the user asks for the overall picture, the cross-workshop view, the macro-processes, the systems map, the figures, what contradicts what, or what the workshops did and did not cover; also before any synthesis or report.
argument-hint: "[--update <workshop id>]"
---

# Consolidate the mission (layer as-is)

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` and
`${CLAUDE_PLUGIN_ROOT}/references/knowledge-schema.md` first.

**Input**: every `<workshop>/_analysis/process-map.md` (plus `visual-notes.md`), `_context/`.
**Output**: `_knowledge/` (layer as-is) - the single source of the report and of every deliverable.
**Scope**: facts only. No severity, no recommendation (conventions, section 5).

Workshops without a `process-map.md` are listed as not analysed; do not read their transcript here.

## Method

Reading fifteen process maps in the main context is wasteful. For more than five workshops, launch
`workshop-analyst` sub-agents in **extraction mode** (two or three workshops each): each returns, as JSON
following the schema, the processes, systems, organisation, rules and figures of its workshops with their
refs. You merge. For five or fewer, read the maps yourself.

1. **workshops.json** - one item per session, from the workshop cards.
2. **systems.json** - merge by tool. Names vary across sessions and transcripts ("the CRM", "C.R.M.", "Salesforce"):
   the glossary decides. A spreadsheet, a shared mailbox, a notebook that carries a process is a system.
   `links`: every exchange between two systems, `automatic` or `manual`, with what travels. This table
   becomes the landscape diagram: be exhaustive on manual transfers, they are what the mission is looking for.
3. **processes.json** - bottom-up. First the processes as each workshop described them; then group them
   under macro-processes (`parent`): aim at four to eight macro-processes that a newcomer would recognise,
   named with the client's words. A process described in several workshops is ONE item whose steps merge
   the descriptions, each step keeping its own refs; `coverage` records the level each workshop reached.
   Where two workshops describe a step differently, keep both versions in the step and raise a question.
4. **organisation.json**, **rules.json** - merge, keep scope (product, country, channel).
5. **figures.json** - every figure of every register. A figure whose map row says `nature unknown` or
   that has not passed the coherence check of the map keeps status `to-confirm`, confidence L, and is never
   `key`. Re-run the check across workshops: a number shown in one session and explained in another. Same measure with different values -> separate items
   linked by `contradicts`, plus a `contradiction` question. Mark `key: true` on the ten to fifteen figures
   that size the activity or a pain point (they become the key figures of the report).
Two rules while merging:

- **What enters the store as a fact.** A statement marked `Inferred:` or `Relayed:` in a map keeps that
  status (`inferred` / `to-confirm`) and never becomes a rule, a system property or a link on its own. When a
  relayed or ambiguous statement of one workshop disagrees with what the client side said or showed in
  another, the client-side version is the fact and the other goes to a `contradiction` question.
- **Never merge two versions into one sentence.** Two workshops that disagree give two entries with their
  refs, not the more plausible one.

## Cross-check (do not skip: this is what only the consolidation can see)

Each workshop was analysed alone. Contradictions between workshops exist nowhere yet. After the merge, run
`PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" crosscheck`: it prints, side by side, everything the store
holds from different workshops on the same system, the same pair of systems and the same measure. Read
every block and look for:

1. **Links said both ways**: "A searches B automatically" in one session, "no feed from B to A" in another.
   Keep both on the link (`what` + refs), raise a `contradiction` question, set the link `to-confirm`.
2. **Properties of a tool that disagree**: what it holds, which products or countries it covers, where it
   comes from, who owns it, when it is replaced.
3. **The same person under two descriptions**: a first name or a role that appears in several workshops is
   reconciled in `participants.md` with both references; an unsupported link between two people is removed.
4. **The same thing under two names**, and two things under one name: settle in the glossary.
5. **Figures of the same measure** (already step 5) and rules with different scopes or thresholds.
6. **Landscape gaps**: every system without `owner`, without any incoming or outgoing link, or with a link
   whose direction or nature (automatic / manual) nobody stated gets a `gap` question, addressed to client IT.

Every contradiction found is a question of kind `contradiction` whose `--refs` name both workshops
(`--refs "eclaims:L014,kf_005; it-interview:L032"`), not lines quoted in the text. If an analyst already
raised one side of it ("why is A not connected to B?"), do not add a second question: reword that one
(`q reword <id> --text "..."`) so that it no longer presupposes one version, and add the other refs. A
consolidation of several workshops that raises none has most likely not looked: say in the report how many
blocks were compared.

## Clean the question register

The analysts raised questions blind to the other workshops. Go through `q list --open`:

- **answered by another workshop or by a screen** (a spelling shown, a term explained elsewhere):
  `q answer <id> --text "..." --source "<workshop> [Lxxx] / [kf_xxx]"`. A note is not an answer: a question
  you have settled must not stay open;
- **near-duplicates**: `q list` ends with the pairs that look alike and the questions without a source.
  Two questions on the same subject from two workshops become one: keep the better worded,
  `q reword` it to cover both, `q status <other> superseded --note "see Q-0xx"`. A question that
  presupposes what another one doubts is a duplicate of it. **Nothing useful may fall in a merge**: before
  superseding, check that every point of the question you close is in the wording of the one you keep (or
  is answered, with its source). A merged question holds one subject and at most three sub-points; two
  subjects stay two questions;
- **low value**: lists of unintelligible words, small discrepancies, checks the team can do itself: do the
  check or `q status <id> dropped --note "<why>"`;
- **trace**: write in `_context/coverage.md`, under "Questions closed at consolidation", one line per
  question answered, superseded or dropped: id, its subject, what became of it (answer and source, the id
  that now carries it, or why it was dropped). The user must be able to overturn any of these;
- **old names**: questions still worded with a spelling the glossary has replaced are reworded (`q reword`);
- **size**: after cleaning, the open register of a mission should hold what a client meeting can go
  through: about ten questions per workshop for a few workshops, growing far more slowly beyond (most
  questions of a tenth workshop were already raised). Say the count before and after in the report;
- **caused by the scope of the run** (a workshop not held or not analysed yet): kind `scope`, one question
  per missing subject, not one per mention;
- **addressees**: bring them down to five or six groups (`q for <id> "<addressee>"`), the same wording
  for the same people;
- every item of section 8 of every map is in the register, or is answered by the store.

## Realign the maps

The store now uses one name per tool, team and product; the maps still carry what each session heard.
Realigning is a **rewrite by someone who rereads, not a search-and-replace**: a replaced word leaves
sentences such as "second policy system (CRM, inferred)'s products" or "the CRM has no name in this
session" inside a map that names it everywhere. For each `process-map.md` (then `visual-notes.md`,
`speakers.md`), one workshop per `workshop-analyst` sub-agent when there are more than three:

1. Read the map from top to bottom with the glossary open. Each sentence that names a tool, a team or a
   product is rewritten with the glossary's name so that it reads naturally. If the identification is a
   deduction, say it once, at the tool's row in section 5 (`Inferred: the "second tool" of this session is
   the CRM, see glossary`), and use the plain name everywhere else.
2. Remove what the realignment made false: "name unknown", "not identified in this session", a
   transcription doubt of section 9 now settled (keep one line: heard as ... -> name, settled by ...), an
   item of section 8 now answered (replace it by the answer and its source).
3. Update the workshop card: glossary used, names settled by another workshop.
4. Merge the rows of section 5 that turned out to be the same tool.
5. Write each cross-workshop finding **once**, in section 8, with an id and its sources:
   `X-1 - <statement of the other workshop> [<workshop id> L255-L261] (Q-0xx)`. Where it applies (the row
   of section 5 or the step of section 3 it contradicts or completes), cite it by its id only: `see X-1`.
   Never repeat the statement on each row it touches. A reference to another workshop always carries its id inside the
   brackets: `[eclaims L255-L261]`, `[eclaims kf_010]`; a bare `[L255]` means this workshop's transcript.
6. Quotes stay verbatim. Then reread the whole map once: no sentence may contradict another one a few
   lines away, and no old spelling may remain outside quotes and section 9 (grep each replaced spelling).

Also realign `_context/participants.md` (people merely mentioned are designated by role under
`staff_naming: presenters`: remove their names) and empty the "Spellings to realign" list of the glossary.

Then `PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" validate --layers as-is` until there is no error,
and resolve or justify the warnings.

## Coverage

`knowledge.py coverage` prints the process x workshop matrix (always available). Read it for:
processes resting on a single session and not detailed; workshops feeding no process; macro-processes
with a step nobody described (the "decision" step that was only ever mentioned). Each becomes a `scope`
question. If `_context/agenda.md` exists, also compare planned slots with what was held and analysed;
without an agenda, skip that comparison silently - the process x workshop view is the one that matters.
Save the matrix and your reading of it in `_context/coverage.md`.

## Updating

`--update <workshop id>` (or after a re-analysis, a voice naming, an answered question): touch only the
items whose refs point to that workshop, keep ids stable, never renumber. Items no longer supported by any
ref are not deleted silently: list them to the user.

## Report

In the user's language: counts per file (`knowledge.py stats`), the macro-processes found, the main manual
transfers between systems, contradictions between workshops (each in one line), the thinnest areas of the
coverage, questions closed / merged / still open by addressee, maps realigned. Then what comes next given the mission's layers: `synthesise` (issues / use cases) or `report`.
