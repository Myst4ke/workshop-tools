"""Replace personal data in a workshop's transcripts by fictitious values, from a mapping file.

Usage: python anonymise_transcript.py "<workshop folder>" "<mapping.json>" [--dry]

Mapping file (kept OUTSIDE the project, it contains the real values; convention:
<private folder of the mission>/anonymisation/<workshop>.json): a JSON list of
  {"real": "exact text", "fake": "replacement", "kind": "name|number|date|address|email|phone|iban|other",
   "context": "optional regex: replace only on lines matching it"}
Matching is case-insensitive on word boundaries, longest entries first; the replacement keeps the case style
of the match (UPPER, Title, lower). Files rewritten in place: the source .docx transcript(s) of the folder,
_analysis/transcript.txt, transcript_diarized.txt, asr_diarized.txt, asr.json, media_index.md.
"""
import json
import re
import sys
from pathlib import Path


def case_like(src, dst):
    if src.isupper() and len(src) > 1:
        return dst.upper()
    if src.islower():
        return dst.lower()
    return dst


def build(mapping):
    rules = []
    for m in sorted(mapping, key=lambda e: -len(e["real"])):
        real = m["real"].strip()
        if not real:
            continue
        pat = re.escape(real).replace(r"\ ", r"\s+")
        left = r"(?<![\w])" if re.match(r"\w", real) else ""
        right = r"(?![\w])" if re.search(r"\w$", real) else ""
        rules.append((re.compile(left + pat + right, re.I), m["fake"], re.compile(m["context"], re.I) if m.get("context") else None))
    return rules


def apply_line(line, rules, counter):
    for rx, fake, ctx in rules:
        if ctx and not ctx.search(line):
            continue
        line, n = rx.subn(lambda mo: case_like(mo.group(0), fake), line)
        counter[0] += n
    return line


def do_text(path, rules, dry):
    c = [0]
    out = [apply_line(l, rules, c) for l in path.read_text(encoding="utf-8").split("\n")]
    if c[0] and not dry:
        path.write_text("\n".join(out), encoding="utf-8", newline="\n")
    return c[0]


def do_asr_json(path, rules, dry):
    c = [0]
    data = json.loads(path.read_text(encoding="utf-8"))
    for seg in data:
        seg["text"] = apply_line(seg["text"], rules, c)
        for w in seg.get("words", []):
            w[0] = apply_line(w[0], rules, c)
        # multi-word entries cannot match word by word: rebuild the words from the cleaned text when counts agree
        toks = seg["text"].split()
        if len(toks) == len(seg.get("words", [])):
            for w, t in zip(seg["words"], toks):
                w[0] = t
    if c[0] and not dry:
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return c[0]


def do_docx(path, rules, dry):
    from docx import Document
    doc = Document(str(path))
    c = [0]

    def paras(container):
        for p in container.paragraphs:
            yield p
        for t in getattr(container, "tables", []):
            for row in t.rows:
                for cell in row.cells:
                    yield from paras(cell)

    for p in paras(doc):
        if not p.runs:
            continue
        before = c[0]
        new = apply_line(p.text, rules, c)
        if c[0] != before:
            p.runs[0].text = new
            for r in p.runs[1:]:
                r.text = ""
    if c[0] and not dry:
        doc.save(str(path))
    return c[0]


def main():
    folder, mapfile = Path(sys.argv[1]), Path(sys.argv[2])
    dry = "--dry" in sys.argv
    rules = build(json.loads(mapfile.read_text(encoding="utf-8")))
    a = folder / "_analysis"
    total = 0
    for d in folder.glob("*.docx"):
        n = do_docx(d, rules, dry); total += n; print(f"{n:5d}  {d.name}")
    for pat in ("*.vtt", "*.srt", "*.txt"):
        for d in folder.glob(pat):
            n = do_text(d, rules, dry); total += n; print(f"{n:5d}  {d.name}")
    for name in ("transcript.txt", "transcript_diarized.txt", "asr_diarized.txt", "media_index.md"):
        if (a / name).exists():
            n = do_text(a / name, rules, dry); total += n; print(f"{n:5d}  {name}")
    if (a / "asr.json").exists():
        n = do_asr_json(a / "asr.json", rules, dry); total += n; print(f"{n:5d}  asr.json")
    print(("DRY RUN, " if dry else "") + f"replacements: {total} with {len(rules)} rules")


if __name__ == "__main__":
    main()
