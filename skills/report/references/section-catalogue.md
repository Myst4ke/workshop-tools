# Report - section catalogue

A report is composed from this catalogue; it is not a fixed template. **Core** sections are expected in
every report. **Layer** sections exist only when their layer is active. **Free** sections are added when the
mission's material calls for them. Order and titles are yours: titles state the message or the object
("Three generations of products, two systems"), not a generic label ("Products").

Renderer = the skeleton fills it from the injected data. Narrative = you write it in the slot.

## Core (layer as-is)

| Section | Content | Source | Built by |
|---|---|---|---|
| Header | Eyebrow (client, team, dates), title, one-sentence lead saying what the page is for | mission.yaml | narrative |
| Sticky table of contents | Anchors to each section | - | skeleton |
| Context | Two to four panels: the business model (who does what for whom), the team (size, split, turnover ...), what changed recently. Then one **call-out "to remember"**: the three or four sentences a reader must keep | organisation, processes, figures | narrative |
| Key figures | Ten to fifteen tiles: value, what it measures, source workshop. A note says they are orders of magnitude heard or seen, not measurements | figures with `key: true` | renderer |
| Application landscape | Diagram of systems and links (solid = automatic, dashed = manual) + table `Tool / Role / What poses a problem (as stated) / Announced change` | systems | diagram: narrative; table: renderer |
| Processes | One block per macro-process: a flow diagram, then two to four short panels on the steps that matter. A sequence diagram when the process is a back-and-forth with a third party | processes | narrative (+ diagrams) |
| Sources | Workshops list, what the analyses are based on, generation date, AI-assistance notice | workshops | renderer + narrative |

## Layer `issues`

| Section | Content | Built by |
|---|---|---|
| Issue catalogue | Filterable table: id, issue (title + description), impact / volume, severity pill, nature tags, links to use cases (if that layer is active), source. Filters: domain chips, nature chips, text search, "issues covered by use case X" | renderer |
| Highlights in process diagrams | Steps concentrating issues are outlined; the legend says so | narrative |

Always shown near the table: "Severity is the analyst's estimate, from volume, frequency and customer or
compliance risk."

## Layer `use-cases`

| Section | Content | Built by |
|---|---|---|
| Proposals | Value x feasibility matrix (each proposal a dot with its id) + one card per proposal: description, issues covered (clickable: filters the catalogue), gains, dependencies, overlap with the client's own projects | renderer |
| Building blocks -> use cases | One tree per foundation, chosen with chips: root = what must be built, middle = intermediate steps, leaves = use cases with gains; a difficulty pill on every node | renderer |
| Constraints and client projects | What the client already plans, delivery constraints stated by IT, what that implies for the proposals | narrative (as-is facts, placed here because they frame the proposals) |

Always shown: "These proposals are to be challenged; scores are indicative and must be recalibrated with
real volumes."

## Any layer

| Section | Content | Built by |
|---|---|---|
| To obtain / open questions | The open questions that condition the next step: data, what it is for, who probably has it. Count of open questions and pointer to the full register | renderer (questions with `blocks`) |
| Coverage | Process x workshop matrix, when the reader needs to judge how solid each part is | renderer |

## Free sections (examples, not a list to complete)

- A structure the business rests on: product families, portfolios, legal entities, customer segments,
  channels - as a timeline, definition cards side by side, or a matrix (what lives in which system).
- A regulatory or organisational timeline that explains today's oddities.
- A comparison (two sites, two teams, before / after a migration).
- A "day in the life" of one case following a document or a call through the tools.
- A glossary excerpt when the vocabulary is a barrier.

A free section follows the same rules: sourced, as-is unless explicitly placed in an upper layer, hesitant
statements shown as hesitant ("dates were given with hesitation").

## Components of the skeleton

`panel`, `grid2`, `callout`, `kpis`, `tbl` (scrolling table), `diagram` (Mermaid container), `legend`,
`timeline`, `defs` (definition cards), `chips` (filters), `sev` pills, `tag`, `matrix`, `cards`, `tree`.
See the comments in `report-skeleton.html`. Prefer a diagram, a table or cards to paragraphs; no paragraph
over about seventy words; one idea per panel.

## Tone

Plain sentences in the reader's language, the client's own terms (defined at first use), no consultant
jargon, no superlatives. Say what was not seen ("no session demonstrated the decision step"). The lead and
the call-out are the two places most readers will read: spend your effort there.
