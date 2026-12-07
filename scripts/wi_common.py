"""Shared paths and helpers of the workshop-insights scripts. Standard library only.

Two places hold data:
  - the PROJECT (the mission folder the user works in): transcripts, _analysis/, _context/, _knowledge/, deliverables/
  - the DATA HOME (user level, never inside a repository): the Python environment, the models, the media cache and
    everything PRIVATE to a mission (real values of personal data, untouched keyframes, voice prints).

DATA HOME: $WORKSHOP_INSIGHTS_HOME if set, else
  Windows  %LOCALAPPDATA%\\workshop-insights
  macOS    ~/Library/Application Support/workshop-insights
  Linux    $XDG_DATA_HOME/workshop-insights  (default ~/.local/share/workshop-insights)
No administrator rights are needed anywhere.
"""
import os
import re
import sys
import time
from pathlib import Path

APP = "workshop-insights"
MEDIA_EXT = (".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi", ".m4a", ".mp3", ".wav", ".ogg", ".flac")
TRANSCRIPT_EXT = (".docx", ".vtt", ".srt", ".txt")


def data_home() -> Path:
    env = os.environ.get("WORKSHOP_INSIGHTS_HOME")
    if env:
        return Path(env)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / APP
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / APP


def venv_python() -> Path:
    v = data_home() / "venv"
    return v / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def models_dir() -> Path:
    return data_home() / "models"


def project_root(start=None) -> Path:
    """The mission folder: $WI_PROJECT, else the nearest parent holding mission.yaml or _context/, else cwd."""
    env = os.environ.get("WI_PROJECT")
    if env:
        return Path(env).resolve()
    p = Path(start or os.getcwd()).resolve()
    for cand in (p, *p.parents):
        if (cand / "mission.yaml").exists() or (cand / "_context").is_dir():
            return cand
    return p


def mission_id(root=None) -> str:
    root = Path(root) if root else project_root()
    return mission_value("id", root=root) or re.sub(r"[^A-Za-z0-9._-]+", "_", root.name)


def private_dir(root=None) -> Path:
    """Private, per-mission storage outside the project (real values live here and nowhere else)."""
    d = data_home() / "missions" / mission_id(root)
    d.mkdir(parents=True, exist_ok=True)
    return d


def mission_value(key, default=None, root=None):
    """Read one scalar of mission.yaml without a YAML parser: the LAST path segment is matched as `key: value`.
    Use dotted keys only for readability ("sharing.publish" looks for a line `publish: ...`)."""
    root = Path(root) if root else project_root()
    f = root / "mission.yaml"
    if not f.exists():
        return default
    leaf = key.split(".")[-1]
    m = re.search(rf"(?m)^\s*{re.escape(leaf)}\s*:\s*([^#\n]*)", f.read_text(encoding="utf-8", errors="ignore"))
    if not m:
        return default
    v = m.group(1).strip().strip("'\"")
    return v if v != "" else default


def truthy(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on", "y")


def workshops(root=None):
    """Workshop folders = direct sub-folders of the project that hold a transcript or a recording."""
    root = Path(root) if root else project_root()
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))):
        files = [f for f in d.iterdir() if f.is_file() and not f.name.startswith("~$")]
        if any(f.suffix.lower() in MEDIA_EXT + TRANSCRIPT_EXT for f in files) or (d / "_analysis").is_dir():
            out.append(d)
    return out


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def hms(t):
    t = int(max(0, t))
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def utf8_stdio():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
