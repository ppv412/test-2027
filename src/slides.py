"""Slides: Ken Burns photo segments (ffmpeg, 2 photos per slide, top scrim) + animated text with highlighted key words."""
import glob, os, re, subprocess
from PIL import Image, ImageDraw, ImageFont
import config as C

FALLBACK = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def _run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])


def clean_text(t):
    """Remove 'FACT:' / 'واقعیت ۳:' / '3.' / '#3' prefixes - the numbered label is drawn separately."""
    t = re.sub(r"^\s*(?:FACT|حقیقت|واقعیت)\s*(?:شماره\s*)?(?:#?[\d۰-۹]+\s*[:.)\-]?|:)\s*", "", t, flags=re.I)
    t = re.sub(r"^\s*#?[\d۰-۹]+\s*[.):\-]\s+", "", t)
    return t.strip()


def plan_durations(slides, voice_durs=None):
    """Slide time ~ proportional to its word count, total = TARGET_SECONDS. With narration: at least voice + 0.9 s."""
    w = [len(clean_text(s["text"]).split()) + 5 for s in slides]
    durs = [max(C.MIN_SLIDE, C.TARGET_SECONDS * x / sum(w)) for x in w]
    if voice_durs:
        durs = [max(d, v + 0.9) for d, v in zip(durs, voice_durs)]
    return durs


# ------------------------------------------------------------------ background
def make_scrim(workdir):
    """Soft dark gradient over the top part of the picture (readable text without an ugly box)."""
    if C.SCRIM <= 0:
        return None
    import numpy as np
    h = int(C.H * C.SCRIM_HEIGHT)
    alpha = (255 * C.SCRIM * (1 - np.arange(h) / h) ** 1.4).astype(np.uint8)
    arr = np.zeros((h, C.W, 4), dtype=np.uint8)
    arr[:, :, 3] = alpha[:, None]
    img = Image.fromarray(arr, "RGBA")
    path = os.path.join(workdir, "scrim.png")
    img.save(path)
    return path


def segment(src, n_frames, out, scrim, zoom_in):
    base = f"fps={C.FPS},eq=brightness={C.BRIGHTNESS}:saturation=1.08"
    if src:
        z = "min(zoom+0.0009,1.22)" if zoom_in else "if(eq(on,0),1.22,max(zoom-0.0009,1.0))"
        vf = (f"scale={C.W * 2}:{C.H * 2}:force_original_aspect_ratio=increase,crop={C.W * 2}:{C.H * 2},"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n_frames}:s={C.W}x{C.H}:fps={C.FPS},{base}")
        inp = ["-loop", "1", "-i", src]
    else:
        vf = f"noise=alls=14:allf=t,{base}"
        inp = ["-f", "lavfi", "-i", f"color=c=0x0d0d14:s={C.W}x{C.H}:r={C.FPS}"]
    if scrim:
        inp += ["-i", scrim]
        fc = f"[0:v]{vf}[a];[a][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    else:
        fc = f"[0:v]{vf},format=yuv420p[v]"
    _run(["ffmpeg", "-y", *inp, "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast",
          "-crf", "20", "-frames:v", str(n_frames), out])


def build_background(slide_photos, starts, durs, workdir, out_path, rng):
    """slide_photos: per slide a list of 1-2 photo paths (None = dark texture). Frame counts are computed from
    cumulative times so text and pictures never drift apart."""
    os.makedirs(workdir, exist_ok=True)
    scrim = make_scrim(workdir)
    segs = []
    for i, (plist, t0, d) in enumerate(zip(slide_photos, starts, durs)):
        k = len(plist)
        for j, p in enumerate(plist):
            a, b = t0 + d * j / k, t0 + d * (j + 1) / k
            n = max(1, round(b * C.FPS) - round(a * C.FPS))
            out = os.path.join(workdir, f"seg_{i}_{j}.mp4")
            segment(p, n, out, scrim, zoom_in=((j + i) % 2 == 0))
            segs.append(out)
    lst = os.path.join(workdir, "segments.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in segs))
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out_path])
    return out_path


# ------------------------------------------------------------------ text
def find_font(root):
    cands = sorted(glob.glob(os.path.join(root, "assets/fonts/*.[to]tf")))
    cands += [p for p in FALLBACK if os.path.exists(p)]
    if not cands:
        raise SystemExit("No font found. Put a bold .ttf in assets/fonts/")
    return cands[0]


def _digits(text):
    return text.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if C.LANG == "fa" else text


def _native_rtl():
    """True when Pillow itself can shape + reorder Arabic-script text (libraqm + fribidi)."""
    from PIL import features
    return bool(features.check("raqm") and features.check("fribidi"))


def _shaper():
    """token -> string ready to draw. Identity when Pillow shapes text itself; otherwise arabic-reshaper + python-bidi."""
    if not C.RTL or _native_rtl():
        return str
    try:
        import arabic_reshaper
        try:
            from bidi import get_display
        except ImportError:
            from bidi.algorithm import get_display
    except ImportError:
        raise SystemExit("Persian text needs libraqm+fribidi or the pip packages arabic-reshaper and python-bidi")
    return lambda t: get_display(arabic_reshaper.reshape(str(t)))


def _font(path, size):
    if C.RTL and not _native_rtl():
        return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
    return ImageFont.truetype(path, size)


def _norm(w):
    return re.sub(r"\W", "", w).lower()


class Tok(str):
    """A word with its own identity, so the highlighted occurrence can be told apart from identical words."""


def _highlight(tokens, key):
    """ids of the tokens to highlight: the first exact run of the key words; fallback = first number; else nothing."""
    kt = [_norm(w) for w in key.split() if _norm(w)]
    nt = [_norm(t) for t in tokens]
    if kt:
        for i in range(len(nt) - len(kt) + 1):
            if nt[i:i + len(kt)] == kt:
                return {id(t) for t in tokens[i:i + len(kt)]}
    for t in tokens:
        if any(ch.isdigit() for ch in t):
            return {id(t)}
    return set()


def _wrap(tokens, font, max_w):
    lines, cur = [], []
    for t in tokens:
        trial = " ".join(cur + [t])
        if font.getlength(trial) <= max_w or not cur:
            cur.append(t)
        else:
            lines.append(cur); cur = [t]
    if cur:
        lines.append(cur)
    return lines


def _label(slide, fact_no):
    role = slide.get("role")
    if role == "hook":
        return None
    if role == "outro":
        return C.LABELS["outro"]
    return _digits(C.LABELS["fact"].format(n=fact_no))


def text_sprite(slide, label, font_path):
    hook = slide.get("role") == "hook"
    text = clean_text(slide["text"])
    tokens = [Tok(w) for w in text.split()]
    hl = _highlight(tokens, str(slide.get("key", "")))
    shape = _shaper()
    disp = {id(t): shape(t) for t in tokens}
    size = C.HOOK_FONT_SIZE if hook else C.FONT_SIZE
    max_w = int(C.W * 0.84)
    while True:
        font = _font(font_path, size)
        space = font.getlength(" ")

        def line_w(ln):
            return sum(font.getlength(disp[id(t)]) for t in ln) + space * (len(ln) - 1)

        lines, cur = [], []
        for t in tokens:                                   # greedy wrap in logical order
            if cur and line_w(cur + [t]) > max_w:
                lines.append(cur); cur = [t]
            else:
                cur.append(t)
        if cur:
            lines.append(cur)
        if len(lines) <= 5 or size <= 56:
            break
        size = int(size * 0.93)
    stroke = max(6, size // 9)
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * 1.1)
    lab_font = _font(font_path, int(size * 0.72))
    lab_h = int((lab_font.getmetrics()[0] + 10) * 1.25) if label else 0
    pad = 30 if C.BOX_ALPHA > 0 else 12
    widths = [line_w(ln) for ln in lines]
    w = int(max(widths)) + (pad + stroke) * 2
    h = lab_h + lh * len(lines) + pad * 2 + stroke
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if C.BOX_ALPHA > 0:
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=34, fill=(0, 0, 0, C.BOX_ALPHA))
    y = pad
    if label:
        lab = shape(label)
        lw = lab_font.getlength(lab)
        d.text(((w - lw) / 2, y), lab, font=lab_font, fill=C.LABEL_COLOR, stroke_width=max(4, stroke // 2), stroke_fill=(0, 0, 0))
        y += lab_h
    for ln, lw in zip(lines, widths):
        if C.RTL:                                          # first word at the right edge, then leftwards
            x = (w + lw) / 2
            for t in ln:
                wd = font.getlength(disp[id(t)])
                x -= wd
                col = C.HILITE_COLOR if id(t) in hl else C.TEXT_COLOR
                d.text((x, y), disp[id(t)], font=font, fill=col, stroke_width=stroke, stroke_fill=(0, 0, 0))
                x -= space
        else:
            x = (w - lw) / 2
            for t in ln:
                col = C.HILITE_COLOR if id(t) in hl else C.TEXT_COLOR
                d.text((x, y), disp[id(t)], font=font, fill=col, stroke_width=stroke, stroke_fill=(0, 0, 0))
                x += font.getlength(disp[id(t)]) + space
        y += lh
    return img


def watermark(root):
    """Faint channel name for the top of the video -> (sprite, x, y) or None."""
    name = (C.CHANNEL_NAME or "").strip()
    if not name or name == "-":
        return None
    font = ImageFont.truetype(find_font(root), C.WATERMARK_SIZE)
    stroke = max(2, C.WATERMARK_SIZE // 16)
    l, t, r, b = font.getbbox(name, stroke_width=stroke)
    w, h = r - l + stroke * 2 + 4, b - t + stroke * 2 + 4
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((stroke + 2 - l, stroke + 2 - t), name, font=font, fill=(255, 255, 255, 255),
                             stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    a = max(0.0, min(1.0, C.WATERMARK_OPACITY))
    img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return img, (C.W - w) // 2, int(C.H * C.WATERMARK_Y - h / 2)


def _faded(sp, a):
    out = sp.copy()
    out.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
    return out


def frame_events(slides, starts, durs, total, root):
    """Per-frame (sprite, x, y): text fades in and slides up at the start of every slide."""
    font = find_font(root)
    n_frames = int(total * C.FPS)
    ev = [None] * n_frames
    fade_frames = max(1, int(C.FADE * C.FPS))
    fact_no = 0
    for s, t0, d in zip(slides, starts, durs):
        if s.get("role") == "fact":
            fact_no += 1
        sp = text_sprite(s, _label(s, fact_no), font)
        x = (C.W - sp.width) // 2
        y = max(int(C.H * C.TEXT_Y - sp.height / 2), int(C.H * C.TEXT_TOP_MIN))   # tall blocks start lower, never under the channel name
        anim = []
        for k in range(fade_frames):
            t = (k + 1) / fade_frames
            ease = 1 - (1 - t) ** 3
            anim.append((_faded(sp, ease), y + int(C.TEXT_ANIM * (1 - ease))))
        f0, f1 = int(round(t0 * C.FPS)), min(n_frames, int(round((t0 + d) * C.FPS)))
        for f in range(f0, f1):
            k = f - f0
            ev[f] = (anim[k][0], x, anim[k][1]) if k < fade_frames else (sp, x, y)
    return ev
