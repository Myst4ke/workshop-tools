"""Local workshop-recording pipeline: audio -> keyframes -> (optional) speech timing + voice detection -> alignment.

Everything runs locally on CPU (no data leaves the machine). Each step is cached; re-running only redoes
missing steps (or the ones named in --force).

Usage:
  python media_pipeline.py "<workshop folder>" [--interval 10] [--max-frames 120]
         [--voices --num-speakers N] [--language auto|en|fr|de|es|...|multi] [--model base]
         [--steps media,frames,asr,diar,align] [--force diar,align]

Two profiles:
  light (default)  media + frames + align. Keyframes of the stable scenes, tied to transcript lines through the
                   timestamps the transcript already carries (speaker labels / cue times). Fast, no model.
  --voices         adds asr (local Whisper, word timestamps) + diar (acoustic voice detection). Makes speaker
                   attribution and line timing far more reliable; costs 0.5x to 1x the recording duration on a
                   laptop CPU. Needs `setup_env.py --with voices`. Always give --num-speakers.

Outputs in <workshop folder>/_analysis/ :
  media_meta.json, scenes.json, frames/kf_*.jpg, media_index.md (voices + scene table)
  with --voices: asr.json, diarization.json,
  transcript_diarized.txt  (official transcript + [hh:mm:ss] + inline [S#] voice tags)
  asr_diarized.txt         (Whisper text grouped by voice turn)
"""
import argparse
import bisect
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import MEDIA_EXT, data_home, models_dir  # noqa: E402

ROOT = data_home()
MODELS = models_dir()
SEG_MODEL = MODELS / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
EMB_MODEL = MODELS / "emb_en.onnx"
VIDEO_FIRST = (".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi")
THREADS = max(2, (os.cpu_count() or 4) // 2)


def find_media(folder):
    """The recording of a workshop folder: a video if there is one, else an audio file."""
    files = [p for p in sorted(Path(folder).iterdir()) if p.is_file() and p.suffix.lower() in MEDIA_EXT]
    files.sort(key=lambda p: p.suffix.lower() not in VIDEO_FIRST)
    return files[0] if files else None


def cache_dir(folder, media):
    d = ROOT / "cache" / re.sub(r"[^A-Za-z0-9]+", "_", f"{Path(folder).resolve().name}_{media.stat().st_size}")
    d.mkdir(parents=True, exist_ok=True)
    return d


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def hms(t):
    t = int(max(0, t))
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


# ---------------------------------------------------------------- media
def step_media(video, cache, interval):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    wav, raw = cache / "audio.wav", cache / "raw_frames"
    probe = subprocess.run([ff, "-hide_banner", "-i", str(video)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe)
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    has_video = "Video:" in probe
    marker = cache / f"media_{interval}.done"
    if not marker.exists():
        if raw.exists():
            shutil.rmtree(raw)
        raw.mkdir(parents=True)
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
               "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
        if has_video:
            cmd += ["-map", "0:v:0", "-an", "-vf", f"fps=1/{interval},scale=1568:-2",
                    "-q:v", "3", str(raw / "f_%05d.jpg")]
        log(f"media: extracting audio + 1 frame / {interval}s ...")
        subprocess.run(cmd, check=True)
        marker.write_text("ok")
    return {"video": video.name, "duration": duration, "interval": interval,
            "has_video": has_video, "wav": str(wav), "raw_frames": str(raw)}


def load_wav(path):
    import numpy as np
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


# ---------------------------------------------------------------- language
def detect_languages(transcript_path):
    """Share of transcript lines per language, from the official transcript (the reference text)."""
    from extract_transcript import detect_languages as vote
    if not transcript_path.exists():
        return {}
    return vote(ln.split("|", 1)[-1] for ln in transcript_path.read_text(encoding="utf-8").splitlines()
                if re.match(r"^L\d+ \|", ln))


def times_from_labels(tpath, duration):
    """Light profile: a time for every transcript line from the timestamps the transcript carries
    (speaker labels, cue markers), interpolated by word count between two markers."""
    import numpy as np
    marks, lines, words = [], [], 0
    for ln in tpath.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^@@ (?:SPEAKER-LABEL: .*|TIME) @ ([\d:]+)\s*$", ln)
        if m:
            p = [int(x) for x in m.group(1).split(":")]
            t = p[-1] + 60 * p[-2] + (3600 * p[-3] if len(p) > 2 else 0)
            if not marks or (words > marks[-1][0] and t >= marks[-1][1]):
                marks.append((words, t))
            continue
        m = re.match(r"^(L\d+) \| (.*)$", ln)
        if m:
            lines.append((m.group(1), words))
            words += len(m.group(2).split())
    kind = "transcript timestamps (approximate, about 30 s)"
    if len(marks) < 2:
        if not duration or not words:
            return {}, "none"
        # a single-microphone transcript has one label at most: spread the lines over the duration by word count
        marks, kind = [(0, marks[0][1] if marks else 0)], "proportional estimate (rough: can be minutes off)"
    if duration and marks[-1][0] < words:
        marks.append((words, max(duration, marks[-1][1])))
    xs, ys = [m[0] for m in marks], [m[1] for m in marks]
    return {lid: float(np.interp(w, xs, ys)) for lid, w in lines}, kind


# ---------------------------------------------------------------- ASR
def step_asr(wav, out, model_name, hints, language="en"):
    """language: ISO code for a single-language session, or 'multi' for per-segment detection."""
    from faster_whisper import WhisperModel
    log(f"asr: loading whisper '{model_name}' (cpu int8, {THREADS} threads), language={language}")
    model = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=THREADS,
                         download_root=str(MODELS / "hf"))
    multi = language == "multi"
    segments, info = model.transcribe(          # samples, not a path: avoids the PyAV decoder
        load_wav(wav), language=None if multi else language, multilingual=multi,
        beam_size=1, vad_filter=True, word_timestamps=True,
        condition_on_previous_text=False, hotwords=hints or None)
    res, next_mark, t0 = [], 300, time.time()
    for s in segments:
        res.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
                    "words": [[w.word.strip(), round(w.start, 2)] for w in (s.words or [])]})
        if s.end >= next_mark:
            log(f"asr: {hms(s.end)} / {hms(info.duration)}  ({s.end / (time.time() - t0):.1f}x realtime)")
            next_mark += 300
    out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    log(f"asr: done, {len(res)} segments in {time.time() - t0:.0f}s")
    return res


# ---------------------------------------------------------------- diarization
def step_diar(wav, out, num_speakers, threshold):
    import numpy as np
    import sherpa_onnx as so
    samples = load_wav(wav)
    cfg = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(
            pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(SEG_MODEL)),
            num_threads=THREADS),
        embedding=so.SpeakerEmbeddingExtractorConfig(model=str(EMB_MODEL), num_threads=THREADS),
        clustering=so.FastClusteringConfig(num_clusters=num_speakers, threshold=threshold),
        min_duration_on=0.3, min_duration_off=0.5)
    if not cfg.validate():
        raise RuntimeError("invalid diarization config (models missing? run: setup_env.py --with voices)")
    sd = so.OfflineSpeakerDiarization(cfg)
    state = {"last": -1}
    t0 = time.time()

    def cb(done, total):
        pct = int(done * 10 / max(total, 1))
        if pct != state["last"]:
            state["last"] = pct
            log(f"diar: {pct * 10}%")
        return 0

    log(f"diar: voice diarization (num_speakers={num_speakers}, threshold={threshold})")
    result = sd.process(samples, callback=cb).sort_by_start_time()
    segs = [{"start": round(r.start, 2), "end": round(r.end, 2), "speaker": f"S{r.speaker + 1}"} for r in result]
    out.write_text(json.dumps(segs), encoding="utf-8")
    log(f"diar: done, {len(segs)} segments, {len({s['speaker'] for s in segs})} voices in {time.time() - t0:.0f}s")
    return segs


# ---------------------------------------------------------------- keyframes
def step_frames(raw_dir, out_dir, interval, max_frames, scenes_path):
    import numpy as np
    from PIL import Image
    files = sorted(Path(raw_dir).glob("f_*.jpg"))
    if not files:
        scenes_path.write_text("[]")
        return []
    log(f"frames: comparing {len(files)} sampled frames")

    def cells(p):
        with Image.open(p) as im:
            a = np.asarray(im.convert("L").resize((64, 36)), dtype=np.float32)
        return a.reshape(9, 4, 16, 4).mean(axis=(1, 3))

    sig = [cells(p) for p in files]

    def changed(a, b):
        return float((np.abs(a - b) > 10).mean())

    diffs = [1.0] + [changed(sig[i - 1], sig[i]) for i in range(1, len(sig))]

    def build(thr):
        runs, start = [], 0
        for i in range(1, len(sig) + 1):
            if i == len(sig) or diffs[i] > thr:
                runs.append((start, i - 1))
                start = i
        stable = [r for r in runs if r[1] > r[0]]          # >= 2 samples: content was held on screen
        if not stable:                                     # camera-like video: fixed fallback
            step = max(1, int(120 / interval))
            stable = [(i, min(i + step - 1, len(sig) - 1)) for i in range(0, len(sig), step)]
        scenes, prev_end = [], 0
        for a, b in stable:                                # transients are absorbed by the next scene
            scenes.append((prev_end, b))
            prev_end = b + 1
        if scenes:
            scenes[-1] = (scenes[-1][0], len(sig) - 1)
        return scenes

    for thr in (0.10, 0.15, 0.22, 0.32, 0.45, 0.60):
        scenes = build(thr)
        if len(scenes) <= max_frames:
            break
    log(f"frames: {len(scenes)} scenes at change-threshold {thr}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    result, kept = [], []                                  # kept: (signature, keyframe name)
    for n, (a, b) in enumerate(scenes, 1):
        start, end = a * interval, (b + 1) * interval
        same = next((name for s, name in kept if changed(s, sig[b]) < 0.03), None)
        entry = {"id": n, "start": start, "end": end, "frame": None, "same_as": same}
        if same is None:
            name = f"kf_{n:03d}_{hms(b * interval).replace(':', '')}.jpg"
            shutil.copyfile(files[b], out_dir / name)
            kept.append((sig[b], name))
            entry["frame"] = name
        result.append(entry)
    scenes_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    log(f"frames: {len(kept)} distinct keyframes written (out of {len(files)} samples)")
    return result


# ---------------------------------------------------------------- alignment
class SpeakerAt:
    def __init__(self, diar):
        self.d = diar
        self.starts = [s["start"] for s in diar]

    def __call__(self, t, prev=None):
        if not self.d:
            return prev or "S?"
        i = bisect.bisect_right(self.starts, t) - 1
        for j in range(i, max(-1, i - 4), -1):             # overlapping speech: look a few back
            if j >= 0 and self.d[j]["start"] <= t <= self.d[j]["end"]:
                return self.d[j]["speaker"]
        cands = [self.d[k] for k in (i, i + 1) if 0 <= k < len(self.d)]
        best = min(cands, key=lambda s: min(abs(s["start"] - t), abs(s["end"] - t)))
        gap = min(abs(best["start"] - t), abs(best["end"] - t))
        return best["speaker"] if gap <= 1.5 or prev is None else prev


def step_align(adir, asr, diar, scenes, meta):
    import numpy as np
    spk = SpeakerAt(diar)

    # --- Whisper text grouped by voice turn
    turns = []
    for seg in asr:
        words = seg["words"] or [[seg["text"], seg["start"]]]
        for w, t in words:
            s = spk(t, turns[-1]["speaker"] if turns else None)
            if turns and turns[-1]["speaker"] == s and t - turns[-1]["end"] < 20:
                turns[-1]["words"].append(w)
                turns[-1]["end"] = t
            else:
                turns.append({"speaker": s, "start": t, "end": t, "words": [w]})
    if turns:                                              # light profile: no speech-to-text, no file
        with (adir / "asr_diarized.txt").open("w", encoding="utf-8") as f:
            f.write("# Whisper (local) transcript grouped by detected voice. S# = voice cluster, not yet a name.\n")
            for t in turns:
                f.write(f"[{hms(t['start'])}] {t['speaker']}: {' '.join(t['words'])}\n")

    # --- official transcript: give every word a time, then a voice
    line_times, tpath = {}, adir / "transcript.txt"
    if tpath.exists() and asr:
        lines = [(m.group(1), m.group(2)) for m in
                 (re.match(r"^(L\d+) \| (.*)$", ln) for ln in tpath.read_text(encoding="utf-8").splitlines()) if m]
        tw = [(lid, w) for lid, text in lines for w in text.split()]
        a = [norm(w) for _, w in tw]
        aw = [(w, t) for seg in asr for w, t in seg["words"]]
        b = [norm(w) for w, _ in aw]
        log(f"align: matching {len(a)} transcript words to {len(b)} ASR words")
        sm = difflib.SequenceMatcher(None, a, b, autojunk=True)
        idx, tms = [], []
        for blk in sm.get_matching_blocks():
            if blk.size >= 2:                              # ignore isolated 1-word matches (noise)
                for k in range(blk.size):
                    if a[blk.a + k]:
                        idx.append(blk.a + k)
                        tms.append(aw[blk.b + k][1])
        coverage = len(idx) / max(len(a), 1)
        if len(idx) >= 2:
            times = np.interp(np.arange(len(a)), idx, tms)
            matched = set(idx)
            voices, prev = [], None
            for i, t in enumerate(times):
                prev = spk(float(t), prev)
                voices.append(prev)
            for i in range(1, len(voices) - 1):            # drop 1-word flickers on interpolated words
                if i not in matched and voices[i - 1] == voices[i + 1] != voices[i]:
                    voices[i] = voices[i - 1]
            with (adir / "transcript_diarized.txt").open("w", encoding="utf-8") as f:
                f.write(f"# Official transcript + time + inline voice tags [S#]. Alignment coverage: {coverage:.0%}.\n")
                f.write("# Tags come from voice diarization (acoustic); boundaries are accurate to ~2 s.\n")
                cur_line, cur_voice, buf = None, None, []
                for i, (lid, w) in enumerate(tw):
                    if lid != cur_line:
                        if buf:
                            f.write(" ".join(buf) + "\n")
                        cur_line, buf = lid, [f"{lid} [{hms(times[i])}] [{voices[i]}]"]
                        line_times[lid] = float(times[i])
                    elif voices[i] != cur_voice:
                        buf.append(f"[{voices[i]}]")
                    cur_voice = voices[i]
                    buf.append(w)
                if buf:
                    f.write(" ".join(buf) + "\n")
            log(f"align: transcript_diarized.txt written (coverage {coverage:.0%})")
            if coverage < 0.3:
                log("align: WARNING low coverage - wrong ASR language? retry with --language <code|multi> --force asr,align")
        else:
            log("align: WARNING could not align official transcript with audio; use asr_diarized.txt")

    timing = "audio alignment" if line_times else "none"
    if not line_times and tpath.exists():
        line_times, timing = times_from_labels(tpath, meta["duration"])
        if not line_times and scenes:
            log("align: WARNING the transcript carries no timestamps: scenes cannot be tied to lines "
                "(run with --voices to align on the audio)")

    # --- speaker stats + scene index
    talk, first = {}, {}
    for s in diar:
        talk[s["speaker"]] = talk.get(s["speaker"], 0) + s["end"] - s["start"]
        first.setdefault(s["speaker"], s["start"])
    total = sum(talk.values()) or 1
    lids = sorted(line_times, key=lambda k: line_times[k])
    ltimes = [line_times[k] for k in lids]
    with (adir / "media_index.md").open("w", encoding="utf-8") as f:
        f.write(f"# Media index - {meta['video']}\n\nDuration {hms(meta['duration'])} | 1 frame sampled every "
                f"{meta['interval']}s | {sum(1 for s in scenes if s['frame'])} distinct keyframes | "
                f"line timing: {timing}\n\n")
        if not diar:
            f.write("Voice detection was not run (light profile). Re-run with `--voices --num-speakers N` "
                    "for acoustic speaker attribution.\n\n")
        if diar:
            f.write("## Voices (acoustic clusters - map to names in speakers.md)\n\n| Voice | Talk time | Share | First heard | Sample |\n|---|---|---|---|---|\n")
        for s in sorted(talk, key=lambda k: -talk[k]):
            long_turns = sorted((t for t in turns if t["speaker"] == s), key=lambda t: -len(t["words"]))[:1]
            sample = (" ".join(long_turns[0]["words"])[:140] + "...") if long_turns else ""
            f.write(f"| {s} | {hms(talk[s])} | {talk[s] / total:.0%} | {hms(first[s])} | {sample.replace('|', '/')} |\n")
        f.write("\n## Scenes\n\n| # | Start | End | Keyframe | Transcript lines | Voices |\n|---|---|---|---|---|---|\n")
        for sc in scenes:
            lo, hi = bisect.bisect_left(ltimes, sc["start"]), bisect.bisect_left(ltimes, sc["end"])
            rng = f"{lids[lo]}-{lids[hi - 1]}" if hi > lo else "-"
            share = {}
            for d in diar:
                ov = min(d["end"], sc["end"]) - max(d["start"], sc["start"])
                if ov > 0:
                    share[d["speaker"]] = share.get(d["speaker"], 0) + ov
            tot = sum(share.values()) or 1
            top = ", ".join(f"{k} {v / tot:.0%}" for k, v in sorted(share.items(), key=lambda x: -x[1])[:3])
            frame = sc["frame"] or f"(same as {sc['same_as']})"
            f.write(f"| {sc['id']} | {hms(sc['start'])} | {hms(sc['end'])} | {frame} | {rng} | {top} |\n")
    log("align: media_index.md written")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--model", default="base")  # timestamps only: the official transcript stays the reference text
    # auto = read the language(s) from _analysis/transcript.txt; or force a code (en, fr, de, es ...) or multi
    ap.add_argument("--language", default="auto")
    ap.add_argument("--voices", action="store_true", help="add local speech timing + acoustic voice detection")
    ap.add_argument("--num-speakers", type=int, default=-1)
    ap.add_argument("--cluster-threshold", type=float, default=0.5)
    ap.add_argument("--max-frames", type=int, default=120)
    ap.add_argument("--steps", default="")
    ap.add_argument("--force", default="")
    a = ap.parse_args()
    steps = set(filter(None, a.steps.split(","))) or ({"media", "frames", "align"} | ({"asr", "diar"} if a.voices else set()))
    force = set(filter(None, a.force.split(",")))

    folder = Path(a.folder)
    video = find_media(folder)
    if not video:
        print(f"NO_MEDIA in {folder}")
        return 1
    adir = folder / "_analysis"
    adir.mkdir(exist_ok=True)
    cache = cache_dir(folder, video)
    log(f"media: {video.name}")
    if "diar" in steps and a.num_speakers < 1:
        log("WARNING --num-speakers not given: with a single room microphone automatic clustering splits the "
            "session into dozens of false voices. Give the number of people present (upper bound).")

    meta = step_media(video, cache, a.interval)
    (adir / "media_meta.json").write_text(json.dumps(
        {k: meta[k] for k in ("video", "duration", "interval", "has_video")}, indent=1), encoding="utf-8")

    hints = ""
    gl = folder.parent / "_context" / "glossary.md"
    if gl.exists():
        m = re.search(r"^ASR-HINTS:\s*(.+)$", gl.read_text(encoding="utf-8"), re.M)
        hints = m.group(1).strip() if m else ""

    def cached(name, step, fn):
        p = adir / name
        if p.exists() and step not in force:
            return json.loads(p.read_text(encoding="utf-8"))
        return fn(p) if step in steps else []

    language = a.language
    if language == "auto" and "asr" in steps:
        shares = detect_languages(adir / "transcript.txt")
        top = next(iter(shares), "en")
        language = top if shares.get(top, 1) >= 0.9 else "multi"
        log("language: " + (", ".join(f"{lg} {s:.0%}" for lg, s in shares.items()) or "no transcript, assuming en")
            + f" -> {language}")
    asr = cached("asr.json", "asr", lambda p: step_asr(meta["wav"], p, a.model, hints, language))
    diar = cached("diarization.json", "diar",
                  lambda p: step_diar(meta["wav"], p, a.num_speakers, a.cluster_threshold))
    scenes = cached("scenes.json", "frames",
                    lambda p: step_frames(meta["raw_frames"], adir / "frames", a.interval, a.max_frames, p)
                    if meta["has_video"] else [])
    if "align" in steps:
        step_align(adir, asr, diar, scenes, meta)
    log("pipeline complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
