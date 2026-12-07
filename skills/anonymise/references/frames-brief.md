# Brief - pseudonymising the keyframes of one workshop

Context: keyframes were extracted from the recording of a business workshop. Real cases were opened on
screen, so frames show personal data. Every personal value must be REPLACED by a fictitious one (not just
hidden), consistently from frame to frame and with the already anonymised transcripts.

Tool: `PY "<plugin root>/scripts/pseudonymise_frames.py"` - read its docstring first (`--help`).
Commands: `dump <workshop>`, `apply <workshop> [--dry]`, `check <workshop>`, `zoom <workshop> <frame> x0 y0 x1 y1 [--orig]`, `where`.
Run from the mission folder. `where` prints the private work folder (call it BASE); it contains:
- `text/<workshop>.txt` and `text/<workshop>.vocab.txt` (made by `dump`): OCR text of each frame, row by row,
  each box as `[id@x,y] text`; the vocabulary lists every distinct token with its frequency (to find OCR variants).
- `map/<workshop>.json`: the file YOU write (format in the tool docstring). If it exists, extend it.
- `orig/<workshop>/`: untouched frames. The tool always renders from them, so `apply` can be re-run at will.
- `report/<workshop>.txt`: result of the last `apply` (matches per entry, entries that matched nothing, automatic rules).
The rendered frames are written to `<workshop>/_analysis/frames/`.
The OCR drops spaces and diacritics and misreads characters: glued words ("FirstnameMiddlenameSurname") are
normal. Matching is case-insensitive, accent-insensitive, and for names accepts a CamelCase boundary.

## What is personal data here

Replace (people who are NOT staff of the client and NOT the visiting team):
- names of customers, patients, insured persons, relatives, callers; names of lawyers, doctors, and small
  firms that identify a case (a law firm, a garage, a customer's employer);
- contract, policy, claim, loan, customer, file numbers; court references; card numbers; licence plates;
- IBAN / account numbers, e-mail addresses, phone numbers of persons;
- dates of birth and death (other dates stay: event dates, effect dates, payment dates, due dates);
- postal addresses of persons.

Do NOT touch: names of the client's staff and of the visiting team (meeting-tool name labels and initials,
the logged-in user, handler columns), product codes and names, tool names, names of companies that are
parties to the business (the client, its principals, partners, banks), amounts, counters and statistics,
the date and time of the recording, URLs of tools, public service numbers and addresses of organisations.
The skill that briefs you says what else is specific to this business.

## Rules for the mapping

1. **Consistency first.** Before inventing a fake, look in this order:
   a. `BASE/../anonymisation/<workshop>.json` (mapping used for the transcript of the same workshop): the
      same person or number MUST get the same fake;
   b. the other `map/*.json` files (other workshops may show the same customer or number);
   c. otherwise invent fictitious names plausible for the country, keeping gender and the first-name /
      surname order; fictitious streets and towns.
   Two different people never share a fake; one person has one fake everywhere. Give one entry per word
   (first name, each middle name, surname) and one per OCR variant of that word.
2. **Numbers**: digit strings of 8 digits or more, IBANs and e-mail addresses are replaced AUTOMATICALLY and
   consistently (the fake derives from the real value; OCR variants of one number get the same fake). You add:
   - `keep` for long digit strings that are not personal (timestamps, version numbers, public phone numbers,
     product or tariff codes, document-type codes): check the "auto" part of the report and the frames;
   - `entries` of kind `number` WITHOUT `fake` for personal numbers the automatic rule misses (under 8 digits,
     or with spaces, dots, letters, hyphens). Exception: when the transcript mapping gives a fake, set it.
3. **Dates of birth / death**: kind `date`, `fake` in the same format shifted by an arbitrary offset (same
   plausible age, +/- 3 years). Restrict with `frames` if the string is also an ordinary date elsewhere.
4. An entry must never hit ordinary interface words. After each `apply`, read the report: an entry with far
   more matches than expected is wrong (lengthen it or restrict it with `frames`). Entries that matched
   nothing are usually OCR variants guessed wrong: fix or remove them.
5. What the OCR did not read (tiny or stylised text, handwriting, scanned letters, certificates, identity
   documents, photos, signatures): `regions` in pixel coordinates (`mode: "fill"` on plain backgrounds,
   `"blur"` otherwise). For a displayed scan full of personal data, blur the whole document area rather than
   chasing each word. `boxes` rewrites one OCR box completely when its text is too garbled for entries.

## Procedure

1. `dump <workshop>`; read the whole text dump and the vocabulary; look at a sample of original frames
   (`orig/<workshop>/`; if empty, `apply <workshop> --dry` creates the copies).
2. Write the map, `apply <workshop>`, read the report, correct, re-apply.
3. LOOK AT EVERY RENDERED FRAME (read the image in `_analysis/frames/`; `zoom` for small text). Check:
   (a) no personal value readable anywhere - title bars, browser tabs, list rows, tooltips, breadcrumbs,
   e-mail subjects, file names, document previews, half-hidden windows; (b) the same person / number shows
   the same fake as in the other frames; (c) the replaced text is legible, sits in its field and does not
   cover a neighbouring label. Fix through the map, re-apply, re-check the frames you changed.
4. `check <workshop>` at the end (it OCRs the rendered frames; about 5 s per frame) and resolve what it reports.

## Constraints

- Never copy a real value anywhere except `map/<workshop>.json`. Modify no other file; do not touch the
  tool (report a defect instead).
- Your final reply must NOT quote any real value. Give: entries by kind, regions and box overrides, frames
  changed, which kinds of screens held personal data, and every doubtful or unresolved case by frame name
  and position.
