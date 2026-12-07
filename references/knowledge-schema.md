# Knowledge store - `_knowledge/*.json`

Each file is `{"schema": 1, "items": [...]}`. Create the empty store with `knowledge.py init`, check it with
`knowledge.py validate` after every batch of changes. Edit the JSON files directly (except `questions.json`,
which only changes through `knowledge.py q ...`). Text fields are written in the working language.

Common fields: `id` (stable, never reused), `refs` (see conventions, section 4), `status`
(`stated | seen | inferred | to-confirm | confirmed`).

## Layer as-is

**workshops.json** - one per session
`id, folder, title, date, duration, languages, inputs ["transcript","video","audio"], attribution
("acoustic" | "labels" | "inferred"), summary (2 lines)`

**processes.json** - macro-processes and their sub-processes
`id ("P-01"), name, parent (id of the macro-process, or null), trigger, outcome,
steps [{n, action, actor, system (id), input_output, rules, volumes, issues [ids], refs}],
variants [text], handoffs [text], detail ("outline" | "mapped" | "detailed"),
coverage {"<workshop id>": "outline|mapped|detailed"}, gaps [text], diagram (optional Mermaid source), refs, status`

**systems.json** - tools, files and channels (a shared spreadsheet that carries a process is a system)
`id ("SYS-CRM"), name, role, holds, lacks, problems (as stated), announced_changes, owner,
links [{to (id), kind ("automatic" | "manual"), what, refs}], refs, status`

**organisation.json** - `id, name, kind ("entity" | "team" | "role" | "external"), headcount, does, refs, status`

**rules.json** - business rules and definitions: `id, rule, scope (product, country, channel ...), refs, status`

**figures.json** - every figure said or seen
`id ("F-001"), value (as said: "300-500"), measures, kind ("stated" | "seen" | "computed"), said_by (role),
confidence ("H" | "M" | "L"), key (true = belongs to the key figures of the report), contradicts [ids], refs, status`

## Layer issues

**issues.json**
`id ("<DOMAIN>-<n>", e.g. "DOC-1"), domain (short key; labels are free and mission-specific), title,
description, impact (volume, frequency, as said), severity (1 | 2 | 3), severity_basis (what the estimate
rests on: volume, frequency, customer or compliance risk), nature [keys: search, re-keying, letters,
missing-data, workaround, slowness, quality, knowledge, external-dependency ... free list],
figures [ids], use_cases [ids, only when that layer is active], refs`

An issue is a fact of the field (stated or observed) plus an estimate (severity). Keep both visible.

## Layer use-cases

**use_cases.json** - proposals
`id ("UC-1"), title, description, issues [ids, at least one], value (1-5), feasibility (1-5),
basis (what both scores rest on, what would change them), dependencies, constraints,
overlap (project already announced by the client that it duplicates or depends on), gains [text, with figures]`

**building_blocks.json** - trees "what must be built -> what it enables"
`id, title, subtitle, difficulty (1 low .. 4 very high), why (one line), children [same shape]`
Leaves carry `use_cases [ids], issues [ids], gains [text]`.

## Always

**questions.json** - managed by `knowledge.py q`. Fields: `id ("Q-001"), text, kind (gap | contradiction |
figure | name | term | scope | decision), status (open | answered | dropped | superseded), raised_on, for
(who can answer), blocks (what it conditions), refs, answer {text, by, source, date}, history [{date, event, by, note}]`

**decisions.json** - `id ("D-01"), date, by, decision, closes [question ids], applied_to [files or item ids], supersedes`

## Integrity rules checked by `validate`

Unique ids; references to known workshops; every as-is item and every issue has at least one source;
issue <-> use case links are symmetrical; severity, value, feasibility, difficulty in range; answered
questions have an answer; nothing of an inactive layer is expected (a warning is raised if it is filled).
