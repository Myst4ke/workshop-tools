---
name: deliverables
description: Produce the side deliverables of a workshop mission from its knowledge store - registers (figures, open questions and their history, decisions, systems, processes, rules, issues, use cases) as Excel and Markdown, and reconstructed screens (schematic mock-ups of the application screens seen in recordings, with fictitious data). Use when the user asks for the registers, an Excel of figures or of open points, a list to hand over, the screens, a screen gallery, mock-ups or illustrations of the tools.
argument-hint: "[registers] [screens [<workshop id> ...]]"
---

# Registers and reconstructed screens

Read `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` first. Which deliverables are wanted is in
mission.yaml (`registers`, `reconstructed_screens`); an explicit request overrides it.
Everything here is built from `_knowledge/` and the analysis notes; nothing is re-derived from transcripts.

## Registers

```
PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" validate
PY "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" export [--labels <labels.json>]
```
writes `<deliverables_dir>/registers/registers.xlsx` (one sheet per register, filters on, header frozen;
CSV files if the spreadsheet library is absent) and `registers.md`. Sheets of inactive layers are left out.

- Deliverable language other than English: write a `labels.json` mapping each English sheet and column
  title to its translation and pass it with `--labels`. Cell contents are in the working language: if the
  two languages differ and the register goes to someone who does not read the working language, say so and
  offer a translated copy of the sheets that matter (figures, open questions) rather than translating all.
- The "Question history" sheet is the audit trail of the open-question register: keep it for internal
  registers, drop it from a copy meant for the client.
- A glossary deliverable, if asked: render `_context/glossary.md` as it is (terms, meanings, who is who by
  role), without the "seen transcribed as" column unless the reader works with the transcripts.

## Reconstructed screens

Purpose: show what the tools look like and where the work happens, without ever showing a real screen.
A reconstructed screen is a **schematic mock-up** rebuilt from `frame-notes.md` / `visual-notes.md`:
the real layout, the real field labels and column titles in their original language, and **fictitious,
coherent data**.

1. **Choose** the screens worth rebuilding: those a process step relies on, those where a manual action
   happens (a field re-keyed, a list sorted by hand), those that explain an issue. Usually three to eight
   per tool, not every keyframe. Order them the way a document or a call travels through the tools.
   Coverage is by tool, not by taste: **every tool of `systems.json` that was shown on screen gets at least
   one screen** (list the tools seen from `visual-notes.md` first), and every manual link between two tools
   that was shown gets the screen where the hand-over happens. Write in the gallery and in `PROGRESS.md` the
   tools seen, the screens built for each, and the ones left out with the reason.
2. **Rebuild** each as a small standalone HTML file (plain HTML and CSS, no script, no external resource):
   window frame, menus and tabs as seen, the fields and tables with their labels. Neutral greys plus the
   tool's dominant colour is enough: it must read as a schematic, not as a screenshot.
   You may open a keyframe to understand a layout (pseudonymised if available); only fictitious values go in.
3. **Fictitious data**: one coherent cast for the whole mission, in `_context/fictitious-cast.md` (two or
   three invented persons, their invented numbers, an invented case), reused on every screen so that the
   gallery tells one story. Obviously fake formats (`DE00 0000 0000 ...`, `2026-000123`, names such as the
   local equivalent of "Jane Sample"). Never derive a fake from a real value.
4. **Label** every screen in its corner: "Reconstructed screen - fictitious data" (deliverable language),
   and give it a caption: tool, screen, the process step it serves, source `[workshop id, kf_xxx]`.
5. **Annotate** sparingly: numbered markers on the fields a step uses, with a legend under the screen
   ("3 - typed by hand from the policy system"). As-is statements only; if the issues layer is active, an
   issue id may be cited.
6. Output: `<deliverables_dir>/screens/<tool>/<nn>-<screen>.html`, plus `index.html`, a gallery by tool.
   PNG copies when the user needs them in slides: render with a headless browser if one is available
   (Edge, Chrome or Chromium: `--headless --screenshot=<png> --window-size=1400,900 <file>`), else say how.
7. If the report exists, offer to link or embed the two or three most telling screens in the matching
   process sections.

## Before handing over

`PY "${CLAUDE_PLUGIN_ROOT}/scripts/pii_scan.py"` on the deliverables folder: zero hits (add the markers of
your fictitious cast to the mission's `fictitious.txt` so they are recognised). Then report: files written
with their full paths, what each contains, what was left out and why.
