"""Local processing queue for the recordings of a mission. Runs offline and independently of Claude Code.

Usage (from the mission folder, with the environment's Python):
  python queue_run.py [--items "folder|speakers|language;folder|speakers|language"] [--voices] [--interval 10]
                      [--detach]
  python queue_run.py --status

Without --items: every workshop folder that holds a recording. `speakers` and `language` are optional
(`folder||fr`); speakers only matter with --voices.
Pass 1 (fast): transcript extraction + keyframes of every workshop, so that image analysis can start early.
Pass 2 (--voices only, long): speech timing, voice detection and alignment, ONE recording at a time
(two in parallel share the CPU and do not finish sooner).
--detach restarts the queue as a background process that survives the end of the Claude Code session.
Progress: _context/queue.log (last line `QUEUE END` when finished).
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import project_root, utf8_stdio, workshops  # noqa: E402
import media_pipeline as mp  # noqa: E402

HERE = Path(__file__).parent


def main():
    utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", default="")
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--detach", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    root = project_root()
    logf = root / "_context" / "queue.log"
    logf.parent.mkdir(exist_ok=True)
    if a.status:
        lines = logf.read_text(encoding="utf-8", errors="replace").splitlines() if logf.exists() else []
        marks = [ln for ln in lines if any(k in ln for k in ("QUEUE", " START ", " DONE ", " FAILED ", " SKIP "))]
        print("\n".join(marks[-12:]) or "no queue has run")
        print("state:", "finished" if lines and "QUEUE END" in lines[-1] else "running or interrupted" if lines else "-")
        return 0
    if a.detach:
        args = [sys.executable, str(Path(__file__).resolve())] + [x for x in sys.argv[1:] if x != "--detach"]
        kw = dict(cwd=str(root), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if sys.platform == "win32":
            kw["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        else:
            kw["start_new_session"] = True
        p = subprocess.Popen(args, **kw)
        print(f"queue started in the background (pid {p.pid}); follow {logf}")
        return 0

    if a.items:
        queue = []
        for it in filter(None, a.items.split(";")):
            p = (it.split("|") + ["", ""])[:3]
            queue.append((root / p[0].strip(), p[1].strip(), p[2].strip() or "auto"))
    else:
        queue = [(w, "", "auto") for w in workshops(root) if mp.find_media(w)]

    env = dict(os.environ, PYTHONIOENCODING="utf-8", WI_PROJECT=str(root))
    if a.voices:
        env.setdefault("HF_HUB_OFFLINE", "1")           # models are on disk: never reach for the hub

    def note(text):
        with logf.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%d/%m %H:%M:%S')} {text}\n")

    def run(args):
        with logf.open("a", encoding="utf-8") as f:
            return subprocess.run([sys.executable, *map(str, args)], cwd=str(root), env=env, stdout=f,
                                  stderr=subprocess.STDOUT).returncode

    note("QUEUE START: " + ", ".join(w.name for w, _, _ in queue) + (" [voices]" if a.voices else " [light]"))
    for w, _, _ in queue:                               # pass 1: transcripts and keyframes
        ad = w / "_analysis"
        if not (ad / "transcript.txt").exists():
            run([HERE / "extract_transcript.py", w])
        if mp.find_media(w) and not (ad / "scenes.json").exists():
            note(f"FRAMES START {w.name}")
            rc = run([HERE / "media_pipeline.py", w, "--interval", a.interval, "--steps", "media,frames,align"])
            note(f"FRAMES {'DONE' if rc == 0 else 'FAILED'} {w.name}")
    if a.voices:                                        # pass 2: audio, one recording at a time
        for w, speakers, language in queue:
            ad = w / "_analysis"
            if not mp.find_media(w):
                continue
            if (ad / "diarization.json").exists() and (ad / "asr.json").exists():
                note(f"SKIP {w.name} (voices already done)")
                continue
            note(f"VOICES START {w.name}")
            args = [HERE / "media_pipeline.py", w, "--voices", "--interval", a.interval, "--language", language]
            if speakers:
                args += ["--num-speakers", speakers]
            rc = run(args)
            note(f"VOICES {'DONE' if rc == 0 and (ad / 'diarization.json').exists() else 'FAILED'} {w.name}")
    note("QUEUE END")
    return 0


if __name__ == "__main__":
    sys.exit(main())
