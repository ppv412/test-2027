"""Slides: Ken Burns photo segments (ffmpeg) + text overlay sprites with fade-in."""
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


def plan_durations(slides, voice_durs=None):
    """Slide time ~ proportional to its word count, total = TARGET_SECONDS. With narration: at least voice + 0.9 s."""
    w = [len(s["text"].split()) + 5 for s in slides]
    durs = [max(C.MIN_SLIDE, C.TARGET_SECONDS * x / sum(w)) for x in w]
    if voice_durs:
        durs = [max(d, v + 0.9) for d, v in zip(durs, voice_durs)]
    return durs


def segment(src, dur, out, rng):
    n = max(1, round(dur * C.FPS))
    base = f"fps={C.FPS},eq=brightness={C.BRIGHTNESS}:saturation=1.08,format=yuv420p"
    enc = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-frames:v", str(n), out]
    if src:
        zoom_in = rng.random() < 0.5
        z = "min(zoom+0.0007,1.2)" if zoom_in else "if(eq(on,0),1.2,max(zoom-0.0007,1.0))"
        vf = (f"scale={C.W * 2}:{C.H * 2}:force_original_aspect_ratio=increase,crop={C.W * 2}:{C.H * 2},"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={C.W}x{C.H}:fps={C.FPS},{base}")
        _run(["ffmpeg", "-y", "-loop", "1", "-i", src, "-vf", vf, *enc])
    else:
        _run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x0d0d14:s={C.W}x{C.H}:r={C.FPS}",
              "-vf", f"noise=alls=14:allf=t,{base}", *enc])


def build_background(photo_paths, durs, workdir, out_path, rng):
    os.makedirs(workdir, exist_ok=True)
    segs = []
    for i, (p, d) in enumerate(zip(photo_paths, durs)):
        out = os.path.join(workdir, f"seg_{i}.mp4")
        segment(p, d, out, rng)
        segs.append(out)
    lst = os.path.join(workdir, "segments.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in segs))
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out_path])
    return out_path


def find_font(root):
    cands = sorted(glob.glob(os.path.join(root, "assets/fonts/*.[to]tf")))
    cands += [p for p in FALLBACK if os.path.exists(p)]
    if not cands:
        raise SystemExit("No font found. Put a bold .ttf in assets/fonts/")
    return cands[0]


def _wrap(text, font, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.getlength(t) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def _label(slide, idx, fact_no):
    if slide.get("role") == "hook":
        return None
    if slide.get("role") == "outro":
        return "YOUR TURN"
    return f"FACT #{fact_no}"


def text_sprite(slide, label, font_path):
    hook = slide.get("role") == "hook"
    text = re.sub(r"^\s*FACT\s*:?\s*", "", slide["text"], flags=re.I)       # label is drawn separately
    size = C.HOOK_FONT_SIZE if hook else C.FONT_SIZE
    max_w = int(C.W * 0.84)
    while True:
        font = ImageFont.truetype(font_path, size)
        lines = _wrap(text, font, max_w)
        if len(lines) <= (6 if hook else 7) or size <= 46:
            break
        size = int(size * 0.92)
    stroke = max(5, size // 12)
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * 1.12)
    lab_font = ImageFont.truetype(font_path, int(size * 0.62))
    lab_h = int(lab_font.getmetrics()[0] * 1.5) if label else 0
    pad = 38
    w = int(max(font.getlength(l) for l in lines)) + pad * 2 + stroke * 2
    h = lab_h + lh * len(lines) + pad * 2 + stroke
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=34, fill=(0, 0, 0, C.BOX_ALPHA))
    y = pad
    if label:
        lw = lab_font.getlength(label)
        d.text(((w - lw) / 2, y), label, font=lab_font, fill=C.LABEL_COLOR, stroke_width=3, stroke_fill=(0, 0, 0))
        y += lab_h
    for l in lines:
        lw = font.getlength(l)
        d.text(((w - lw) / 2, y), l, font=font, fill=C.TEXT_COLOR, stroke_width=stroke, stroke_fill=(0, 0, 0))
        y += lh
    return img


def _faded(sp, a):
    out = sp.copy()
    out.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
    return out


def frame_events(slides, starts, durs, total, root):
    """Per-frame (sprite, x, y) with a fade-in at the start of every slide."""
    font = find_font(root)
    n_frames = int(total * C.FPS)
    ev = [None] * n_frames
    fade_frames = max(1, int(C.FADE * C.FPS))
    fact_no = 0
    for i, (s, t0, d) in enumerate(zip(slides, starts, durs)):
        if s.get("role") == "fact":
            fact_no += 1
        sp = text_sprite(s, _label(s, i, fact_no), font)
        x = (C.W - sp.width) // 2
        y = int(C.H * C.TEXT_Y - sp.height / 2)
        fades = [_faded(sp, (k + 1) / fade_frames) for k in range(fade_frames)]
        f0, f1 = int(t0 * C.FPS), min(n_frames, int((t0 + d) * C.FPS))
        for f in range(f0, f1):
            k = f - f0
            ev[f] = (fades[k] if k < fade_frames else sp, x, y)
    return ev
