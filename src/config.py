import os

def env(name, default):
    return os.environ.get(name) or default

# ---- Language ----
LANG = env("CONTENT_LANG", "fa").lower()        # "fa" = Persian (right-to-left), "en" = English
RTL = LANG in ("fa", "ar", "he", "ur")

# ---- Channel ----
# Themes rotate run by run (A/B test!). Set NICHE to lock one theme.
THEMES_BY_LANG = {
    "fa": ["حقایق عجیب و شوکه‌کننده درباره حیوانات", "مکان‌های باستانی اسرارآمیز و تمدن‌های گم‌شده"],
    "en": ["bizarre and shocking animal facts", "mysterious ancient places and lost civilizations"],
}
THEMES = THEMES_BY_LANG.get(LANG, THEMES_BY_LANG["en"])
NICHE = os.environ.get("NICHE") or ""
HASHTAGS_EXTRA = env("TT_HASHTAGS", "#دانستنی #حقایق_جالب" if LANG == "fa" else "#facts #didyouknow")
CREDIT = " عکس‌ها: Pexels" if LANG == "fa" else " Photos: Pexels"       # Pexels API terms: credit Pexels
LABELS = ({"fact": "واقعیت شماره {n}", "outro": "نوبت شماست"} if LANG == "fa"
          else {"fact": "FACT #{n}", "outro": "YOUR TURN"})

# ---- Video ----
W, H, FPS = 1080, 1920, 30
TARGET_SECONDS = float(env("TARGET_SECONDS", "65"))   # total video length (60-70 s wanted)
MIN_SLIDE = 3.2           # shortest time a slide stays on screen (s)
SLIDES = (12, 14)         # hook + facts + closing question
WORDS = (105, 165)        # total words on screen (short lines read faster)
PHOTOS_PER_SLIDE = int(env("PHOTOS_PER_SLIDE", "2"))   # 2 = picture changes in the middle of every slide (faster rhythm)
PROGRESS_BAR = env("PROGRESS_BAR", "0") == "1"          # thin progress bar at the top (off by default; set PROGRESS_BAR=1 to turn it on)
FADE = 0.35               # text fade-in (s)
NARRATE = env("NARRATE", "0") == "1"   # 1 = also read the text aloud with Gemini TTS (default: silent, add music in TikTok)

# ---- Gemini (Google AI Studio) ----
def _models(var, legacy_var, default):
    """Comma-separated list, best model first. A single legacy variable (if set) is tried first."""
    lst = [m.strip() for m in env(var, default).split(",") if m.strip()]
    first = os.environ.get(legacy_var)
    return ([first] + [m for m in lst if m != first]) if first else lst

# Fallback chain: every model gets 1 try + GEMINI_RETRIES retries (GEMINI_RETRY_WAIT seconds apart), then the next model is used.
# Model ids change/retire - edit these lists (or set the GitHub variables) when Google announces new ones.
TEXT_MODELS = _models("GEMINI_TEXT_MODELS", "GEMINI_TEXT_MODEL",
                      "gemini-3.1-pro-preview,gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite")
TTS_MODELS = _models("TTS_MODELS", "TTS_MODEL",
                     "gemini-3.1-flash-tts-preview,gemini-2.5-pro-preview-tts,gemini-2.5-flash-preview-tts")
GEMINI_RETRIES = int(env("GEMINI_RETRIES", "3"))
GEMINI_RETRY_WAIT = float(env("GEMINI_RETRY_WAIT", "20"))
GEMINI_STICKY = env("GEMINI_STICKY", "0") == "1"   # 1 = after a model failed, later calls in the same run start from the model that worked
TTS_VOICE = env("TTS_VOICE", "Charon")     # try: Algenib (gravelly), Orus, Alnilam, Fenrir ...
TTS_STYLE = env("TTS_STYLE", "Say in a gripping, calm, slightly mysterious documentary-narrator voice at a brisk, engaging pace")   # Persian voice quality is untested

# ---- Voice FX (ffmpeg) ----
VOICE_PITCH = float(env("VOICE_PITCH", "1.0"))   # <1 = deeper (e.g. 0.92). 1.0 = untouched
VOICE_ECHO = env("VOICE_ECHO", "0") == "1"       # add a light echo

# ---- Slide text ----
FONT_SIZE = 96
HOOK_FONT_SIZE = 108
TEXT_COLOR = (255, 255, 255)
LABEL_COLOR = (255, 214, 0)
HILITE_COLOR = (255, 214, 0)   # the shocking words of each fact
TEXT_Y = float(env("TEXT_Y", "0.27"))        # vertical centre of the text block (fraction of height): 0.27 = upper third, clear of TikTok's UI
BOX_ALPHA = int(env("BOX_ALPHA", "0"))       # box behind the text, 0 (none, default) - 255 (solid)
TEXT_TOP_MIN = 0.145                          # text never starts above this height (keeps the channel name clear)
SCRIM = float(env("SCRIM", "0.6"))           # soft dark gradient at the top for readability, 0 (off) - 1
SCRIM_HEIGHT = 0.5                           # how far down the gradient reaches (fraction of height)
TEXT_ANIM = 40                               # text slides up this many pixels while it fades in
CHANNEL_NAME = os.environ.get("CHANNEL_NAME") or "@TrueFactsVault"   # faint watermark at the top of every video; "-" turns it off
WATERMARK_OPACITY = float(env("WATERMARK_OPACITY", "0.45"))        # 0 (invisible) - 1 (solid)
WATERMARK_SIZE = int(env("WATERMARK_SIZE", "46"))
WATERMARK_Y = float(env("WATERMARK_Y", "0.088"))                   # vertical position (fraction of height), just under the progress bar
BRIGHTNESS = float(env("PHOTO_BRIGHTNESS", "-0.03"))   # 0 = original photo, negative = darker
PEXELS_SIZE = env("PEXELS_SIZE", "original")   # original = sharpest; use large2x for smaller downloads

# ---- TikTok posting ----
# "draft" = the video lands in your TikTok app inbox so you add a sound + caption there (30 s/day).
# "direct" = posted automatically (no TikTok library sound possible).
TIKTOK_MODE = env("TIKTOK_MODE", "draft")
TIKTOK_PRIVACY = env("TIKTOK_PRIVACY", "SELF_ONLY")   # direct mode only; PUBLIC_TO_EVERYONE only after TikTok audits your app
AI_LABEL = True                                        # narrator + footage selection are AI -> label as AI-generated

# ---- Telegram (optional): caption + hashtags are sent to you after every video ----
TELEGRAM_SEND_VIDEO = env("TELEGRAM_SEND_VIDEO", "0") == "1"   # 1 = also send the video file
