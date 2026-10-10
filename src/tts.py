"""Narration: Gemini TTS (Google AI Studio) + light ffmpeg voice processing. One clip per sentence."""
import os, subprocess, time, wave
import config as C


def _run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-1200:])


def _gemini_pcm(text: str) -> bytes:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    last = None
    for attempt in range(5):
        try:
            resp = client.models.generate_content(
                model=C.TTS_MODEL,
                contents=f"{C.TTS_STYLE}: {text}",
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=C.TTS_VOICE)
                        )
                    ),
                ),
            )
            return resp.candidates[0].content.parts[0].inline_data.data
        except Exception as e:  # preview models have tight rate limits
            last = e
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Gemini TTS failed: {last}")


def _fake_wav(text: str, path: str):
    """Offline test mode: a quiet tone whose length depends on the text."""
    dur = max(0.9, 0.065 * len(text))
    _run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=140:duration={dur}",
          "-af", "volume=0.15", "-ar", "24000", "-ac", "1", path])


def _fx(src: str, dst: str):
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse")
    parts = [trim]
    p = C.VOICE_PITCH
    if abs(p - 1.0) > 0.01:
        parts.append(f"asetrate=24000*{p},aresample=24000,atempo={1/p:.4f}")
    parts.append("highpass=f=70,acompressor=threshold=0.08:ratio=3:attack=5:release=80")
    if C.VOICE_ECHO:
        parts.append("aecho=0.8:0.85:55|130:0.25|0.15")
    parts.append("loudnorm=I=-14:TP=-1.5:LRA=7")
    _run(["ffmpeg", "-y", "-i", src, "-af", ",".join(parts), "-ar", "44100", "-ac", "2", dst])


def duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def narrate(sentences, workdir: str, dry_run: bool = False):
    """sentences: list[str]. Returns list of (fx_wav_path, duration_s)."""
    os.makedirs(workdir, exist_ok=True)
    result = []
    for i, text in enumerate(sentences):
        raw = os.path.join(workdir, f"raw_{i}.wav")
        fx = os.path.join(workdir, f"fx_{i}.wav")
        if dry_run:
            _fake_wav(text, raw)
        else:
            pcm = _gemini_pcm(text)
            with wave.open(raw, "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000)
                wf.writeframes(pcm)
        _fx(raw, fx)
        result.append((fx, duration(fx)))
    return result
