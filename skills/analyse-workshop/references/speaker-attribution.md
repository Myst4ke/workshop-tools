# Speaker attribution

The two sides are named in mission.yaml (`client_label`, `consultant_label`). Use those labels below
wherever "Client" and "Consultant" appear.

## Case A - `transcript_diarized.txt` exists (voices detected acoustically)

The `[S#]` tags are authoritative for the **boundaries** of turns. The work is only to name each voice.

1. If `_analysis/voices.json` exists, the user has named voices by ear: those names are final (`confirmed`).
2. Otherwise name from the text: self-introductions ("I'm the trainer"), someone being addressed ("as Pablo
   said" means the speaker is not Pablo), the role held, the planned presenter of the agenda (a hint only).
3. Never contradict an acoustic boundary with a textual clue, except an isolated tag of one or two words
   (alignment noise).
4. A voice you cannot identify stays `S4 (<side>-?)`. Do not invent. Raise a `name` question and suggest the
   `name-voices` skill: listening to ten seconds settles what the text cannot.

`speakers.md` starts with `| Voice | Name | Side | Conf. | Evidence | Talk share |`, then the range table.
Report useful fingerprints in `participants.md` ("dominant voice of workshop X, presents the training").

## Case B - the transcript has several speaker labels (each participant on their own device)

Labels are reliable. Check two things: several people sharing one device (one label, several voices: treat
that label as case C), and a room system labelled with the name of whoever booked it.

## Case C - one microphone, text only (attribution inferred)

One paragraph of the transcript often holds several turns. Split and attribute in this order:

1. **Turn boundaries** inside a paragraph: question -> answer switch; a burst of acknowledgements
   ("OK. Yeah. Right."); a correction or a prompted word ("Insurer. Thank you."); a change of pronoun stance
   ("we / our team" describing operations <-> "you / your" asking); a break of subject.
2. **Side first** (reliable): the client side describes, explains, gives figures; the consultant side asks,
   rephrases, frames.
3. **Individual next**, only with an explicit clue: self-introduction, a known scope of responsibility in
   `participants.md`, a first name used by someone else, continuity of a monologue already attributed.
   Without a clue: `<side>-?`. **Never guess a name.**
4. **Confidence** per range rates **who is speaking as a role in the session** (side + the same voice as
   the ranges around it), not whether the person's name is known:
   `H` the side is beyond doubt and the range clearly belongs to one identified voice (the presenter of a
   demonstration running a monologue, a self-introduction, an explicit address); `M` side clear, voice
   deduced from role and continuity; `L` side only, or a range where turns are entangled.
   A presenter who talks for most of a session is `H` on those ranges even if nobody ever says their name.
   The name has its own status in the `Speaker` column: `confirmed`, `probable` (one clue), or
   `<side>-?` / a role label ("the presenter") when unknown.
5. **Same person across workshops**: before writing a name or "name unknown", look the first name and the
   role up in `participants.md`. A first name already met in another workshop with a compatible role is the
   same person until shown otherwise: say so with the two references. Never write a link between two people
   ("possibly the presenter of X") that no line supports.

State in the header of `speakers.md` that the attribution is inferred, with the share of ranges in H / M / L
and, separately, how many of the voices have a name.

## In every case

- One row per **range** of lines dominated by one speaker, not one row per utterance; note notable
  interjections in `Evidence`.
- A proper noun in CAPITALS in the middle of a sentence is almost always the transcription tool replacing a
  word by a name of the company directory: check the glossary, else list it under "Transcription doubts".
- `staff_naming` applies to `speakers.md` and `participants.md` too: with `presenters`, only people who
  spoke in a session are named; a colleague merely mentioned is designated by role ("the colleague who keeps
  the bank file"), and a customer or insured person is never named anywhere.
- Quotes in the process map carry the speaker and the confidence: `"..." (Ana, ops manager, H) [L120]`.
