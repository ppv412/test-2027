"""Send the caption + hashtags (and optionally the video) to your Telegram chat."""
import html, os
import requests

BASE = os.environ.get("TELEGRAM_API_BASE") or "https://api.telegram.org"


def send(title, description, hashtags, video_path=None, with_video=False):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print("[telegram] skipped (no TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)")
        return False
    body = f"{description}\n\n{hashtags}".strip()
    text = f"<b>{html.escape(title)}</b>\n\nTap to copy:\n<code>{html.escape(body)}</code>"
    try:
        r = requests.post(f"{BASE}/bot{token}/sendMessage", timeout=30,
                          data={"chat_id": chat, "text": text[:4000], "parse_mode": "HTML", "disable_web_page_preview": True})
        if not r.ok:
            print(f"[telegram] sendMessage failed: {r.status_code} {r.text[:200]}")
            return False
        if with_video and video_path:
            with open(video_path, "rb") as f:
                rv = requests.post(f"{BASE}/bot{token}/sendVideo", timeout=300,
                                   data={"chat_id": chat, "supports_streaming": "true"}, files={"video": f})
            if not rv.ok:
                print(f"[telegram] sendVideo failed: {rv.status_code} {rv.text[:200]}")
        print("[telegram] sent")
        return True
    except Exception as e:                       # never break the video run because of Telegram
        print(f"[telegram] error: {e}")
        return False
