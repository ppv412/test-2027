# TikTok auto-channel v3 - photo slideshows of shocking, true facts (60-70 s)

Every run: Gemini picks an angle and writes ~11 slides (hook -> numbered facts -> closing question), a second pass fact-checks it,
Pexels photos are matched to each slide (slow zoom), the text fades in over the photo, and the video is sent to TikTok.
**No music is mixed in** - you add a TikTok sound inside the app. The video has a silent audio track (or narration if `NARRATE=1`).

Themes alternate run by run (A/B test): **animal facts** / **ancient places & lost civilizations**.
Each run saves `photo_stats_*.json` (how many Pexels results each query had), the script JSON and a ready-to-paste caption.

```
src/script_gen.py -> src/photos.py -> src/slides.py + src/render.py -> src/audio.py -> src/tiktok.py
.github/workflows/make-video.yml (daily cron)   data/history.json (titles + theme of every video)
scripts/compare_pexels.py  (animals vs ancient places photo counts)   scripts/get_tiktok_tokens.py (one-time login)
```

## Animals or ancient places on Pexels?
I could not find a reliable public count, so measure it: `PEXELS_API_KEY=... python scripts/compare_pexels.py`
(prints total results for 12 typical subjects per theme). My expectation (not verified): animals have far more photos;
famous ancient sites are well covered, obscure ones thin. The script prompt asks Gemini to use famous, photographable subjects.

## Setup
GitHub repo -> Settings -> Secrets and variables -> Actions
| Name | Type | Notes |
|---|---|---|
| `GEMINI_API_KEY` | secret | Google AI Studio (script, and voice if `NARRATE=1`) |
| `PEXELS_API_KEY` | secret | free; limit 200 requests/hour (a video needs ~11) |
| `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN` | secrets | see below |
| `GH_PAT` | secret, optional | stores a rotated TikTok refresh token automatically |
| `REVIEW_FIRST` | variable | `1` = never send to TikTok, only make video + script (recommended for week 1: READ the facts) |
| `TIKTOK_MODE` | variable | `draft` (default) or `direct` |
| `NICHE`, `NARRATE`, `TARGET_SECONDS`, `GEMINI_TEXT_MODEL`, `TTS_MODEL`, `TTS_VOICE`, `TIKTOK_PRIVACY` | variables, optional | defaults in `src/config.py` |

Optional: put a bold `.ttf` in `assets/fonts/` (DejaVu Bold otherwise) and photos in `assets/backgrounds/` (used if Pexels fails).

### TikTok modes - why `draft` is the default
As far as I know the Content Posting API cannot attach a sound from TikTok's music library (verify in TikTok's docs).
- `draft`: the video appears in your TikTok app inbox/drafts; open it, pick a trending sound, paste the caption (shown in the
  Actions run summary and saved as `caption_*.txt`), post. ~30 seconds per day. Scope `video.upload`.
- `direct`: posted automatically, but without a library sound (only the video's own audio). Scope `video.publish`. Unaudited apps can only post
  private (`SELF_ONLY`) until TikTok audits the app; then set `TIKTOK_PRIVACY=PUBLIC_TO_EVERYONE`. Marked AI-generated (`is_aigc`).
  In draft mode, switch the AI-generated label on yourself in the app.

### TikTok app
1. developers.tiktok.com -> create app, add **Login Kit** + **Content Posting API** (Direct Post on), scopes `video.upload` + `video.publish`.
2. Register an https redirect URI you control (may 404; you only copy `code=`). Add your account as Target User.
3. Locally: `pip install requests`; set `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REDIRECT_URI`; run `python scripts/get_tiktok_tokens.py`.
4. Save the three TikTok secrets.

## Run
- Offline test: `python src/main.py --dry-run --no-upload`
- Real, no sending: `GEMINI_API_KEY=... PEXELS_API_KEY=... python src/main.py --no-upload`
- Force theme/angle: `--theme 0|1`, `--topic "animals that survive extreme cold"`
- GitHub: Actions -> make-video -> Run workflow.

## Honest notes
- The fact-check is another AI pass, not a guarantee. Read the scripts in the artifacts before you stop using `REVIEW_FIRST=1`.
- No format guarantees views. Compare the two themes over 2-3 weeks (watch time, completion, shares) and keep the winner.
- Pexels photos are free to use, but check their licence page; fonts must be licensed too.
- Tested only against mock servers for Gemini-free parts, Pexels and TikTok. First real run may need small fixes - send me the log.
