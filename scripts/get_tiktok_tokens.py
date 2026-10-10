"""One-time helper: get your TikTok refresh token (run it on your own computer).

Before you start (developers.tiktok.com):
  1. Create an app, add the products "Login Kit" and "Content Posting API" (enable Direct Post).
  2. Register a redirect URI (https://...) that you control, e.g. a GitHub Pages URL. It only has to open
     (even a 404 page is fine) - you just copy the `code=` value from the browser address bar.
  3. Add yourself as a Target User while the app is in sandbox/unaudited mode.

Usage:
  export TIKTOK_CLIENT_KEY=...  TIKTOK_CLIENT_SECRET=...  TIKTOK_REDIRECT_URI=https://you.github.io/callback
  python scripts/get_tiktok_tokens.py
"""
import os, secrets, sys, urllib.parse
import requests

key = os.environ["TIKTOK_CLIENT_KEY"]
secret = os.environ["TIKTOK_CLIENT_SECRET"]
redirect = os.environ["TIKTOK_REDIRECT_URI"]

state = secrets.token_urlsafe(8)
url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
    "client_key": key, "scope": "user.info.basic,video.upload,video.publish", "response_type": "code",
    "redirect_uri": redirect, "state": state})
print("\n1) Open this URL in your browser and approve:\n\n" + url + "\n")
print("2) You will be redirected to your redirect URI. Copy the whole address (or just the code= part).")
raw = input("\nPaste here: ").strip()
code = raw
if "code=" in raw:
    code = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query).get("code", [raw.split("code=")[1].split("&")[0]])[0]
code = urllib.parse.unquote(code)

r = requests.post("https://open.tiktokapis.com/v2/oauth/token/",
                  headers={"Content-Type": "application/x-www-form-urlencoded"},
                  data={"client_key": key, "client_secret": secret, "code": code,
                        "grant_type": "authorization_code", "redirect_uri": redirect}, timeout=60)
d = r.json()
if "refresh_token" not in d:
    sys.exit(f"Failed: {d}")
print("\nSUCCESS. Add these as GitHub Actions secrets:")
print("  TIKTOK_CLIENT_KEY     =", key)
print("  TIKTOK_CLIENT_SECRET  = (your client secret)")
print("  TIKTOK_REFRESH_TOKEN  =", d["refresh_token"])
print("\n(open_id:", d.get("open_id"), "| scopes:", d.get("scope"), ")")
