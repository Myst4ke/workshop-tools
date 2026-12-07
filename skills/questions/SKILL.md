---
name: questions
description: Manage the mission's global, historised register of open questions - list what is open, record the user's or the client's answers, turn answers into decisions and apply them everywhere they matter. Use when the user asks what is still open or to be confirmed, what to ask the client, answers one or several questions (in the chat, in ANSWERS.md, in a forwarded e-mail), corrects a fact or a name across the mission, or asks for the question list to send.
argument-hint: "[list | answers ... | send]"
---

# Open questions

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first.

One register for the whole mission: `_knowledge/questions.json`, rendered to `QUESTIONS.md`. It is **global**
(not tied to a day or a session) and **historised** (nothing is deleted or rewritten: raising again,
answering, re-answering, dropping, reopening are events with a date and an author). Change it only through:

```
PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" q add | answer | status | note | list | render
```
(`knowledge.py --help` gives the options). `QUESTIONS.md` is regenerated at each change: never edit it.

## Listing

`q list --open`, then present, in the user's language, grouped by who can answer (the user, a named client
contact, IT ...) and ordered by what each question conditions: first what blocks a layer or a deliverable
(a volume without which a use case cannot be sized), last the spelling doubts. Give ids. Keep it scannable:
for more than about fifteen, point to `QUESTIONS.md` and show the top ten.

Housekeeping when listing: merge near-duplicates (`q status <id> superseded --note "see Q-0xx"`), and drop
what the analyses have answered since (`q answer ... --source "<workshop> [Lxxx]"`).

## A list to send to the client

Write `<deliverables_dir>/questions-for-<client>.md` in the deliverable language from the open questions
whose addressee is on the client side: grouped by contact or theme, each with one line of context ("heard
218 and 280 in two sessions") and what the answer is for. No ids of internal files, no personal data, no
question that reveals an internal judgement. This is a deliverable: run `pii_scan.py` on it.

## Recording answers

Answers arrive in the chat, in an `ANSWERS.md` the user filled, or as pasted text. For each:

1. `q answer <id> --text "<the answer, as given>" --by "<who>" --source "<chat | mail of ... | workshop [Lxxx]>"`.
   An answer that says "unknown" or "ask X" is a `q note` and a change of addressee, not an answer.
2. Decide what kind of answer it is:
   - **a fact** (a figure, a name, a spelling, how a step works): update the store item(s) with status
     `confirmed`, and the working files that state it (`process-map.md` of the workshops concerned,
     `participants.md`, `glossary.md`);
   - **a decision on how to write things** (naming of staff, a term to use, something to leave out, a
     contradiction settled "per the project owner"): add it to `decisions.json` and `DECISIONS.md`
     (`D-nn`, date, by, the decision, the questions it closes), then apply it **everywhere**: grep the
     working files, the store and the deliverables already produced.
3. An answer that contradicts a sourced statement does not erase it: keep both, mark the old one
   `superseded by D-nn` or keep the contradiction open if the answer is itself uncertain ("in my memory").
   Record the user's own degree of certainty in the wording ("per the project owner, spelling to confirm").
4. `knowledge.py validate`, then list what was touched.

If deliverables exist, say which are now stale and regenerate them (the `report` and `deliverables` skills
rebuild from the store; do it now unless the user is still answering).

## Report

Answered n, decisions recorded n, files updated (list), still open n - and the two or three open questions
that condition the most.
