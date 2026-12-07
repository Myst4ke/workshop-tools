"""Scan files that are about to be shared for personal-data patterns and for known real values.

Usage:  python pii_scan.py <file or folder> [<file or folder> ...] [--strict]
        (default target: the deliverables folder and _knowledge/ of the mission)
Prints  file | part | kind:value | context   and  TOTAL HITS n.   Exit code 1 when there are hits.

Scans .md .html .txt .json .csv .xlsx .pptx .docx. Patterns: e-mail, IBAN, digit strings of 8+ digits, internal
URLs, dates of birth. Hits whose context contains a declared fictitious marker are ignored
(defaults below + the list `fictitious_markers` given one per line in <private folder>/anonymisation/fictitious.txt).
Known real values (one per line, lower case) are read from <private folder>/anonymisation/known_real_values.txt
and from every anonymisation / pseudonymisation mapping of the mission: they are searched literally.
This is a safety net, not a proof: a human still reads what goes out.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import mission_value, private_dir, project_root, utf8_stdio  # noqa: E402

FICTITIOUS = ["mustermann", "musterfrau", "musterstadt", "beispiel", "example", "exemple", "john doe", "jane doe",
              "dupont", "0000 0000", "00000000", "xx00", "de00", "fr00", "es00", "gb00", "fictitious", "fictif"]
PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[ ]?(?:[A-Z0-9]{4}[ ]?){3,7}[A-Z0-9]{0,4}\b"),
    "long number": re.compile(r"(?<![\d.,#])\d{8,}(?![\d.,])"),
    "url": re.compile(r"https?://[^\s\"'<>)]+"),
    "date of birth": re.compile(r"(?i)(geb|born|birth|né le|née le|nacid)[^\n]{0,25}\b\d{2}[./-]\d{2}[./-](19|20)\d{2}\b"),
}
PUBLIC_URL = ("schemas.", "purl.org", "w3.org", "microsoft.com", "fonts.googleapis", "fonts.gstatic", "cdn.jsdelivr",
              "unpkg.com", "cdnjs.", "claude.ai", "github.com")
EXT = (".md", ".html", ".txt", ".json", ".csv", ".xlsx", ".pptx", ".docx")


def texts(path):
    if path.suffix in (".md", ".html", ".txt", ".json", ".csv"):
        t = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix == ".html":
            t = re.sub(r"(?s)@font-face\s*{.*?}", " ", t)
            t = re.sub(r"(?s)url\(data:[^)]*\)|src=\"data:[^\"]*\"", " ", t)
            t = re.sub(r"<[^>]+>", " ", t)
        yield "text", t
    else:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".xml") and any(k in n for k in ("slides/slide", "sharedStrings", "worksheets/sheet",
                                                               "notesSlides", "comments", "word/document", "docProps/")):
                    yield n, re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8", errors="ignore"))


def known_values(priv):
    vals, d = set(), priv / "anonymisation"
    f = d / "known_real_values.txt"
    if f.exists():
        vals |= {ln.strip().lower() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()}
    for mp in list(d.glob("*.json")) + list((priv / "frames_pseudo" / "map").glob("*.json")):
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for e in (data.get("entries", []) if isinstance(data, dict) else data):
            if isinstance(e, dict) and len(str(e.get("real", "")).strip()) >= 5:
                vals.add(str(e["real"]).strip().lower())
    return sorted(vals)


def main():
    utf8_stdio()
    root = project_root()
    priv = private_dir(root)
    targets = [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
    if not targets:
        targets = [root / (mission_value("deliverables_dir", "deliverables", root)), root / "_knowledge"]
    fict = list(FICTITIOUS)
    ff = priv / "anonymisation" / "fictitious.txt"
    if ff.exists():
        fict += [ln.strip().lower() for ln in ff.read_text(encoding="utf-8").splitlines() if ln.strip()]
    known = known_values(priv)
    hits = 0
    files = []
    for t in targets:
        files += [t] if t.is_file() else sorted(f for f in t.rglob("*") if f.is_file()) if t.exists() else []
    for f in files:
        if f.suffix.lower() not in EXT or f.name.startswith("~$"):
            continue
        for part, t in texts(f):
            low = t.lower()
            for k in known:
                for m in re.finditer(r"(?<!\w)" + re.escape(k) + r"(?!\w)", low):
                    print(f"{f} | {part} | KNOWN REAL VALUE (position {m.start()}) | not printed")
                    hits += 1
            for kind, rx in PATTERNS.items():
                for m in rx.finditer(t):
                    val = m.group(0)
                    ctx = t[max(0, m.start() - 40):m.end() + 40].replace("\n", " ")
                    if any(x in ctx.lower() for x in fict):
                        continue
                    if kind == "url" and any(x in val for x in PUBLIC_URL):
                        continue
                    print(f"{f} | {part} | {kind}:{val} | {ctx}")
                    hits += 1
    print("TOTAL HITS", hits, f"(files scanned: {len(files)}, known real values searched: {len(known)})")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
