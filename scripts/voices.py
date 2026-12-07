"""Name the detected voices of a workshop by ear, and (optionally) recognise them in the next workshops.

Needs a workshop already processed with `media_pipeline.py --voices` (diarization.json).

Commands:
  python voices.py clips  <workshop> [--per-voice 3] [--seconds 10] [--names "Ana; Ben; ..."]
        Cuts short audio extracts of every voice into <workshop>/_analysis/voices/ and writes a listening page
        (index.html): play, type or pick a name and a side, then copy the result line or download voices.json.
  python voices.py apply  <workshop> "S1=Ana Diaz|client; S2=Ben|consultant; S5=S1" [--enroll]
  python voices.py apply  <workshop> --file <downloaded voices.json> [--enroll]
        Records the confirmed names in <workshop>/_analysis/voices.json ("S5=S1" merges two clusters of one person).
  python voices.py match  <workshop>      suggestions from the mission's voice prints (cosine similarity)
  python voices.py enroll <workshop>      add the confirmed voices of this workshop to the mission's voice prints
  python voices.py forget [--name "Ana Diaz"]   delete voice prints (all of the mission without --name)

Voice prints are biometric data: they are OPTIONAL, computed locally, and stored outside the project in the
private folder of the mission (see wi_common.private_dir). The clips and the listening page stay in the project
folder under _analysis/voices/, which the mission .gitignore excludes.
"""
import argparse
import html
import json
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wi_common import hms, private_dir, project_root, utf8_stdio  # noqa: E402
import media_pipeline as mp  # noqa: E402

SR = 16000


def load(folder):
    adir = Path(folder) / "_analysis"
    dp = adir / "diarization.json"
    if not dp.exists():
        sys.exit("NO_DIARIZATION: run media_pipeline.py --voices --num-speakers N on this workshop first")
    diar = json.loads(dp.read_text(encoding="utf-8"))
    media = mp.find_media(folder)
    if not media:
        sys.exit(f"NO_MEDIA in {folder}")
    wav = mp.cache_dir(folder, media) / "audio.wav"
    if not wav.exists():
        mp.step_media(media, wav.parent, 10)
    asr = json.loads((adir / "asr.json").read_text(encoding="utf-8")) if (adir / "asr.json").exists() else []
    return adir, diar, wav, asr


def merged_turns(diar):
    """Consecutive segments of one voice separated by less than a second form one turn."""
    turns = []
    for s in diar:
        if turns and turns[-1]["speaker"] == s["speaker"] and s["start"] - turns[-1]["end"] < 1.0:
            turns[-1]["end"] = max(turns[-1]["end"], s["end"])
        else:
            turns.append(dict(s))
    return turns


def pick(turns, speaker, n, seconds):
    """The n longest turns of a voice, spread over the session, each cut to `seconds`."""
    mine = sorted((t for t in turns if t["speaker"] == speaker), key=lambda t: t["start"] - t["end"])
    out = []
    for t in mine:
        if len(out) == n:
            break
        if all(abs(t["start"] - o[0]) > 60 for o in out) or len(mine) <= n:
            dur = min(seconds, t["end"] - t["start"])
            if dur >= 1.5:
                out.append((t["start"], t["start"] + dur))
    return sorted(out)


def said(asr, a, b):
    words = [w for seg in asr for w, t in seg["words"] if a - 0.2 <= t <= b]
    return " ".join(words)


def stats(diar):
    talk, first = {}, {}
    for s in diar:
        talk[s["speaker"]] = talk.get(s["speaker"], 0) + s["end"] - s["start"]
        first.setdefault(s["speaker"], s["start"])
    return talk, first


# ---------------------------------------------------------------- voice prints
def library_path():
    return private_dir(project_root()) / "voiceprints.json"


def read_library():
    p = library_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def embeddings(diar, wav, only=None, max_seconds=60):
    """One embedding per voice from its longest turns (up to max_seconds of speech)."""
    import numpy as np
    import sherpa_onnx as so
    cfg = so.SpeakerEmbeddingExtractorConfig(model=str(mp.EMB_MODEL), num_threads=mp.THREADS)
    if not cfg.validate():
        sys.exit("voice model missing: run setup_env.py --with voices")
    ex = so.SpeakerEmbeddingExtractor(cfg)
    samples = mp.load_wav(wav)
    turns, out = merged_turns(diar), {}
    for spk in sorted({s["speaker"] for s in diar}):
        if only and spk not in only:
            continue
        stream, total = ex.create_stream(), 0.0
        for t in sorted((t for t in turns if t["speaker"] == spk), key=lambda t: t["start"] - t["end"]):
            if total >= max_seconds or t["end"] - t["start"] < 1.5:
                break
            end = min(t["end"], t["start"] + max_seconds - total)
            stream.accept_waveform(SR, samples[int(t["start"] * SR):int(end * SR)])
            total += end - t["start"]
        if total < 3:
            continue                                   # too little speech for a usable print
        stream.input_finished()
        v = np.array(ex.compute(stream), dtype=np.float32)
        out[spk] = (v / (np.linalg.norm(v) or 1), total)
    return out


def suggestions(diar, wav):
    import numpy as np
    lib = read_library()
    if not lib:
        return {}
    res = {}
    for spk, (v, _) in embeddings(diar, wav).items():
        scored = sorted(((float(np.dot(v, np.array(e["vector"], dtype=np.float32))), name) for name, e in lib.items()),
                        reverse=True)
        if scored and scored[0][0] >= 0.45:
            margin = scored[0][0] - (scored[1][0] if len(scored) > 1 else 0)
            res[spk] = {"name": scored[0][1], "side": lib[scored[0][1]].get("side", ""),
                        "score": round(scored[0][0], 2),
                        "strength": "strong" if scored[0][0] >= 0.6 and margin >= 0.1 else "weak"}
    return res


def cmd_match(a):
    adir, diar, wav, _ = load(a.workshop)
    sug = suggestions(diar, wav)
    (adir / "voice_suggestions.json").write_text(json.dumps(sug, ensure_ascii=False, indent=1), encoding="utf-8")
    if not sug:
        print("no suggestion (no voice print enrolled for this mission, or no voice close enough)")
    for spk, s in sorted(sug.items()):
        print(f"{spk}: {s['name']} ({s['strength']}, similarity {s['score']})")
    print("Suggestions are hints only: confirm by ear (voices.py clips) before naming.")


def cmd_enroll(a):
    import numpy as np
    adir, diar, wav, _ = load(a.workshop)
    vp = adir / "voices.json"
    if not vp.exists():
        sys.exit("no voices.json: confirm the names first (voices.py apply)")
    names = {k: v for k, v in json.loads(vp.read_text(encoding="utf-8")).items() if v.get("name")}
    lib, embs = read_library(), embeddings(diar, wav, only=set(names))
    for spk, (v, secs) in embs.items():
        name = names[spk]["name"]
        e = lib.get(name)
        if e:                                           # running mean weighted by seconds of speech
            w = e["seconds"]
            v = (np.array(e["vector"], dtype=np.float32) * w + v * secs) / (w + secs)
            v = v / (np.linalg.norm(v) or 1)
            secs += w
        lib[name] = {"vector": [round(float(x), 5) for x in v], "seconds": round(secs, 1),
                     "side": names[spk].get("side", ""), "updated": time.strftime("%Y-%m-%d"),
                     "workshops": sorted(set((e or {}).get("workshops", [])) | {Path(a.workshop).resolve().name})}
    library_path().write_text(json.dumps(lib, ensure_ascii=False), encoding="utf-8")
    print(f"enrolled {len(embs)} voice(s); the mission now has {len(lib)} voice print(s) in {library_path()}")


def cmd_forget(a):
    lib = read_library()
    if a.name:
        lib.pop(a.name, None)
        library_path().write_text(json.dumps(lib, ensure_ascii=False), encoding="utf-8")
    elif library_path().exists():
        library_path().unlink()
        lib = {}
    print(f"voice prints left for this mission: {len(lib)}")


# ---------------------------------------------------------------- clips + listening page
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Name the voices - __TITLE__</title>
<style>
:root{color-scheme:light dark;--bg:#f6f7f8;--card:#fff;--fg:#17212b;--mut:#5b6773;--line:#dfe3e8;--acc:#0b5d6b}
@media (prefers-color-scheme:dark){:root{--bg:#11161b;--card:#182028;--fg:#e4e9ee;--mut:#9aa6b2;--line:#2a3540;--acc:#5cc0cc}}
*{box-sizing:border-box}body{margin:0;padding:24px 16px 120px;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:980px;margin:0 auto;display:grid;gap:14px}h1{font-size:1.5rem;margin:0}p{margin:0;color:var(--mut)}
.v{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px;display:grid;gap:10px}
.hd{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.id{font:600 1.05rem ui-monospace,monospace;color:var(--acc);min-width:3ch}
.meta{color:var(--mut);font-size:.85rem;flex:1 1 180px}input,select{font:inherit;padding:6px 9px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
input{flex:2 1 220px;min-width:0}.clip{display:grid;grid-template-columns:minmax(200px,300px) 1fr;gap:10px;align-items:center}
.clip audio{width:100%}.clip span{font-size:.85rem;color:var(--mut)}.sug{font-size:.8rem;color:var(--acc)}
@media (max-width:640px){.clip{grid-template-columns:1fr}}
footer{position:fixed;inset:auto 0 0;background:var(--card);border-top:1px solid var(--line);padding:10px 16px}
footer div{max-width:980px;margin:0 auto;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
code{flex:1 1 300px;font-size:.8rem;overflow-wrap:anywhere;color:var(--mut)}
button{font:inherit;padding:7px 14px;border-radius:6px;border:1px solid var(--acc);background:var(--acc);color:var(--bg);cursor:pointer}
button.s{background:transparent;color:var(--acc)}
</style><main>
<h1>Name the voices</h1>
<p>__TITLE__ &middot; __N__ voices detected. Play the extracts, then type who it is. Leave a voice empty if you do not know.
To say that two voices are the same person, give them the same name. Extracts are real recordings: this page stays on your machine.</p>
__CARDS__
</main>
<datalist id="names">__NAMES__</datalist>
<footer><div><code id="out"></code><button id="copy">Copy the result line</button><button class="s" id="dl">Download voices.json</button></div></footer>
<script>
const cards=[...document.querySelectorAll('.v')];
function state(){const o={};cards.forEach(c=>{const n=c.querySelector('input').value.trim();if(n)o[c.dataset.v]={name:n,side:c.querySelector('select').value}});return o}
function line(){return Object.entries(state()).map(([k,v])=>k+'='+v.name+(v.side?'|'+v.side:'')).join('; ')}
function show(){document.getElementById('out').textContent=line()||'(nothing named yet)'}
document.addEventListener('input',show);show();
document.getElementById('copy').onclick=async e=>{try{await navigator.clipboard.writeText(line());e.target.textContent='Copied'}catch(x){e.target.textContent='Select the line and copy it'}setTimeout(()=>e.target.textContent='Copy the result line',1500)};
document.getElementById('dl').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(state(),null,1)],{type:'application/json'}));a.download='voices.json';a.click()};
</script></html>"""


def cmd_clips(a):
    adir, diar, wav, asr = load(a.workshop)
    out = adir / "voices"
    out.mkdir(exist_ok=True)
    for old in out.glob("S*_*.wav"):
        old.unlink()
    talk, first = stats(diar)
    total = sum(talk.values()) or 1
    turns = merged_turns(diar)
    known = json.loads((adir / "voices.json").read_text(encoding="utf-8")) if (adir / "voices.json").exists() else {}
    try:
        sug = suggestions(diar, wav)
    except SystemExit:
        sug = {}
    sides = [s.strip() for s in a.sides.split(",") if s.strip()]
    cards = []
    with wave.open(str(wav), "rb") as w:
        for spk in sorted(talk, key=lambda k: -talk[k]):
            rows = []
            for i, (s, e) in enumerate(pick(turns, spk, a.per_voice, a.seconds), 1):
                name = f"{spk}_{i}.wav"
                w.setpos(int(s * SR))
                with wave.open(str(out / name), "wb") as o:
                    o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR)
                    o.writeframes(w.readframes(int((e - s) * SR)))
                rows.append(f'<div class="clip"><audio controls preload="none" src="{name}"></audio>'
                            f'<span>{hms(s)} &middot; {html.escape(said(asr, s, e)[:220])}</span></div>')
            k, s = known.get(spk, {}), sug.get(spk)
            val = k.get("name") or (s["name"] if s and s["strength"] == "strong" else "")
            side = k.get("side") or (s["side"] if s and s["strength"] == "strong" else "")
            hint = (f'<div class="sug">Voice print suggests: {html.escape(s["name"])} '
                    f'({s["strength"]}, similarity {s["score"]}) - confirm by ear</div>') if s else ""
            opts = "".join(f'<option{" selected" if x == side else ""}>{html.escape(x)}</option>' for x in sides)
            small = " &middot; under 1 % of the talk time: probably noise" if talk[spk] / total < 0.01 else ""
            cards.append(f'<section class="v" data-v="{spk}"><div class="hd"><span class="id">{spk}</span>'
                         f'<span class="meta">{talk[spk] / total:.0%} of the talk time &middot; first heard at '
                         f'{hms(first[spk])}{small}</span><input list="names" placeholder="Who is it?" '
                         f'value="{html.escape(val, quote=True)}" aria-label="Name of {spk}">'
                         f'<select aria-label="Side of {spk}"><option value="">side?</option>{opts}</select></div>'
                         f'{hint}{"".join(rows) or "<p>No extract long enough.</p>"}</section>')
    names = "".join(f'<option value="{html.escape(n.strip(), quote=True)}">' for n in a.names.split(";") if n.strip())
    page = (PAGE.replace("__TITLE__", html.escape(Path(a.workshop).resolve().name)).replace("__N__", str(len(talk)))
            .replace("__CARDS__", "\n".join(cards)).replace("__NAMES__", names))
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"voices={len(talk)} suggestions={len(sug)}")
    print(f"page={(out / 'index.html').resolve()}")


def cmd_apply(a):
    adir = Path(a.workshop) / "_analysis"
    vp = adir / "voices.json"
    cur = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {}
    if a.file:
        new = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
    else:
        new = {}
        for part in filter(None, (p.strip() for p in (a.line or "").split(";"))):
            k, _, v = part.partition("=")
            name, _, side = v.partition("|")
            new[k.strip()] = {"name": name.strip(), "side": side.strip()}
    today = time.strftime("%Y-%m-%d")
    for k, v in new.items():
        ref = v["name"]
        if ref in new and ref != k:                    # "S5=S1": same person as another cluster
            v = dict(new[ref])
        elif ref in cur and ref != k:
            v = {"name": cur[ref]["name"], "side": cur[ref].get("side", "")}
        cur[k] = {"name": v["name"], "side": v.get("side", ""), "evidence": "confirmed by ear", "confirmed_on": today}
    vp.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in sorted(cur, key=lambda x: int(x[1:]) if x[1:].isdigit() else 0):
        print(f"{k}: {cur[k]['name']} ({cur[k].get('side') or 'side not given'})")
    print(f"written={vp}")
    if a.enroll:
        cmd_enroll(a)


def main():
    utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clips"); c.add_argument("workshop")
    c.add_argument("--per-voice", type=int, default=3); c.add_argument("--seconds", type=float, default=10)
    c.add_argument("--names", default="", help="known participants, separated by ';' (autocomplete)")
    c.add_argument("--sides", default="client,consultant,other")
    c = sub.add_parser("apply"); c.add_argument("workshop"); c.add_argument("line", nargs="?")
    c.add_argument("--file"); c.add_argument("--enroll", action="store_true")
    for name in ("match", "enroll"):
        sub.add_parser(name).add_argument("workshop")
    c = sub.add_parser("forget"); c.add_argument("--name")
    a = ap.parse_args()
    {"clips": cmd_clips, "apply": cmd_apply, "match": cmd_match, "enroll": cmd_enroll, "forget": cmd_forget}[a.cmd](a)


if __name__ == "__main__":
    main()
