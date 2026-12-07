"""Pseudonymise the keyframes of a workshop: personal data visible on screen is replaced by fictitious values.

Run from the mission folder (or set WI_PROJECT). <workshop> is the workshop folder name.
Everything that holds real values lives OUTSIDE the project, in the private folder of the mission
(<data home>/missions/<mission id>/frames_pseudo/, see wi_common.py):
  ocr/<workshop>/<frame>.json   OCR boxes of the ORIGINAL frames: [[x0,y0,x1,y1,text,conf],...]  (ocr_frames.py)
  orig/<workshop>/<frame>.jpg   untouched copies of the frames (made on first use; the source of every render)
  map/<workshop>.json           what to replace (written by a reviewer, see below)
  text/<workshop>.txt           readable dump of the OCR text, per frame      (command: dump)
  report/<workshop>.txt         what was replaced, per entry and per frame   (command: apply)
  secret.key                    key of the deterministic number generator

Commands:
  python pseudonymise_frames.py dump  <workshop>          text dump + vocabulary for the reviewer
  python pseudonymise_frames.py apply <workshop> [--dry]  render the pseudonymised frames into <workshop>/_analysis/frames/
  python pseudonymise_frames.py check <workshop> [--accept-remaining]
                                                          OCR the rendered frames again and list real values still readable;
                                                          --accept-remaining records that a human reviewed what is left
  python pseudonymise_frames.py zoom  <workshop> <frame> x0 y0 x1 y1 [--orig]   enlarged crop, to read small text
  python pseudonymise_frames.py where                     print the private folder

`apply` and `check` maintain <workshop>/_analysis/frames/.pseudonymised (state of the frames). The plugin guard
refuses to commit or publish keyframes whose marker does not say "checked, nothing left" (or "accepted").

map/<workshop>.json:
{
 "entries": [ {"real": "text as read by the OCR", "kind": "name|number|date|address|email|phone|iban|other",
               "fake": "replacement (optional for number/iban/phone/email: generated, same format)",
               "frames": ["kf_012_000900"]  (optional: only in these frames) } ],
 "keep":    [ "strings the automatic rules must leave alone (product codes, public phone numbers...)" ],
 "boxes":   [ {"frame": "kf_012_000900", "id": 17, "text": "full new text of OCR box 17"} ],
 "regions": [ {"frame": "kf_012_000900", "box": [x0, y0, x1, y1], "mode": "blur|fill", "frames_like": false} ]
}
Automatic rules (no entry needed): IBAN, e-mail addresses, digit strings of 8 digits or more. Variants of one number
(OCR misreadings, at most 2 digits apart) get the same fictitious number, so that frames stay consistent.
"""
import sys, os, re, json, glob, shutil, hmac, hashlib, collections
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wi_common import private_dir, project_root, utf8_stdio  # noqa: E402

ROOT = str(project_root())
BASE = str(private_dir(ROOT) / "frames_pseudo")
os.makedirs(BASE, exist_ok=True)


def _find_font(bold):
    """A sans-serif UI font close to what application screens use, per platform."""
    names = (["segoeuib.ttf", "arialbd.ttf", "Arial Bold.ttf", "Helvetica.ttc", "DejaVuSans-Bold.ttf",
              "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf"] if bold else
             ["segoeui.ttf", "arial.ttf", "Arial.ttf", "Helvetica.ttc", "DejaVuSans.ttf",
              "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf"])
    dirs = [os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"), "/System/Library/Fonts",
            "/System/Library/Fonts/Supplemental", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
            "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
    for n in names:
        for d in dirs:
            if os.path.isfile(os.path.join(d, n)):
                return os.path.join(d, n)
            for hit in glob.glob(os.path.join(d, "**", n), recursive=True):
                return hit
    sys.exit("no usable TrueType font found: set WI_FONT (and WI_FONT_BOLD) to a .ttf path")


FONT = os.environ.get("WI_FONT") or _find_font(False)
FONT_B = os.environ.get("WI_FONT_BOLD") or os.environ.get("WI_FONT") or _find_font(True)


def marker(ws, **update):
    """State of the frames of a workshop, read by the plugin guard before any commit or publication."""
    p = os.path.join(ROOT, ws, "_analysis", "frames", ".pseudonymised")
    state = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    if update:
        state.update(update)
        json.dump(state, open(p, "w", encoding="utf-8"), indent=1)
    return state

FOLD = str.maketrans("äöüÄÖÜßáàâéèêëíïóôúùûñçÁÉÍÓÚÑ", "aouaousaaaeeeeiioouuuncaeioun")


def fold(s):
    return s.translate(FOLD).lower()


def key():
    p = os.path.join(BASE, "secret.key")
    if not os.path.exists(p):
        open(p, "wb").write(os.urandom(32))
    return open(p, "rb").read()


def digit_stream(seed):
    h = hmac.new(key(), seed.encode(), hashlib.sha256).hexdigest()
    out = "".join(str(int(c, 16) % 10) for c in h)
    return out * 3


def fake_digits(real, keep=2):
    """Same length, same non-digit characters, first `keep` digits kept, the rest derived from a keyed hash."""
    digs = re.sub(r"\D", "", real)
    st = digit_stream("num:" + digs)
    out, k = [], 0
    for ch in real:
        if ch.isdigit():
            out.append(ch if k < keep else st[k]); k += 1
        else:
            out.append(ch)
    res = "".join(out)
    if res == real and len(digs) > keep:  # extremely unlikely, but never return the real value
        res = res[:-1] + str((int(res[-1]) + 1) % 10)
    return res


def fake_iban(real):
    return fake_digits(real, keep=0)


def fake_email(real):
    return "kunde" + digit_stream("mail:" + fold(real))[:4] + "@example.com"


RE_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?\d{4}){3,7}(?: ?\d{1,4})?\b")
RE_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
RE_NUM = re.compile(r"\d{8,}")
RE_DATE_TAIL = re.compile(r"[/.]\d{2}[/.]\d{4}")


def iter_nums(text):
    """Long digit runs of a text as (start, digits); a run glued to a date keeps the day of that date."""
    for mt in RE_NUM.finditer(text):
        s_, a = mt.group(), mt.start()
        if RE_DATE_TAIL.match(text, mt.end()) and len(s_) >= 10:
            s_ = s_[:-2]
        yield a, s_


def load(ws):
    ocr = {}
    for p in sorted(glob.glob(os.path.join(BASE, "ocr", ws, "*.json"))):
        ocr[os.path.basename(p)[:-5]] = json.load(open(p, encoding="utf-8"))
    mp = os.path.join(BASE, "map", ws + ".json")
    m = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    for k in ("entries", "keep", "boxes", "regions"):
        m.setdefault(k, [])
    return ocr, m


def rows_of(boxes):
    """Group OCR boxes into visual rows (reading order)."""
    idx = sorted(range(len(boxes)), key=lambda i: ((boxes[i][1] + boxes[i][3]) / 2, boxes[i][0]))
    rows, cur, cy = [], [], None
    for i in idx:
        b = boxes[i]; c = (b[1] + b[3]) / 2
        if cy is None or abs(c - cy) <= max(6, (b[3] - b[1]) * 0.6):
            cur.append(i); cy = c if cy is None else (cy * (len(cur) - 1) + c) / len(cur)
        else:
            rows.append(sorted(cur, key=lambda j: boxes[j][0])); cur = [i]; cy = c
    if cur:
        rows.append(sorted(cur, key=lambda j: boxes[j][0]))
    return rows


def cmd_dump(ws):
    ocr, _ = load(ws)
    os.makedirs(os.path.join(BASE, "text"), exist_ok=True)
    voc = collections.Counter(); vfr = collections.defaultdict(set)
    with open(os.path.join(BASE, "text", ws + ".txt"), "w", encoding="utf-8") as f:
        for fr, boxes in ocr.items():
            f.write(f"\n===== {fr}  ({len(boxes)} boxes) =====\n")
            for row in rows_of(boxes):
                f.write("  ".join(f"[{i}@{boxes[i][0]},{boxes[i][1]}] {boxes[i][4]}" for i in row) + "\n")
            for b in boxes:
                for tok in re.findall(r"[^\W\d_]{2,}|\d[\d./-]{3,}\d", b[4]):
                    voc[tok] += 1; vfr[tok].add(fr)
    with open(os.path.join(BASE, "text", ws + ".vocab.txt"), "w", encoding="utf-8") as f:
        f.write("# token <tab> occurrences <tab> frames\n")
        for tok, n in sorted(voc.items(), key=lambda kv: (fold(kv[0]), kv[0])):
            f.write(f"{tok}\t{n}\t{len(vfr[tok])}\n")
    print("dump:", ws, len(ocr), "frames,", sum(len(b) for b in ocr.values()), "boxes,", len(voc), "distinct tokens")


# ------------------------------------------------------------------ matching
def bound_ok(text, a, b):
    left = a == 0 or not text[a - 1].isalpha() or (text[a].isupper() and text[a - 1].islower())
    right = b >= len(text) or not text[b].isalpha() or (text[b].isupper() and text[b - 1].islower())
    return left and right


def cluster_numbers(ocr, keep):
    """Map every long digit string of the workshop to a canonical one (same length, at most 2 digits apart)."""
    cnt = collections.Counter()
    for boxes in ocr.values():
        for b in boxes:
            for _, s_ in iter_nums(b[4]):
                cnt[s_] += 1
    canon = {}
    for s, _ in cnt.most_common():
        if s in keep:
            continue
        for c in list(canon.values()):
            if len(c) == len(s) and sum(x != y for x, y in zip(c, s)) <= 2:
                canon[s] = c; break
        else:
            canon[s] = s
    return canon


def split_glued(s, canon):
    """If s is two or more known numbers glued together, return [(offset, canonical)]."""
    if len(s) < 16:
        return None
    known = sorted({c for c in canon.values() if 8 <= len(c) <= len(s) - 8}, key=lambda c: -len(c))
    out, i = [], 0
    while i < len(s):
        for c in known:
            w = s[i:i + len(c)]
            if len(w) == len(c) and sum(x != y for x, y in zip(w, c)) <= 2:
                out.append((i, c)); i += len(c); break
        else:
            return None
    return out if len(out) >= 2 else None


def spans_for(text, frame, m, canon, used):
    """Return non-overlapping [(a, b, fake, label)] for one OCR box text."""
    out = []
    ft = fold(text)

    def add(a, b, fake, label):
        if a >= b or any(not (b <= x or a >= y) for x, y, _, _ in out):
            return
        out.append((a, b, fake, label)); used[label] += 1

    WHOLE = ("email", "iban")
    for phase in (0, 1):
        for e in sorted((e for e in m["entries"] if e.get("kind") in WHOLE) if phase == 0 else (e for e in m["entries"] if e.get("kind") not in WHOLE), key=lambda e: -len(e["real"])):
            if e.get("frames") and frame not in e["frames"]:
                continue
            real = e["real"]; kind = e.get("kind", "other")
            fr_ = fold(real)
            if not fr_.strip():
                continue
            digits_only = bool(re.fullmatch(r"[\d ./-]+", real)) and kind in ("number", "phone", "iban")
            for mt in re.finditer(re.escape(fr_), ft):
                a, b = mt.span()
                if not digits_only and kind != "other" and not bound_ok(text, a, b) and len(fr_) < 12:
                    continue
                fake = e.get("fake")
                if fake is None:
                    fake = {"iban": fake_iban, "email": fake_email}.get(kind, fake_digits)(text[a:b])
                add(a, b, fake, "entry:" + real)
        if phase == 0:
            keep = set(m["keep"])
            for mt in RE_MAIL.finditer(text):
                if mt.group() not in keep and not mt.group().lower().endswith("@example.com"):
                    add(*mt.span(), fake_email(mt.group()), "auto:email")
            for mt in RE_IBAN.finditer(text):
                if mt.group() not in keep:
                    add(*mt.span(), fake_iban(mt.group()), "auto:iban")
    for st, s in iter_nums(text):
        if s in keep or s not in canon:
            continue
        parts = split_glued(s, canon)
        if parts:
            for i, c in parts:
                add(st + i, st + i + len(c), fake_digits(c), "auto:number")
            continue
        add(st, st + len(s), fake_digits(canon[s]), "auto:number")
    return sorted(out)


# ------------------------------------------------------------------ rendering
def bg_fg(arr):
    """Background = most frequent colour, foreground = colour of the pixels farthest from it."""
    px = arr.reshape(-1, 3).astype(np.int32)
    q = (px // 12)
    keys = q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    bgk = vals[counts.argmax()]
    bg = px[keys == bgk].mean(axis=0)
    d = np.abs(px - bg).sum(axis=1)
    if d.max() < 40:
        return bg, None, d.reshape(arr.shape[:2])
    far = px[d >= np.percentile(d, 92)]
    fg = np.median(far, axis=0)
    return bg, fg, d.reshape(arr.shape[:2])


def ink_extent(d, thr=60):
    m = d > thr
    cols = np.where(m.sum(axis=0) > 0)[0]
    if len(cols) == 0:
        return None
    w = cols[-1] + 1 - cols[0]
    rc = m[:, cols[0]:cols[-1] + 1].sum(axis=1)
    wi = int((m.sum(axis=0) > 0).sum())                  # columns that carry ink (table gutters do not count)
    rows = np.where((rc >= max(1, 0.05 * wi)) & (rc <= 0.85 * w))[0]   # text rows: neither cell borders nor full lines
    if len(rows) == 0:
        rows = np.where(rc > 0)[0]
    if len(rows) == 0:
        return None
    return cols[0], cols[-1] + 1, rows[0], rows[-1] + 1


def gaps(d, thr=60):
    """x positions (centres) of blank column runs inside the ink."""
    ink = (d > thr).sum(axis=0) > 0
    xs = np.where(ink)[0]
    if len(xs) == 0:
        return []
    res, run = [], None
    for x in range(xs[0], xs[-1] + 1):
        if not ink[x]:
            run = [x, x] if run is None else [run[0], x]
        elif run is not None:
            res.append(run); run = None
    return res


_fonts = {}


def font(size, bold=False):
    k = (size, bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(FONT_B if bold else FONT, size)
    return _fonts[k]


def ref_rows(txt, size=60):
    """Text-row run (same criterion as ink_extent) of a string rendered at `size`: (first row, height)."""
    f = font(size)
    w = int(f.getlength(txt)) + 8
    im = Image.new("L", (max(w, 8), size * 2), 0)
    ImageDraw.Draw(im).text((4, 0), txt, font=f, fill=255)
    ext = ink_extent(np.asarray(im).astype(np.int32), thr=100)
    if ext is None:
        return 0, size
    return ext[2], max(1, ext[3] - ext[2])


def replace_span(img, box, text, a, b, fake, src=None):
    x0, y0, x1, y1 = [int(v) for v in box[:4]]
    W, H = img.size
    x0 = max(0, x0 - 2); y0 = max(0, y0 - 1); x1 = min(W, x1 + 2); y1 = min(H, y1 + 1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False
    crop = np.asarray((src or img).crop((x0, y0, x1, y1)).convert("RGB"))
    bg, fg, d = bg_fg(crop)
    ext = ink_extent(d)
    if ext is None or fg is None:
        return False
    cx0, cx1, ry0, ry1 = ext
    f0 = font(40)
    h = max(4, ry1 - ry0)
    ink = (d > 60).sum(axis=0) > 0
    allg = gaps(d)
    wide = [g for g in allg if g[1] - g[0] + 1 >= max(4, h * 0.7)]
    content = np.ones(crop.shape[1], bool); content[:cx0] = False; content[cx1:] = False
    for g0, g1 in wide:
        content[g0:g1 + 1] = False
    cidx = np.where(content)[0]
    nosp = lambda t: t.replace(" ", "")
    tot = max(1.0, f0.getlength(nosp(text)))

    def xof(k):
        fpos = f0.getlength(nosp(text[:k])) / tot
        return float(cidx[min(len(cidx) - 1, int(round(fpos * (len(cidx) - 1))))]) if len(cidx) else float(cx0)

    sx0 = xof(a); sx1 = xof(b)
    gp = [g for g in allg if g[1] - g[0] + 1 >= max(2, h * 0.22)]
    tol = h * 0.9

    def snap(x, edge):
        if (edge == 0 and a == 0) or (edge == 1 and b == len(text)):
            return cx0 - 1 if edge == 0 else cx1 + 1
        best = None
        for g0, g1 in gp:
            c = (g0 + g1) / 2
            dist = abs(c - x)
            outer = (c <= x) if edge == 0 else (c >= x)
            cost = dist * (0.6 if outer else 1.0)
            if dist <= (tol * 1.4 if outer else tol) and (best is None or cost < best[1]):
                best = (g1 + 0.5 if edge == 0 else g0 - 0.5, cost)
        if best is not None:
            return best[0]
        return x - 1.5 if edge == 0 else x + 1.5      # no gap found: err on the side of covering more

    sx0 = int(round(snap(sx0, 0))); sx1 = int(round(snap(sx1, 1)))
    sx0 = max(0, sx0); sx1 = min(crop.shape[1], max(sx1, sx0 + 3))
    # local colours of the span itself (handles selected rows, coloured cells)
    sub = crop[:, sx0:sx1]
    bg2, fg2, d2 = bg_fg(sub)
    if fg2 is None:
        fg2 = fg
    # font size: the box text rendered in the font must give the same text-row run as the one measured on screen
    orig = text.strip() or "X"
    r0, rh = ref_rows(orig)
    bh = y1 - y0 - 2                                     # an OCR box is about 1.3 x the font size high
    size = int(max(6, 0.5 * bh, min(80, 0.95 * bh, round(60.0 * h / rh))))
    SS = 3
    fs = font(size * SS)
    wf = fs.getlength(fake)
    avail = (sx1 - sx0) * SS
    patch_w = int(max(avail, 4))
    patch = Image.new("RGB", (patch_w, crop.shape[0] * SS), tuple(int(v) for v in bg2))
    top = int(round(ry0 * SS - r0 * (size * SS / 60.0)))
    if wf > avail - 2 * SS:
        tmp = Image.new("RGB", (int(wf) + 4, crop.shape[0] * SS), tuple(int(v) for v in bg2))
        ImageDraw.Draw(tmp).text((2, top), fake, font=fs, fill=tuple(int(v) for v in fg2))
        tmp = tmp.resize((max(4, patch_w - 2 * SS), tmp.size[1]), Image.LANCZOS)
        patch.paste(tmp, (SS, 0))
    else:
        ImageDraw.Draw(patch).text((SS, top), fake, font=fs, fill=tuple(int(v) for v in fg2))
    small = patch.resize((max(1, patch_w // SS), crop.shape[0]), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.35))
    img.paste(small, (x0 + sx0, y0))
    return True


def apply_region(img, r):
    x0, y0, x1, y1 = [int(v) for v in r["box"]]
    x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(img.size[0], x1), min(img.size[1], y1)
    if x1 <= x0 or y1 <= y0:
        return
    reg = img.crop((x0, y0, x1, y1))
    if r.get("mode", "blur") == "fill":
        bg, _, _ = bg_fg(np.asarray(reg.convert("RGB")))
        reg = Image.new("RGB", reg.size, tuple(int(v) for v in bg))
    else:
        w, h = reg.size
        reg = reg.resize((max(1, w // 10), max(1, h // 10)), Image.BILINEAR).resize((w, h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    img.paste(reg, (x0, y0))


def cmd_apply(ws, dry=False):
    ocr, m = load(ws)
    src = os.path.join(ROOT, ws, "_analysis", "frames"); org = os.path.join(BASE, "orig", ws)
    os.makedirs(org, exist_ok=True)
    for p in glob.glob(os.path.join(src, "*.jpg")):  # first use: keep the untouched frames outside the project
        q = os.path.join(org, os.path.basename(p))
        if not os.path.exists(q):
            shutil.copy2(p, q)
    canon = cluster_numbers(ocr, set(m["keep"]))
    used = collections.Counter(); per_frame = {}; fails = []
    boxover = {(b["frame"], int(b["id"])): b["text"] for b in m["boxes"]}
    for fr, boxes in ocr.items():
        p = os.path.join(org, fr + ".jpg")
        if not os.path.exists(p):
            continue
        img = None if dry else Image.open(p).convert("RGB")
        src_img = None if dry else img.copy()
        n = 0
        for r in m["regions"]:
            if r["frame"] == fr or r["frame"] == "*":
                n += 1
                if img is not None:
                    apply_region(img, r)
        for i, b in enumerate(boxes):
            text = b[4]
            if (fr, i) in boxover:
                sp = [(0, len(text), boxover[(fr, i)], "box")]; used["box"] += 1
            else:
                sp = spans_for(text, fr, m, canon, used)
            for a, e, fake, label in reversed(sp):
                n += 1
                if img is not None and not replace_span(img, b, text, a, e, fake, src_img):
                    fails.append((fr, i, label))
        per_frame[fr] = n
        if img is not None:
            img.save(os.path.join(src, fr + ".jpg"), quality=92)
    os.makedirs(os.path.join(BASE, "report"), exist_ok=True)
    with open(os.path.join(BASE, "report", ws + ".txt"), "w", encoding="utf-8") as f:
        f.write("# replacements per rule / entry\n")
        for k, v in sorted(used.items(), key=lambda kv: -kv[1]):
            f.write(f"{v}\t{k}\n")
        f.write("\n# entries that matched nothing\n")
        for e in m["entries"]:
            if used["entry:" + e["real"]] == 0:
                f.write(e["real"] + "\n")
        f.write("\n# replacements per frame\n")
        for k, v in per_frame.items():
            f.write(f"{v}\t{k}\n")
        f.write("\n# spans that could not be drawn (no contrast found)\n")
        for x in fails:
            f.write(f"{x}\n")
    if not dry:
        import time
        marker(ws, applied=time.strftime('%Y-%m-%d %H:%M'), frames=len(per_frame),
               replacements=sum(per_frame.values()), checked=None, left=None, accepted=False)
    unused = sum(1 for e in m["entries"] if used["entry:" + e["real"]] == 0)
    print(f"apply{' (dry)' if dry else ''}: {ws}  frames {len(per_frame)}  replacements {sum(per_frame.values())}  "
          f"auto {sum(v for k, v in used.items() if k.startswith('auto'))}  entries without match {unused}  draw failures {len(fails)}")


def cmd_check(ws):
    import cv2
    from rapidocr_onnxruntime import RapidOCR
    ocr, m = load(ws)
    canon = cluster_numbers(ocr, set(m["keep"]))
    fakes = {fold(e["fake"]) for e in m["entries"] if e.get("fake")}
    for fr0, boxes in ocr.items():                       # every generated fake (numbers, IBANs, e-mails) is legitimate
        for b in boxes:
            for _, _, fk, _ in spans_for(b[4], fr0, m, canon, collections.Counter()):
                fakes.add(fold(fk))
    nosp = lambda t: t.replace(" ", "")
    fakes_ns = {nosp(f) for f in fakes}
    eng = RapidOCR(); left = 0
    src = os.path.join(ROOT, ws, "_analysis", "frames")
    for fr in ocr:
        im = cv2.imread(os.path.join(src, fr + ".jpg"))
        res, _ = eng(cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
        hits = []
        for r in (res or []):
            for a, b, fake, label in spans_for(r[1], fr, m, canon, collections.Counter()):
                got = fold(r[1][a:b])
                if got != fold(fake) and got not in fakes and nosp(got) not in fakes_ns:
                    hits.append(f"{label} @({int(r[0][0][0] / 2)},{int(r[0][0][1] / 2)})")
        if hits:
            left += 1
            print(fr, "still readable:", len(hits), "->", "; ".join(sorted(set(hits)))[:400])
    import time
    marker(ws, checked=time.strftime('%Y-%m-%d %H:%M'), left=left,
           accepted=bool(left) and '--accept-remaining' in sys.argv)
    print("check:", ws, "frames with a real value still readable:", left, "/", len(ocr))


def cmd_zoom(ws, frame, x0, y0, x1, y1, orig=False):
    """Save an enlarged crop (x3) to frames_pseudo/zoom/<ws>_<frame>.png, to read small text or find coordinates."""
    d = os.path.join(BASE, "orig", ws) if orig else os.path.join(ROOT, ws, "_analysis", "frames")
    im = Image.open(os.path.join(d, frame + ".jpg")).crop((int(x0), int(y0), int(x1), int(y1)))
    os.makedirs(os.path.join(BASE, "zoom"), exist_ok=True)
    o = os.path.join(BASE, "zoom", f"{ws}_{frame}.png")
    im.resize((im.width * 3, im.height * 3), Image.LANCZOS).save(o)
    print(o)


if __name__ == "__main__":
    utf8_stdio()
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__); sys.exit()
    if sys.argv[1] == 'where':
        print(BASE); sys.exit()
    if sys.argv[1] == "zoom":  # zoom <workshop> <frame> x0 y0 x1 y1 [--orig]
        cmd_zoom(sys.argv[2].strip("\\/"), *sys.argv[3:8], orig="--orig" in sys.argv)
        sys.exit()
    c, ws = sys.argv[1], sys.argv[2].strip("\\/")
    {"dump": cmd_dump, "check": cmd_check}.get(c, lambda w: cmd_apply(w, "--dry" in sys.argv))(ws)
