"""Composite captions over the background video, streaming frames through ffmpeg."""
import subprocess
from PIL import Image
import config as C


def composite(bg_path, frame_events, out_path):
    fsize = C.W * C.H * 3
    reader = subprocess.Popen(["ffmpeg", "-v", "error", "-i", bg_path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{C.W}x{C.H}", "-r", str(C.FPS), "-i", "-",
         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    f = 0
    while True:
        buf = reader.stdout.read(fsize)
        if len(buf) < fsize:
            break
        ev = frame_events[f] if f < len(frame_events) else None
        if ev:
            sp, x, y = ev
            img = Image.frombytes("RGB", (C.W, C.H), buf)
            img.paste(sp, (x, y), sp)
            buf = img.tobytes()
        writer.stdin.write(buf)
        f += 1
    reader.stdout.close(); reader.wait()
    writer.stdin.close(); writer.wait()
    return f
