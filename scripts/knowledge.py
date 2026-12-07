"""The knowledge store of a mission (_knowledge/*.json): validation, open questions, coverage, exports.

Run from the mission folder (or set WI_PROJECT). Standard library only (xlsx export needs openpyxl, else CSV).

  python knowledge.py init                         create the empty store
  python knowledge.py validate [--layers as-is,issues,use-cases]
  python knowledge.py stats
  python knowledge.py coverage                     process x workshop matrix (markdown)
  python knowledge.py crosscheck                   what different workshops say on each system, side by side
  python knowledge.py report-data [--layers ...] [--out file.json | --inject report.html]
                                                   one JSON blob for the report; --inject replaces the block
                                                   between /*DATA-START*/ and /*DATA-END*/ of an HTML file
  python knowledge.py export [--out <dir>] [--labels labels.json]      registers: xlsx (or csv) + markdown

  python knowledge.py q add --text "..." [--kind gap|contradiction|figure|name|term|scope|decision]
                            [--workshop w] [--refs "L045-L052,kf_012"] [--for "who can answer"]
                            [--blocks "what it conditions"] [--by "who raised it"]
                            a source is required (several workshops: --refs "dms:L045; eclaims:L014,kf_005")
                            or --no-ref "why"; refused when an open question looks the same, unless --new
  python knowledge.py q reword Q-012 --text "..."  new wording (a tool renamed); the old one stays in history
  python knowledge.py q answer Q-012 --text "..." [--by "..."] [--source "mail of 3 Dec"]
  python knowledge.py q status Q-012 dropped|open|superseded [--note "..."] [--by "..."]
  python knowledge.py q for    Q-012 "client IT"   change who can answer
  python knowledge.py q note   Q-012 --note "..."
  python knowledge.py q list [--open] [--workshop w]
  python knowledge.py q render                     write QUESTIONS.md (open questions by addressee + history)

Store files: {"schema": 1, "items": [...]}. Every item has "id". Items of the as-is layer carry
"refs": [{"w": "<workshop id>", "lines": "L045-L052", "frames": ["kf_012"]}] and
"status": stated | seen | inferred | to-confirm | confirmed.
Questions are never deleted or rewritten: every change appends to their "history".
"""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import mission_value, project_root, utf8_stdio  # noqa: E402

LAYERS = {
    "as-is": ["workshops", "processes", "systems", "organisation", "rules", "figures"],
    "issues": ["issues"],
    "use-cases": ["use_cases", "building_blocks"],
    "always": ["questions", "decisions"],
}
STATUS = {"stated", "seen", "inferred", "to-confirm", "confirmed"}
Q_STATUS = {"open", "answered", "dropped", "superseded"}
ROOT = project_root()
KDIR = ROOT / "_knowledge"


def today():
    return time.strftime("%Y-%m-%d")


def load(name):
    p = KDIR / f"{name}.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("items", [])


def save(name, items):
    KDIR.mkdir(exist_ok=True)
    (KDIR / f"{name}.json").write_text(json.dumps({"schema": 1, "items": items}, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")


def active_layers(arg=None):
    raw = arg or mission_value("layers", "as-is, issues, use-cases", ROOT)
    got = [x.strip().strip("[]'\"") for x in re.split(r"[,\s]+", raw) if x.strip("[]'\" ,")]
    return [x for x in ("as-is", "issues", "use-cases") if x in got] or ["as-is"]


def walk_blocks(nodes):
    for n in nodes:
        yield n
        yield from walk_blocks(n.get("children", []))


# ---------------------------------------------------------------- init / validate
def cmd_init(a):
    for names in LAYERS.values():
        for n in names:
            if not (KDIR / f"{n}.json").exists():
                save(n, [])
    print(f"store ready: {KDIR}")


def cmd_validate(a):
    layers = active_layers(a.layers)
    err, warn = [], []
    data = {n: load(n) for names in LAYERS.values() for n in names}
    ws = {w["id"] for w in data["workshops"]}
    ids = {}
    for name, items in data.items():
        flat = list(walk_blocks(items)) if name == "building_blocks" else items
        seen = set()
        for it in flat:
            i = it.get("id")
            if not i:
                err.append(f"{name}: item without id ({str(it)[:60]})")
            elif i in seen:
                err.append(f"{name}: duplicate id {i}")
            seen.add(i)
        ids[name] = seen
    if not ws:
        warn.append("workshops.json is empty: references cannot be checked")

    def check_refs(name, it, required):
        refs = it.get("refs") or []
        if required and not refs:
            err.append(f"{name} {it.get('id')}: no source reference")
        for r in refs:
            if ws and r.get("w") not in ws:
                err.append(f"{name} {it.get('id')}: unknown workshop '{r.get('w')}'")
            if not r.get("lines") and not r.get("frames"):
                warn.append(f"{name} {it.get('id')}: reference to '{r.get('w')}' without lines or frames")
        if it.get("status") and it["status"] not in STATUS:
            err.append(f"{name} {it.get('id')}: status '{it['status']}' not in {sorted(STATUS)}")

    for name in ("processes", "systems", "organisation", "rules", "figures"):
        for it in data[name]:
            check_refs(name, it, required=True)
    for p in data["processes"]:
        for s in p.get("steps", []):
            if s.get("system") and s["system"] not in ids["systems"]:
                warn.append(f"processes {p['id']} step {s.get('n')}: system '{s['system']}' is not in systems.json")
    for s in data["systems"]:
        for ln in s.get("links", []):
            if ln.get("to") not in ids["systems"]:
                warn.append(f"systems {s['id']}: link to unknown system '{ln.get('to')}'")
    for f in data["figures"]:
        for c in f.get("contradicts", []):
            if c not in ids["figures"]:
                err.append(f"figures {f['id']}: contradicts unknown figure {c}")

    if "issues" in layers:
        for it in data["issues"]:
            check_refs("issues", it, required=True)
            if it.get("severity") not in (1, 2, 3):
                err.append(f"issues {it['id']}: severity must be 1, 2 or 3")
            if not it.get("severity_basis"):
                warn.append(f"issues {it['id']}: severity_basis missing (say what the estimate rests on)")
            for u in it.get("use_cases", []):
                if "use-cases" in layers and u not in ids["use_cases"]:
                    err.append(f"issues {it['id']}: unknown use case {u}")
            for f in it.get("figures", []):
                if f not in ids["figures"]:
                    err.append(f"issues {it['id']}: unknown figure {f}")
    elif data["issues"]:
        warn.append("issues.json is filled but the layer 'issues' is not active for this mission")
    if "use-cases" in layers:
        covered = set()
        for u in data["use_cases"]:
            if not u.get("issues"):
                err.append(f"use_cases {u['id']}: must address at least one issue")
            for i in u.get("issues", []):
                covered.add(i)
                if i not in ids["issues"]:
                    err.append(f"use_cases {u['id']}: unknown issue {i}")
            for k in ("value", "feasibility"):
                if u.get(k) is not None and u[k] not in (1, 2, 3, 4, 5):
                    err.append(f"use_cases {u['id']}: {k} must be 1..5")
        for i in data["issues"]:
            back = {u["id"] for u in data["use_cases"] if i["id"] in u.get("issues", [])}
            if set(i.get("use_cases", [])) != back:
                warn.append(f"issues {i['id']}: use_cases {sorted(i.get('use_cases', []))} differ from the "
                            f"use cases that list it {sorted(back)}")
        for n in walk_blocks(data["building_blocks"]):
            if n.get("difficulty") not in (1, 2, 3, 4):
                err.append(f"building_blocks {n.get('id')}: difficulty must be 1..4")
            for u in n.get("use_cases", []):
                if u not in ids["use_cases"]:
                    err.append(f"building_blocks {n.get('id')}: unknown use case {u}")
            for i in n.get("issues", []):
                if i not in ids["issues"]:
                    err.append(f"building_blocks {n.get('id')}: unknown issue {i}")
    elif data["use_cases"] or data["building_blocks"]:
        warn.append("use cases are filled but the layer 'use-cases' is not active for this mission")

    for q in data["questions"]:
        if q.get("status") not in Q_STATUS:
            err.append(f"questions {q.get('id')}: status '{q.get('status')}'")
        if not q.get("history"):
            err.append(f"questions {q.get('id')}: no history")
        if q.get("status") == "answered" and not q.get("answer"):
            err.append(f"questions {q.get('id')}: answered without an answer")
    for d in data["decisions"]:
        for q in d.get("closes", []):
            if q not in ids["questions"]:
                err.append(f"decisions {d.get('id')}: closes unknown question {q}")

    for w in warn:
        print("WARN ", w)
    for e in err:
        print("ERROR", e)
    print(f"validate: layers {layers} | {len(err)} error(s), {len(warn)} warning(s)")
    return 1 if err else 0


def cmd_stats(a):
    for names in LAYERS.values():
        for n in names:
            items = load(n)
            extra = ""
            if n == "questions":
                extra = "  (" + ", ".join(f"{s} {sum(1 for q in items if q['status'] == s)}" for s in sorted(Q_STATUS)) + ")"
            print(f"{n:16s} {len(list(walk_blocks(items))) if n == 'building_blocks' else len(items):4d}{extra}")
    print("active layers:", ", ".join(active_layers()))


# ---------------------------------------------------------------- questions (historised)
def next_id(items, prefix):
    n = max([int(m.group(1)) for i in items if (m := re.fullmatch(rf"{prefix}-(\d+)", i.get("id", "")))] or [0])
    return f"{prefix}-{n + 1:03d}"


def norm(t):
    return re.sub(r"[^a-z0-9à-ÿ]+", " ", t.lower()).strip()


def parse_refs(workshop, refs):
    out = []
    for chunk in (refs or "").split(";"):                  # "dms:L045-L052,kf_012; eclaims:L014" = two workshops
        chunk = chunk.strip()
        w, rest = (chunk.split(":", 1) if ":" in chunk else (workshop or "", chunk))
        parts = [p.strip() for p in rest.split(",") if p.strip()]
        if w.strip() and parts:
            out.append({"w": w.strip(), "lines": ", ".join(p for p in parts if p.upper().startswith("L")),
                        "frames": [p for p in parts if not p.upper().startswith("L")]})
    if not out and workshop:
        out.append({"w": workshop, "lines": "", "frames": []})
    return out


STOP = set("the a an of to in is are was were be and or for on by with what which who how does do it its that "
           "this as at from not no there their they has have".split())


def _tokens(t):
    return {w[:5] for w in norm(t).split() if w not in STOP and len(w) > 2}


def similar(qs, text, skip=None):
    """Open questions whose wording overlaps the given text (Jaccard on content words), best first."""
    a, out = _tokens(text), []
    for q in qs:
        if q is skip or q["status"] != "open":
            continue
        b = _tokens(q["text"])
        s = len(a & b) / min(len(a), len(b)) if a and b else 0     # share of the shorter question
        if (s >= 0.6 and len(a & b) >= 2) or (s >= 0.4 and len(a & b) >= 4):
            out.append((s, q))
    return [q for _, q in sorted(out, key=lambda x: -x[0])]


def find_q(qs, qid):
    for q in qs:
        if q["id"] == qid:
            return q
    sys.exit(f"unknown question {qid}")


def cmd_q(a):
    qs = load("questions")
    by = getattr(a, "by", None) or "analysis"
    if a.qcmd == "add":
        same = next((q for q in qs if norm(q["text"]) == norm(a.text)), None)
        refs = parse_refs(a.workshop, a.refs)
        if not same and not a.no_ref and not any(r.get("lines") or r.get("frames") for r in refs):
            sys.exit("a question needs its source: --workshop <id> --refs \"L045-L052\" (several workshops: "
                     "--refs \"dms:L045; eclaims:L014,kf_005\"), or --no-ref \"<why there is none>\"")
        near = [] if same or a.new else similar(qs, a.text)
        if near:
            sys.exit("NOT ADDED - an open question looks the same:\n"
                     + "\n".join(f"  {q['id']} {q['text']}" for q in near[:3])
                     + "\nRaise that one again (q add with ITS exact text and your refs: the event is recorded), "
                       "or pass --new if yours really is another question.")
        if same:                                       # asked again: keep one question, record the event
            same["refs"] += [r for r in refs if r not in same["refs"]]
            same["history"].append({"date": today(), "event": "raised again", "by": by,
                                    "note": a.workshop or ""})
            if same["status"] in ("dropped", "superseded"):
                same["status"] = "open"
                same["history"].append({"date": today(), "event": "reopened", "by": by, "note": ""})
            q = same
        else:
            q = {"id": next_id(qs, "Q"), "text": a.text, "kind": a.kind, "status": "open", "raised_on": today(),
                 "for": a.addressee or "", "blocks": a.blocks or "", "refs": refs, "answer": None,
                 "history": [{"date": today(), "event": "raised", "by": by,
                              "note": a.no_ref or a.workshop or ""}]}
            qs.append(q)
        print(q["id"], "(already known, event recorded)" if same else "added")
    elif a.qcmd == "answer":
        q = find_q(qs, a.id)
        if q.get("answer"):                            # a new answer never erases the previous one
            q["history"].append({"date": today(), "event": "previous answer replaced", "by": by,
                                 "note": q["answer"]["text"]})
        q["answer"] = {"text": a.text, "by": a.by or "", "source": a.source or "", "date": today()}
        q["status"] = "answered"
        q["history"].append({"date": today(), "event": "answered", "by": a.by or "", "note": a.text})
        print(q["id"], "answered")
    elif a.qcmd == "status":
        q = find_q(qs, a.id)
        if a.value not in Q_STATUS:
            sys.exit(f"status must be one of {sorted(Q_STATUS)}")
        q["history"].append({"date": today(), "event": f"status {q['status']} -> {a.value}", "by": by,
                             "note": a.note or ""})
        q["status"] = a.value
        print(q["id"], a.value)
    elif a.qcmd == "reword":
        q = find_q(qs, a.id)
        q["history"].append({"date": today(), "event": "reworded", "by": by, "note": q["text"]})
        q["text"] = a.text
        print(q["id"], "reworded (previous wording kept in its history)")
    elif a.qcmd == "for":
        q = find_q(qs, a.id)
        q["history"].append({"date": today(), "event": f"addressee '{q.get('for', '')}' -> '{a.addressee}'",
                             "by": by, "note": ""})
        q["for"] = a.addressee
        print(q["id"], "for", a.addressee)
    elif a.qcmd == "note":
        q = find_q(qs, a.id)
        q["history"].append({"date": today(), "event": "note", "by": by, "note": a.note})
        print(q["id"], "noted")
    elif a.qcmd == "list":
        for q in qs:
            if a.open and q["status"] != "open":
                continue
            if a.workshop and not any(r["w"] == a.workshop for r in q["refs"]):
                continue
            src = ", ".join(sorted({r["w"] for r in q["refs"]}))
            print(f"{q['id']} [{q['status']}] ({q['kind']}) {q['text']}  <- {src or 'no workshop'}"
                  + (f"  | for: {q['for']}" if q["for"] else ""))
        groups = {}
        for q in qs:
            if q["status"] == "open":
                groups[q["for"] or "(nobody)"] = groups.get(q["for"] or "(nobody)", 0) + 1
        if groups:
            print(f"\n{sum(groups.values())} open, {len(groups)} addressees: "
                  + "; ".join(f"{k} {v}" for k, v in sorted(groups.items(), key=lambda kv: -kv[1]))
                  + (".  Too many addressees: merge them with `q for <id> \"<addressee>\"`." if len(groups) > 6 else "."))
        seen = set()
        for q in qs:
            for o in similar(qs, q["text"], skip=q) if q["status"] == "open" else []:
                if (o["id"], q["id"]) not in seen:
                    seen.add((q["id"], o["id"]))
                    print(f"possible duplicate: {q['id']} / {o['id']}")
        noref = [q["id"] for q in qs if q["status"] == "open"
                 and not any(r.get("lines") or r.get("frames") for r in q["refs"])]
        if noref:
            print("open without source: " + ", ".join(noref))
        return 0
    elif a.qcmd == "render":
        return render_questions(qs)
    save("questions", qs)
    render_questions(qs, quiet=True)
    return 0


def ref_str(refs):
    return "; ".join(f"{r['w']}" + (f" [{r['lines']}]" if r.get("lines") else "")
                     + "".join(f" [{f}]" for f in r.get("frames", [])) for r in refs)


def render_questions(qs, quiet=False):
    out = ["# Open questions", "",
           f"Generated from `_knowledge/questions.json` on {today()} - do not edit by hand "
           "(use the questions skill, or `knowledge.py q ...`). Answer in the conversation or in `ANSWERS.md`.", ""]
    opened = [q for q in qs if q["status"] == "open"]
    out.append(f"**{len(opened)} open** / {len(qs)} raised since the start of the mission.\n")
    groups = {}
    for q in opened:
        groups.setdefault(q["for"] or "Addressee to be decided", []).append(q)
    for who in sorted(groups):
        out += [f"## {who}", "", "| ID | Question | Kind | Conditions | Source | Raised |", "|---|---|---|---|---|---|"]
        for q in groups[who]:
            out.append(f"| {q['id']} | {q['text']} | {q['kind']} | {q['blocks']} | {ref_str(q['refs'])} | {q['raised_on']} |")
        out.append("")
    closed = [q for q in qs if q["status"] != "open"]
    if closed:
        out += ["## Closed", "", "| ID | Question | Outcome | Answer | By / source | Date |", "|---|---|---|---|---|---|"]
        for q in closed:
            ans = q.get("answer") or {}
            out.append(f"| {q['id']} | {q['text']} | {q['status']} | {ans.get('text', '')} | "
                       f"{' / '.join(x for x in (ans.get('by'), ans.get('source')) if x)} | "
                       f"{ans.get('date') or q['history'][-1]['date']} |")
        out.append("")
    out += ["## History", ""]
    events = sorted(((h["date"], q["id"], h) for q in qs for h in q["history"]), key=lambda x: (x[0], x[1]))
    for d, qid, h in events:
        out.append(f"- {d} · {qid} · {h['event']}" + (f" · {h['by']}" if h.get("by") else "")
                   + (f" · {h['note']}" if h.get("note") else ""))
    (ROOT / "QUESTIONS.md").write_text("\n".join(out).replace("\r", "") + "\n", encoding="utf-8", newline="\n")
    if not quiet:
        print(f"QUESTIONS.md written: {len(opened)} open, {len(closed)} closed")
    return 0


# ---------------------------------------------------------------- coverage
def coverage_rows():
    ws, procs = load("workshops"), load("processes")
    rows = []
    for p in procs:
        per = {}
        for r in p.get("refs", []):
            per[r["w"]] = per.get(r["w"], "x")
        for w, level in (p.get("coverage") or {}).items():
            per[w] = level                                # outline | mapped | detailed, when the analysis says so
        rows.append((p, per))
    return ws, rows


def cmd_coverage(a):
    ws, rows = coverage_rows()
    if not ws or not rows:
        print("coverage needs workshops.json and processes.json")
        return 1
    short = {"outline": "o", "mapped": "M", "detailed": "D", "x": "x"}
    print("| Process | Detail | " + " | ".join(w["id"] for w in ws) + " | Gaps |")
    print("|---|---|" + "---|" * len(ws) + "---|")
    for p, per in rows:
        cells = [short.get(per.get(w["id"], ""), per.get(w["id"], "")) for w in ws]
        print(f"| {p['name']} | {p.get('detail', '')} | " + " | ".join(cells) + f" | {'; '.join(p.get('gaps', []))} |")
    used = {w for _, per in rows for w in per}
    orphan = [w["id"] for w in ws if w["id"] not in used]
    print("\nLegend: o outline, M mapped, D detailed, x referenced.")
    if orphan:
        print("Workshops that feed no process yet: " + ", ".join(orphan))
    thin = [p["name"] for p, per in rows if len(per) == 1 and p.get("detail") != "detailed"]
    if thin:
        print("Processes resting on a single workshop and not detailed: " + "; ".join(thin))
    return 0


def _ws(refs):
    return sorted({r.get("w", "?") for r in refs or []})


def _txt(v):
    return "; ".join(map(str, v)) if isinstance(v, list) else str(v or "")


def cmd_crosscheck(a):
    """Everything the store holds on each system, laid side by side with its source workshops, so that
    statements of different workshops that disagree can be seen. Finds nothing by itself: it is read."""
    systems = load("systems")
    if not systems:
        print("crosscheck needs systems.json")
        return 1
    name = {s["id"]: s.get("name", s["id"]) for s in systems}
    links = [(s["id"], ln) for s in systems for ln in s.get("links", [])]
    others = [(f, it) for f in ("rules", "figures", "organisation", "processes") for it in load(f)]
    blocks = 0
    for s in systems:
        mine = [(o, ln) for o, ln in links if o == s["id"] or ln.get("to") == s["id"]]
        words = [w for w in {norm(s.get("name", ""))} | {norm(x) for x in s.get("aliases", [])} if len(w) > 2]
        said = []
        for f, it in others:
            texts = [_txt(it.get(k)) for k in ("rule", "measures", "does", "name", "scope")]
            texts += [_txt(st.get(k)) for st in it.get("steps", []) if isinstance(st, dict)
                      for k in ("action", "rules", "input_output")
                      if st.get("system") == s["id"] or any(w in norm(_txt(st.get(k))) for w in words)]
            hit = [t for t in texts if t and any(w in f" {norm(t)} " for w in words)]
            if hit:
                said.append((f, it, hit))
        sources = set(_ws(s.get("refs"))) | {w for _, ln in mine for w in _ws(ln.get("refs"))} \
            | {w for _, it, _h in said for w in _ws(it.get("refs"))}
        flags = []
        if not s.get("owner"):
            flags.append("no owner")
        if not mine:
            flags.append("no link in or out")
        if len(sources) < 2 and not flags:
            continue
        blocks += 1
        print(f"\n## {s['id']} {s.get('name', '')}  [workshops: {', '.join(sorted(sources)) or '-'}]"
              + (f"  !! {', '.join(flags)}" if flags else ""))
        for k in ("role", "holds", "lacks", "owner", "problems", "announced_changes", "status"):
            if s.get(k):
                print(f"  {k}: {_txt(s[k])}")
        for o, ln in mine:
            print(f"  link {name.get(o, o)} -> {name.get(ln.get('to'), ln.get('to'))} ({ln.get('kind', '?')}): "
                  f"{ln.get('what', '')}  <- {ref_str(ln.get('refs', [])) or 'NO REF'}")
        for f, it, hit in said:
            print(f"  {f} {it.get('id')}: {hit[0][:220]}  <- {', '.join(_ws(it.get('refs')))}")
    pairs = {}
    for o, ln in links:
        pairs.setdefault(frozenset((o, ln.get("to"))), []).append((o, ln))
    both = {k: v for k, v in pairs.items() if len({w for _, ln in v for w in _ws(ln.get("refs"))}) > 1
            or len({(o, ln.get("kind")) for o, ln in v}) > 1}
    if both:
        print("\n## Pairs of systems described more than once (direction, nature or workshop differ)")
        for k, v in both.items():
            for o, ln in v:
                print(f"  {name.get(o, o)} -> {name.get(ln.get('to'), ln.get('to'))} ({ln.get('kind', '?')}): "
                      f"{ln.get('what', '')}  <- {ref_str(ln.get('refs', []))}")
            print("  --")
    print(f"\n{blocks} system blocks, {len(both)} pairs to read. Look for: a link said both ways, properties that "
          "disagree, two names for one tool, a missing owner or feed. Each finding = a `contradiction` or `gap` question.")
    return 0


# ---------------------------------------------------------------- report data / exports
def cmd_report_data(a):
    layers = active_layers(a.layers)
    names = LAYERS["as-is"] + LAYERS["always"] + sum((LAYERS[x] for x in layers if x != "as-is"), [])
    blob = {"generated": today(), "layers": layers, "mission": {k: mission_value(k, "", ROOT) for k in
                                                               ("name", "client", "team", "dates",
                                                                "deliverable_language", "audience")}}
    for n in names:
        blob[n] = load(n)
    if "use-cases" not in layers:
        for i in blob.get("issues", []):
            i.pop("use_cases", None)
    for q in blob.get("questions", []):                # the report shows questions, not their full history
        q.pop("history", None)
    blob.pop("decisions", None)
    txt = json.dumps(blob, ensure_ascii=False)
    if a.inject:
        f = Path(a.inject)
        page = f.read_text(encoding="utf-8")
        m = re.search(r"/\*DATA-START\*/.*?/\*DATA-END\*/", page, re.S)
        if not m:
            sys.exit("markers /*DATA-START*/ ... /*DATA-END*/ not found in " + str(f))
        safe = txt.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        page = page[:m.start()] + "/*DATA-START*/\nconst DATA = " + safe + ";\n/*DATA-END*/" + page[m.end():]
        f.write_text(page, encoding="utf-8", newline="\n")
        print(f"{f}: data injected ({len(txt)} characters, layers {layers})")
    elif a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
        print(f"{a.out}: {len(txt)} characters, layers {layers}")
    else:
        print(txt)
    return 0


SHEETS = {
    "Figures": ("figures", [("ID", "id"), ("Figure", "value"), ("What it measures", "measures"), ("Kind", "kind"),
                            ("Said by", "said_by"), ("Confidence", "confidence"), ("Status", "status"),
                            ("Contradicts", "contradicts"), ("Source", "refs")]),
    "Open questions": ("questions", [("ID", "id"), ("Question", "text"), ("Kind", "kind"), ("Status", "status"),
                                     ("For", "for"), ("Conditions", "blocks"), ("Raised on", "raised_on"),
                                     ("Answer", "answer.text"), ("Answered by", "answer.by"),
                                     ("Answer date", "answer.date"), ("Source", "refs")]),
    "Question history": ("_history", [("Date", "date"), ("Question", "id"), ("Event", "event"), ("By", "by"),
                                      ("Note", "note")]),
    "Decisions": ("decisions", [("ID", "id"), ("Date", "date"), ("By", "by"), ("Decision", "decision"),
                                ("Closes", "closes"), ("Applied to", "applied_to")]),
    "Systems": ("systems", [("ID", "id"), ("System", "name"), ("Role", "role"), ("Holds", "holds"),
                            ("Does not hold", "lacks"), ("Problems stated", "problems"),
                            ("Announced changes", "announced_changes"), ("Source", "refs")]),
    "Processes": ("processes", [("ID", "id"), ("Process", "name"), ("Part of", "parent"), ("Trigger", "trigger"),
                                ("Outcome", "outcome"), ("Detail", "detail"), ("Gaps", "gaps"), ("Source", "refs")]),
    "Rules": ("rules", [("ID", "id"), ("Rule", "rule"), ("Scope", "scope"), ("Status", "status"), ("Source", "refs")]),
    "Issues": ("issues", [("ID", "id"), ("Domain", "domain"), ("Issue", "title"), ("Description", "description"),
                          ("Impact / volume", "impact"), ("Severity (estimate)", "severity"),
                          ("Severity rests on", "severity_basis"), ("Nature", "nature"), ("Use cases", "use_cases"),
                          ("Source", "refs")]),
    "Use cases": ("use_cases", [("ID", "id"), ("Use case (proposal)", "title"), ("Description", "description"),
                                ("Issues addressed", "issues"), ("Value 1-5 (estimate)", "value"),
                                ("Feasibility 1-5 (estimate)", "feasibility"), ("Depends on", "dependencies"),
                                ("Constraints", "constraints")]),
}
SHEET_LAYER = {"Issues": "issues", "Use cases": "use-cases"}


def cell(item, key):
    v = item
    for k in key.split("."):
        v = (v or {}).get(k) if isinstance(v, dict) else None
    if key == "refs":
        return ref_str(v or [])
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    return "" if v is None else v


def cmd_export(a):
    layers = active_layers(a.layers)
    out = Path(a.out) if a.out else ROOT / mission_value("deliverables_dir", "deliverables", ROOT) / "registers"
    out.mkdir(parents=True, exist_ok=True)
    labels = json.loads(Path(a.labels).read_text(encoding="utf-8")) if a.labels else {}
    t = lambda s: labels.get(s, s)  # noqa: E731
    tables = {}
    for sheet, (name, cols) in SHEETS.items():
        if sheet in SHEET_LAYER and SHEET_LAYER[sheet] not in layers:
            continue
        if name == "_history":
            items = sorted(({"id": q["id"], **h} for q in load("questions") for h in q["history"]),
                           key=lambda h: (h["date"], h["id"]))
        else:
            items = load(name)
        if items:
            tables[t(sheet)] = ([t(c) for c, _ in cols], [[cell(i, k) for _, k in cols] for i in items])
    if not tables:
        print("nothing to export: the store is empty")
        return 1
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        wb = Workbook()
        wb.remove(wb.active)
        for sheet, (head, rows) in tables.items():
            w = wb.create_sheet(sheet[:31])
            w.append(head)
            for r in rows:
                w.append(r)
            for c in w[1]:
                c.font = Font(bold=True)
            w.freeze_panes = "A2"
            w.auto_filter.ref = w.dimensions
            for i, h in enumerate(head, 1):
                width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows])
                w.column_dimensions[w.cell(1, i).column_letter].width = min(60, max(10, width + 2))
            for row in w.iter_rows(min_row=2):
                for c in row:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
        wb.save(out / "registers.xlsx")
        made = ["registers.xlsx"]
    except ImportError:
        made = []
        for sheet, (head, rows) in tables.items():
            f = out / (re.sub(r"\W+", "-", sheet.lower()) + ".csv")
            with f.open("w", encoding="utf-8-sig", newline="") as fh:
                csv.writer(fh, delimiter=";").writerows([head] + rows)
            made.append(f.name)
    md = []
    for sheet, (head, rows) in tables.items():
        md += [f"## {sheet}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        md += ["| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in r) + " |" for r in rows] + [""]
    (out / "registers.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"exported to {out}: {', '.join(made + ['registers.md'])} ({', '.join(tables)})")
    return 0


def main():
    utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("stats")
    sub.add_parser("coverage")
    sub.add_parser("crosscheck")
    for n in ("validate", "report-data", "export"):
        c = sub.add_parser(n)
        c.add_argument("--layers")
        if n != "validate":
            c.add_argument("--out")
        if n == "export":
            c.add_argument("--labels")
        if n == "report-data":
            c.add_argument("--inject")
    q = sub.add_parser("q").add_subparsers(dest="qcmd", required=True)
    c = q.add_parser("add")
    c.add_argument("--text", required=True); c.add_argument("--kind", default="gap")
    c.add_argument("--workshop"); c.add_argument("--refs"); c.add_argument("--for", dest="addressee")
    c.add_argument("--blocks"); c.add_argument("--by")
    c.add_argument("--no-ref", dest="no_ref"); c.add_argument("--new", action="store_true")
    c = q.add_parser("reword"); c.add_argument("id"); c.add_argument("--text", required=True); c.add_argument("--by")
    c = q.add_parser("answer"); c.add_argument("id"); c.add_argument("--text", required=True)
    c.add_argument("--by"); c.add_argument("--source")
    c = q.add_parser("status"); c.add_argument("id"); c.add_argument("value"); c.add_argument("--note"); c.add_argument("--by")
    c = q.add_parser("for"); c.add_argument("id"); c.add_argument("addressee"); c.add_argument("--by")
    c = q.add_parser("note"); c.add_argument("id"); c.add_argument("--note", required=True); c.add_argument("--by")
    c = q.add_parser("list"); c.add_argument("--open", action="store_true"); c.add_argument("--workshop")
    q.add_parser("render")
    a = ap.parse_args()
    fn = {"init": cmd_init, "validate": cmd_validate, "stats": cmd_stats, "coverage": cmd_coverage, "crosscheck": cmd_crosscheck,
          "report-data": cmd_report_data, "export": cmd_export, "q": cmd_q}[a.cmd]
    return fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
