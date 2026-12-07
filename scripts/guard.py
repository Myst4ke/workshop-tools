"""PreToolUse guard of workshop-insights: keeps real recordings, voices and non-pseudonymised keyframes
out of git commits and out of anything published.

Reads the hook JSON on stdin. Denies (JSON on stdout, exit 0) when, inside a mission folder (mission.yaml):
  - `git commit` would include a recording, a voice extract, or a keyframe of a workshop whose frames are not
    marked pseudonymised and checked (<workshop>/_analysis/frames/.pseudonymised, see pseudonymise_frames.py);
  - an MCP tool call (publication, upload, message, file sharing ...) references such a file;
  - an artifact is published while mission.yaml says `publish: false`.
Anything else passes silently. The guard fails open: if it cannot decide, it does not block.
Standard library only.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import MEDIA_EXT, mission_value, truthy  # noqa: E402

FRAME_RE = re.compile(r"([^\s\"'|<>*?]*?)[\\/]_analysis[\\/]frames[\\/][^\s\"'|<>]*\.(?:jpe?g|png)", re.I)
VOICE_RE = re.compile(r"_analysis[\\/]voices[\\/]", re.I)


def find_root(cwd):
    p = Path(cwd).resolve()
    for c in (p, *p.parents):
        if (c / "mission.yaml").exists():
            return c
    return None


def frames_clean(frames_dir):
    m = Path(frames_dir) / ".pseudonymised"
    if not m.exists():
        return False
    try:
        st = json.loads(m.read_text(encoding="utf-8"))
    except Exception:
        return False
    return bool(st.get("checked")) and (st.get("left") == 0 or st.get("accepted") is True)


def risky(path_str, root):
    """Reason why this path must not leave the machine, or None."""
    s = path_str.replace("\\", "/")
    if Path(s).suffix.lower() in MEDIA_EXT and "/_analysis/voices/" not in s:
        return "a workshop recording"
    if VOICE_RE.search(path_str):
        return "a voice extract (real voices)"
    m = re.search(r"^(.*?/?)_analysis/frames/[^/]+\.(?:jpe?g|png)$", s, re.I)
    if m:
        d = Path(m.group(1) or ".") / "_analysis" / "frames"
        d = d if d.is_absolute() else root / d
        if not frames_clean(d):
            return "a keyframe that is not pseudonymised and checked"
    return None


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def main():
    try:
        ev = json.load(sys.stdin)
    except Exception:
        return
    root = find_root(ev.get("cwd") or os.getcwd())
    if not root:
        return
    tool, inp = ev.get("tool_name", ""), ev.get("tool_input") or {}
    fix = ("Run the anonymise skill on that workshop (pseudonymise_frames.py apply + check), or leave these files "
           "out. Recordings and voice extracts never leave the machine.")

    if tool == "Bash":
        cmd = inp.get("command", "")
        if not re.search(r"\bgit\b[^|;&]*\bcommit\b", cmd):
            return
        try:
            staged = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--name-only", "--diff-filter=AM"],
                                    capture_output=True, text=True, timeout=20).stdout.splitlines()
            if re.search(r"\bcommit\b[^|;&]*\s-[a-zA-Z]*a", cmd):
                staged += subprocess.run(["git", "-C", str(root), "diff", "--name-only", "--diff-filter=AM"],
                                         capture_output=True, text=True, timeout=20).stdout.splitlines()
        except Exception:
            return
        bad = {}
        for f in staged:
            r = risky(f, root)
            if r:
                bad.setdefault(r, []).append(f)
        if bad:
            lines = "; ".join(f"{len(v)} file(s) that are {k} (e.g. {v[0]})" for k, v in bad.items())
            deny(f"workshop-insights guard: this commit would include {lines}. {fix} "
                 "Unstage them with `git restore --staged <path>`; the mission .gitignore should exclude them.")
        return

    if tool.startswith("mcp__"):
        blob = json.dumps(inp, ensure_ascii=False)
        if re.search(r"artifacts?__(publish|create|upload|edit|copy)", tool) and \
                not truthy(mission_value("publish", "false", root)):
            deny("workshop-insights guard: mission.yaml says `publish: false` for this mission, so nothing is "
                 "published as an artifact. Write the report as a local HTML file in the deliverables folder, or ask "
                 "the user whether to change `sharing.publish`.")
        hits = [m.group(0) for m in FRAME_RE.finditer(blob)] + \
               [m.group(0) for m in re.finditer(r"[^\s\"']*_analysis[\\/]+voices[\\/]+[^\s\"']*", blob)] + \
               [m.group(0) for m in re.finditer(r"[^\"']+\.(?:mp4|mkv|mov|webm|m4v|avi|m4a|mp3|wav)\b", blob, re.I)]
        for h in hits:
            r = risky(h.replace("\\\\", "\\"), root)
            if r:
                deny(f"workshop-insights guard: this call references {r} ({os.path.basename(h)}). {fix}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        pass
