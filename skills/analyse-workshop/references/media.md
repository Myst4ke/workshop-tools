# Recordings - what the pipeline does and what experience taught

All processing is local: no audio, image or text leaves the machine.

`media_pipeline.py "<workshop>"` steps (each cached in `_analysis/`; `--force a,b` redoes steps, `--steps` limits):

| Step | Profile | What |
|---|---|---|
| media | light | audio (16 kHz mono) + one image every `--interval` seconds (default 10) |
| frames | light | compares the sampled images, keeps one image per **stable scene** (the last one, so the complete slide); returns to a screen already seen are de-duplicated; capped by `--max-frames` (120) |
| asr | voices | local Whisper, only to obtain word timestamps (and a second reading of doubtful terms). The official transcript stays the reference text. Uses the `ASR-HINTS:` line of the glossary |
| diar | voices | acoustic diarisation: groups speech by voice (`S1`, `S2` ...) |
| align | both | ties every transcript line to a time, a scene and (voices) a voice; writes `media_index.md` |

## Line timing, by decreasing quality

1. **audio alignment** (voices): accurate to about 2 s.
2. **transcript timestamps**: when the transcript has speaker labels or cue times; about 30 s.
3. **proportional estimate**: a single-microphone transcript has one label for the whole session, so lines
   are spread over the duration by word count. Can be minutes off: give frame analysts a wide line range
   (the estimated range plus 15 lines each side) and let them find the passage by content.

## Voices: rules that matter

- **Always give `--num-speakers`.** With one room microphone, automatic clustering shatters the session
  into dozens of false voices (109 were once found in 34 minutes). Take the number of people present
  (`participants.md`, else `default_speakers`) and aim at the **top of the range**: two clusters of one person
  merge easily afterwards (name-voices: "S5 = S1"); one cluster mixing two people cannot be split.
- If two different people share one voice: re-run `--force diar,align --num-speakers N+2`.
  If one person is spread over several voices: do not re-run, merge when naming.
  Voices under 1 % of the talk time are noise: attach or ignore them.
- Duration on a 4-core laptop without GPU, model `base`: speech-to-text about 4x faster than real time,
  voice detection between 0.5x and 2x. Count **half to once the duration of the recording**.
- **One recording at a time.** Two runs share the CPU and do not finish sooner. Before re-launching, check
  that no `media_pipeline.py` process is still alive (a virtual-environment launcher can leave a child behind).
- Frames do not wait for the audio: `--steps media,frames,align` gives keyframes at once.
- Limits to state in the workshop card: one room microphone confuses close voices and handles overlapping
  speech badly; meeting-tool speaker labels are not reliable in a single-microphone room (the whole session
  may carry one person's name).

## Languages

`--language auto` (default) reads the language from `transcript.txt`: one language at 90 % or more -> that
language; otherwise `multi` (detection segment by segment). The log line `language: ...` shows the choice.
Force with `--language <code>` or `multi`.

A meeting tool transcribes in ONE configured language: passages spoken in another language come out as
gibberish and the detection does not see them. Signs: low alignment coverage (the script warns under 30 %),
or long runs of scenes without transcript lines in `media_index.md`. Then re-run
`--language multi --force asr,align` (voice detection stays cached), read `asr_diarized.txt` for those
passages and list them in "Transcription doubts".

Alignment coverage under 50 %: the official transcript does not match this recording (or is truncated):
work from `asr_diarized.txt` and say so in the workshop card.

## Many recordings

Use the queue (`queue_run.py`, see the `run` skill): pass 1 extracts transcripts and keyframes of every
workshop, pass 2 does the voices one recording at a time, detached from the session.
