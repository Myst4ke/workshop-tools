"""OCR the keyframes of one workshop (or of every workshop), locally. First step of frame pseudonymisation.

Usage (from the mission folder, or with WI_PROJECT set):
  python ocr_frames.py <workshop folder name> | --all

Output, OUTSIDE the project (it holds real values): <private folder>/frames_pseudo/ocr/<workshop>/<frame>.json
  = [[x0, y0, x1, y1, text, confidence], ...] in the pixel coordinates of the frame.
Frames already processed are skipped. About 3 to 5 s per frame on a laptop CPU.
Needs `setup_env.py --with ocr`.

The OCR always reads the ORIGINAL frames: once `pseudonymise_frames.py apply` has run, the originals are the
copies kept in <private folder>/frames_pseudo/orig/<workshop>/.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wi_common import private_dir, project_root, utf8_stdio, workshops  # noqa: E402

SCALE = 2.0


def main():
    utf8_stdio()
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    import cv2
    from rapidocr_onnxruntime import RapidOCR
    root = project_root()
    base = private_dir(root) / "frames_pseudo"
    names = [w.name for w in workshops(root)] if sys.argv[1] == "--all" else [sys.argv[1].strip("\\/")]
    eng, done = RapidOCR(), 0
    for ws in names:
        orig = base / "orig" / ws
        src = orig if orig.is_dir() and any(orig.glob("*.jpg")) else root / ws / "_analysis" / "frames"
        files = sorted(glob.glob(str(src / "*.jpg")))
        out = base / "ocr" / ws
        out.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(files):
            o = out / (os.path.basename(p)[:-4] + ".json")
            if o.exists():
                continue
            im = cv2.imread(p)
            res, _ = eng(cv2.resize(im, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC))
            rows = []
            for box, txt, conf in (res or []):
                xs, ys = [q[0] / SCALE for q in box], [q[1] / SCALE for q in box]
                rows.append([round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys)), txt, round(float(conf), 3)])
            json.dump(rows, open(o, "w", encoding="utf-8"), ensure_ascii=False)
            done += 1
            if i % 20 == 0:
                print(f"{ws}: {i + 1}/{len(files)}", flush=True)
        print(f"{ws}: {len(files)} frame(s), source {'private originals' if src == orig else 'project frames'}", flush=True)
    print(f"OCR END ({done} new)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
