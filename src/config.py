import os

def env(name, default):
    return os.environ.get(name) or default

# ---- Channel ----
# Themes rotate run by run (A/B test!). Set NICHE to lock one theme.
THEMES = ["bizarre and shocking animal facts", "mysterious ancient places and lost civilizations"]
NICHE = os.environ.get("NICHE") or ""
HASHTAGS_EXTRA = env("TT_HASHTAGS", "#fyp #facts #didyouknow #mindblown")

# ---- Video ----
W, H, FPS = 1080, 1920, 30
TARGET_SECONDS = float(env("TARGET_SECONDS", "65"))   # total video length (60-70 s wanted)
MIN_SLIDE = 4.0           # shortest time a slide stays on screen (s)
SLIDES = (10, 12)         # hook + facts + closing question
WORDS = (120, 185)        # total words on screen
FADE = 0.35               # text fade-in (s)
NARRATE = env("NARRATE", "0") == "1"   # 1 = also read the text aloud with Gemini TTS (default: silent, add music in TikTok)

# ---- Gemini (Google AI Studio) ----
# Model names change; override with GitHub variables / env vars if one is retired.
TEXT_MODEL = env("GEMINI_TEXT_MODEL", "gemini-3.7-flash")
TTS_MODEL = env("TTS_MODEL", "gemini-3.1-flash-tts-preview")
TTS_VOICE = env("TTS_VOICE", "Charon")     # try: Algenib (gravelly), Orus, Alnilam, Fenrir ...
TTS_STYLE = env("TTS_STYLE", "Say in a gripping, calm, slightly mysterious documentary-narrator voice at a brisk, engaging pace")

# ---- Voice FX (ffmpeg) ----
VOICE_PITCH = float(env("VOICE_PITCH", "1.0"))   # <1 = deeper (e.g. 0.92). 1.0 = untouched
VOICE_ECHO = env("VOICE_ECHO", "0") == "1"       # add a light echo

# ---- Slide text ----
FONT_SIZE = 82
HOOK_FONT_SIZE = 96
TEXT_COLOR = (255, 255, 255)
LABEL_COLOR = (255, 214, 0)
TEXT_Y = 0.60             # vertical centre of the text block (fraction of height) - clear of TikTok's bottom UI
PEXELS_SIZE = env("PEXELS_SIZE", "large2x")

# ---- TikTok posting ----
# "draft" = the video lands in your TikTok app inbox so you add a sound + caption there (30 s/day).
# "direct" = posted automatically (no TikTok library sound possible).
TIKTOK_MODE = env("TIKTOK_MODE", "draft")
TIKTOK_PRIVACY = env("TIKTOK_PRIVACY", "SELF_ONLY")   # direct mode only; PUBLIC_TO_EVERYONE only after TikTok audits your app
AI_LABEL = True                                        # narrator + footage selection are AI -> label as AI-generated
