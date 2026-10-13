"""Composite text + progress bar over the background video, streaming frames through ffmpeg."""
import subprocess
import numpy as np
from PIL import Image
import config as C


def composite(bg_path, frame_events, out_path, wm=None):
    fsize = C.W * C.H * 3
    n_total = max(1, len(frame_events))
    reader = subprocess.Popen(["ffmpeg", "-v", "error", "-i", bg_path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{C.W}x{C.H}", "-r", str(C.FPS), "-i", "-",
         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    bar_y0, bar_y1 = int(C.H * 0.058), int(C.H * 0.058) + 8     # thin line just below TikTok's top UI
    margin = int(C.W * 0.06)
    f = 0
    while True:
        buf = reader.stdout.read(fsize)
        if len(buf) < fsize:
            break
        ev = frame_events[f] if f < len(frame_events) else None
        if ev or wm or C.PROGRESS_BAR:
            arr = np.frombuffer(buf, dtype=np.uint8).copy().reshape(C.H, C.W, 3)
            if C.PROGRESS_BAR:
                fill = margin + int((C.W - 2 * margin) * min(1.0, (f + 1) / n_total))
                track = arr[bar_y0:bar_y1, margin:C.W - margin].astype(np.uint16)
                arr[bar_y0:bar_y1, margin:C.W - margin] = ((track * 55 + 255 * 100) // 155).astype(np.uint8)   # faint track
                arr[bar_y0:bar_y1, margin:fill] = 255
            if ev or wm:
                img = Image.fromarray(arr)
                if ev:
                    sp, x, y = ev
                    img.paste(sp, (x, y), sp)
                if wm:
                    img.paste(wm[0], (wm[1], wm[2]), wm[0])
                arr = np.asarray(img)
            buf = arr.tobytes()
        writer.stdin.write(buf)
        f += 1
    reader.stdout.close(); reader.wait()
    writer.stdin.close(); writer.wait()
    return f
