"""Extract a workshop transcript (.docx Teams / .vtt / .srt / .txt) into a numbered plain-text file.

Usage:  python extract_transcript.py "<workshop folder>" [--source <file>]
Output: <workshop folder>/_analysis/transcript.txt
          L001 | text                         numbered lines: the traceability reference of every deliverable
          @@ SPEAKER-LABEL: <name> @ <ts>     speaker label of the meeting tool (NOT reliable with a single room mic)
          @@ TIME @ <ts>                      time marker when the source has timestamps but no speaker
Prints mode=SINGLE_MIC | MULTI_SPEAKER_LABELS | NO_LABELS and the language shares.
Standard library only, so it runs with any Python 3.
"""
import html
import re
import sys
import zipfile
from pathlib import Path

SPEAKER_RE = re.compile(r"^(?P<name>.{2,80}?)\s{2,}(?P<ts>\d{1,2}:\d{2}(?::\d{2})?)\s*$")
CUE_RE = re.compile(r"^((?:\d{1,2}:)?\d{2}:\d{2})[.,]\d{3}\s+-->\s+")
VTT_VOICE_RE = re.compile(r"^<v\s+([^>]+)>(.*?)(</v>)?$")
NOISE_RE = re.compile(r"(?i)(a commencé la transcription|arrêt de la transcription|started transcription|"
                      r"stopped transcription|hat die transkription|inició la transcripción|detuvo la transcripción)")
STOPWORDS = {
    "en": {"the", "and", "is", "it", "that", "this", "we", "you", "have", "to", "of", "so", "because", "what"},
    "fr": {"le", "la", "les", "est", "et", "je", "on", "que", "pas", "c'est", "des", "donc", "ça", "une", "en"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ich", "wir", "sie", "ein", "eine", "auch", "dann", "oder"},
    "es": {"el", "los", "las", "es", "y", "que", "no", "una", "pero", "porque", "entonces", "esto", "muy", "aquí"},
    "it": {"il", "che", "non", "per", "sono", "anche", "questo", "della", "perché", "quindi", "abbiamo", "più"},
    "pt": {"não", "que", "uma", "para", "com", "isso", "mas", "porque", "então", "também", "nós", "muito"},
    "nl": {"het", "een", "niet", "dat", "ook", "maar", "dus", "wij", "voor", "zijn", "omdat", "deze"},
}


def detect_languages(lines):
    """Share of lines per language (stop-word vote). Rough, but enough to choose the ASR language."""
    votes = {}
    for line in lines:
        words = re.findall(r"[a-zà-ÿ']+", line.lower())
        if len(words) < 4:
            continue
        score = {lg: sum(w in sw for w in words) for lg, sw in STOPWORDS.items()}
        best = max(score, key=score.get)
        if score[best] >= 2:
            votes[best] = votes.get(best, 0) + 1
    total = sum(votes.values()) or 1
    return {lg: n / total for lg, n in sorted(votes.items(), key=lambda kv: -kv[1])}


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = xml.replace("</w:p>", "\n")
    xml = re.sub(r"<w:br\s*/>", "\n", xml)
    xml = re.sub(r"<w:tab\s*/>", "   ", xml)
    text = html.unescape(re.sub(r"<[^>]+>", "", xml))
    return [ln.strip() for ln in text.split("\n")]


def secs(ts):
    p = [int(x) for x in ts.split(":")]
    return p[-1] + 60 * p[-2] + (3600 * p[-3] if len(p) > 2 else 0)


def read_cues(path):
    """WebVTT and SubRip. Speaker cues become label lines; otherwise a time marker every 30 s at most."""
    out, ts, last_mark = [], None, -999
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        ln = raw.strip()
        if not ln or ln == "WEBVTT" or ln.startswith(("NOTE", "Kind:", "Language:")) or ln.isdigit() \
                or re.fullmatch(r"[0-9a-f-]{20,}(/\d+-\d+)?", ln):
            continue
        m = CUE_RE.match(ln)
        if m:
            ts = m.group(1)
            continue
        v = VTT_VOICE_RE.match(ln)
        if v:
            out.append(f"{v.group(1).strip()}   {ts or '0:00'}")
            out.append(re.sub(r"<[^>]+>", "", v.group(2)).strip())
            last_mark = secs(ts) if ts else last_mark
        else:
            if ts and secs(ts) - last_mark >= 30:
                out.append(f"@@ TIME @ {ts}")
                last_mark = secs(ts)
            out.append(re.sub(r"<[^>]+>", "", ln).strip())
    return out


def pick_source(folder):
    cands = [p for ext in ("*.docx", "*.vtt", "*.srt", "*.txt") for p in sorted(folder.glob(ext))
             if not p.name.startswith("~$") and p.stem.lower() not in ("readme", "notes", "note")]
    return cands[0] if cands else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    folder = Path(args[0])
    src = Path(sys.argv[sys.argv.index("--source") + 1]) if "--source" in sys.argv else pick_source(folder)
    if not src or not src.exists():
        print(f"NO_TRANSCRIPT in {folder}")
        return 1
    ext = src.suffix.lower()
    if ext == ".docx":
        lines = read_docx(src)
    elif ext in (".vtt", ".srt"):
        lines = read_cues(src)
    else:
        lines = [ln.strip() for ln in src.read_text(encoding="utf-8-sig", errors="replace").splitlines()]
    lines = [ln for ln in lines if ln]

    header, body, labels = [], [], []
    for i, ln in enumerate(lines):
        m = SPEAKER_RE.match(ln)
        if ln.startswith("@@ TIME"):
            body.append(ln)
        elif m:
            labels.append(m.group("name").strip())
            body.append(f"@@ SPEAKER-LABEL: {m.group('name').strip()} @ {m.group('ts')}")
        elif re.fullmatch(r"\d{9,}", ln) or NOISE_RE.search(ln):
            header.append(ln)          # technical noise of the meeting tool
        elif i < 4 and not body and ext == ".docx":
            header.append(ln)          # title / date / duration
        else:
            body.append(ln)

    out_dir = folder / "_analysis"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / "transcript.txt"
    n, text_lines = 0, [ln for ln in body if not ln.startswith("@@ ")]
    width = max(3, len(str(len(text_lines))))
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"# source: {src.name}\n")
        for h in header:
            f.write(f"# meta: {h}\n")
        for ln in body:
            if ln.startswith("@@ "):
                f.write(ln + "\n")
            else:
                n += 1
                f.write(f"L{n:0{width}d} | {ln}\n")

    distinct = sorted(set(labels))
    mode = "NO_LABELS" if not distinct else "SINGLE_MIC" if len(distinct) == 1 else "MULTI_SPEAKER_LABELS"
    shares = detect_languages(text_lines)
    print(f"source={src.name}")
    print(f"output={out}")
    print(f"lines={n} words={sum(len(t.split()) for t in text_lines)} speaker_labels={len(labels)} distinct={len(distinct)}")
    print("languages=" + (", ".join(f"{lg} {s:.0%}" for lg, s in shares.items()) or "undetermined"))
    print(f"mode={mode}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
