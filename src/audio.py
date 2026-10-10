"""Audio track: optional narration, otherwise silence (you add a TikTok sound in the app)."""
import subprocess


def _run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])


def silent(total, out_wav):
    _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{total:.2f}", out_wav])


def narration(voice_items, total, out_wav):
    """voice_items: [(wav, start_s)] -> one padded track."""
    inputs, filters, labels = [], [], []
    for i, (wav, start) in enumerate(voice_items):
        inputs += ["-i", wav]
        ms = int(start * 1000)
        filters.append(f"[{i}:a]adelay={ms}|{ms}[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"amix=inputs={len(voice_items)}:normalize=0,apad=whole_dur={total:.2f},alimiter=limit=0.95[out]")
    _run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]",
          "-t", f"{total:.2f}", "-ar", "44100", out_wav])
