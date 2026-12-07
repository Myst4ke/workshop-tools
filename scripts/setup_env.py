"""Create or complete the user-level environment of workshop-insights. Standard library only, no admin rights.

Usage (run with ANY Python 3.10+):
  python setup_env.py                 base: registers (xlsx), .docx anonymisation
  python setup_env.py --with frames   + keyframes from recordings (ffmpeg, image comparison)          ~150 MB
  python setup_env.py --with voices   + local speech-to-text timing and voice detection (optional)   ~600 MB
  python setup_env.py --with ocr      + OCR of keyframes, needed to pseudonymise them                 ~250 MB
  python setup_env.py --with all
  python setup_env.py --check         print what is installed and exit

Everything goes to the DATA HOME (see wi_common.py). Safe to re-run: only what is missing is installed.
After this, every other script must be run with the printed interpreter (`python wi_common.py` is not needed:
`python setup_env.py --python` prints its path).
"""
import argparse
import subprocess
import sys
import tarfile
import urllib.request
import venv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import data_home, models_dir, venv_python  # noqa: E402

PACKAGES = {
    "base": ["python-docx", "openpyxl"],
    "frames": ["imageio-ffmpeg", "numpy", "pillow"],
    "voices": ["imageio-ffmpeg", "numpy", "pillow", "faster-whisper", "sherpa-onnx"],
    "ocr": ["numpy", "pillow", "rapidocr-onnxruntime"],
}
IMPORTS = {"python-docx": "docx", "openpyxl": "openpyxl", "imageio-ffmpeg": "imageio_ffmpeg", "numpy": "numpy",
           "pillow": "PIL", "faster-whisper": "faster_whisper", "sherpa-onnx": "sherpa_onnx",
           "rapidocr-onnxruntime": "rapidocr_onnxruntime"}
SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEG_URL = f"{SHERPA}/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
# "recongition" is the actual (misspelled) name of the upstream release tag
EMB_URL = f"{SHERPA}/speaker-recongition-models/3dspeaker_speech_eres2net_sv_en_voxceleb_16k.onnx"


def have(py, module):
    return subprocess.run([str(py), "-c", f"import {module}"], capture_output=True).returncode == 0


def status(py):
    rows = []
    for group, pkgs in PACKAGES.items():
        ok = py.exists() and all(have(py, IMPORTS[p]) for p in pkgs)
        rows.append((group, ok))
    m = models_dir()
    rows.append(("voice models", (m / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx").exists()
                 and (m / "emb_en.onnx").exists()))
    return rows


def download(url, dest):
    print(f"download {url.rsplit('/', 1)[-1]} ...", flush=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.replace(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with", dest="extras", action="append", default=[],
                    choices=["frames", "voices", "ocr", "all"])
    ap.add_argument("--whisper", default="base", help="speech-to-text model fetched for --with voices")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--python", action="store_true", help="print the interpreter path and exit")
    a = ap.parse_args()
    py = venv_python()
    if a.python:
        print(py)
        return 0
    if a.check:
        print(f"data home: {data_home()}\npython:    {py} ({'present' if py.exists() else 'MISSING'})")
        for name, ok in status(py):
            print(f"  {name:13s} {'ok' if ok else 'missing'}")
        return 0

    groups = {"base"} | ({"frames", "voices", "ocr"} if "all" in a.extras else set(a.extras))
    data_home().mkdir(parents=True, exist_ok=True)
    if not py.exists():
        print(f"creating the environment in {data_home() / 'venv'}", flush=True)
        venv.EnvBuilder(with_pip=True).create(data_home() / "venv")
    wanted = sorted({p for g in groups for p in PACKAGES[g]})
    missing = [p for p in wanted if not have(py, IMPORTS[p])]
    if missing:
        print("installing: " + ", ".join(missing), flush=True)
        subprocess.run([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *missing], check=True)

    if "voices" in groups:
        m = models_dir()
        m.mkdir(parents=True, exist_ok=True)
        if not (m / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx").exists():
            tar = m / "seg.tar.bz2"
            download(SEG_URL, tar)
            with tarfile.open(tar) as t:
                t.extractall(m)
            tar.unlink()
        if not (m / "emb_en.onnx").exists():
            download(EMB_URL, m / "emb_en.onnx")
        code = ("import os; os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING']='1';"
                "from huggingface_hub import snapshot_download;"
                f"snapshot_download('Systran/faster-whisper-{a.whisper}', cache_dir=r'{m / 'hf'}')")
        subprocess.run([str(py), "-c", code], check=True)
    for name, ok in status(py):
        print(f"  {name:13s} {'ok' if ok else 'not installed'}")
    print(f"ENV OK\npython: {py}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
