"""TikTok Content Posting API (Direct Post, FILE_UPLOAD) - refresh token, init, upload, poll status."""
import os, subprocess, time
import requests

BASE = os.environ.get("TIKTOK_API_BASE") or "https://open.tiktokapis.com"
CHUNK_LIMIT = 64 * 1024 * 1024        # videos up to 64 MB go up as ONE chunk
BIG_CHUNK = 32 * 1024 * 1024          # bigger videos: 32 MB chunks, remainder merged into the last one


class TikTokError(RuntimeError):
    pass


def _check(resp, what):
    try:
        data = resp.json()
    except Exception:
        raise TikTokError(f"{what}: HTTP {resp.status_code} - {resp.text[:300]}")
    err = data.get("error") or {}
    if resp.status_code >= 400 or (err.get("code") not in (None, "ok")):
        raise TikTokError(f"{what}: HTTP {resp.status_code} - {err.get('code')}: {err.get('message')} (log_id={err.get('log_id')})")
    return data


def refresh_access_token():
    """Exchange the long-lived refresh token for a fresh access token (valid ~24 h)."""
    key, secret, rt = (os.environ.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"))
    if not (key and secret and rt):
        raise TikTokError("Missing TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET / TIKTOK_REFRESH_TOKEN")
    r = requests.post(f"{BASE}/v2/oauth/token/",
                      headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": key, "client_secret": secret,
                            "grant_type": "refresh_token", "refresh_token": rt}, timeout=60)
    data = r.json()
    if "access_token" not in data:
        raise TikTokError(f"token refresh failed: {data}")
    new_rt = data.get("refresh_token")
    if new_rt and new_rt != rt:
        _save_new_refresh_token(new_rt)
    return data["access_token"]


def _save_new_refresh_token(new_rt):
    """TikTok may rotate the refresh token. Update the GitHub secret if we are allowed to."""
    repo, pat = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_PAT")
    if repo and pat:
        try:
            subprocess.run(["gh", "secret", "set", "TIKTOK_REFRESH_TOKEN", "--repo", repo],
                           input=new_rt, text=True, check=True, env={**os.environ, "GH_TOKEN": pat})
            print("[tiktok] refresh token rotated -> GitHub secret updated")
            return
        except Exception as e:
            print(f"[tiktok] WARNING: could not update secret automatically: {e}")
    print("[tiktok] WARNING: TikTok issued a NEW refresh token. Save it as the secret TIKTOK_REFRESH_TOKEN "
          "or the next run may fail. (Add a GH_PAT secret to automate this.)")


def creator_info(token):
    r = requests.post(f"{BASE}/v2/post/publish/creator_info/query/",
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                      timeout=60)
    return _check(r, "creator_info")["data"]


def _chunks(size):
    if size <= CHUNK_LIMIT:
        return size, 1
    return BIG_CHUNK, size // BIG_CHUNK


def upload_video(path, caption, privacy="SELF_ONLY", ai_generated=True, mode="direct"):
    """mode="direct": post immediately (scope video.publish).
    mode="draft": send to the creator's TikTok inbox as a draft (scope video.upload) - add sound + caption in the app."""
    token = refresh_access_token()
    size = os.path.getsize(path)
    chunk, count = _chunks(size)
    source_info = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
    if mode == "draft":
        endpoint, body = "/v2/post/publish/inbox/video/init/", {"source_info": source_info}
        print("[tiktok] sending video to your TikTok inbox as a draft")
    else:
        info = creator_info(token)
        options = info.get("privacy_level_options") or ["SELF_ONLY"]
        if privacy not in options:
            print(f"[tiktok] privacy '{privacy}' not allowed for this account/app {options}; using '{options[0]}'")
            privacy = options[0]
        print(f"[tiktok] posting as @{info.get('creator_username')} with privacy={privacy}")
        endpoint = "/v2/post/publish/video/init/"
        body = {
            "post_info": {
                "title": caption[:2200],
                "privacy_level": privacy,
                "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                "video_cover_timestamp_ms": 1000,
                "is_aigc": bool(ai_generated),
            },
            "source_info": source_info,
        }
    r = requests.post(f"{BASE}{endpoint}",
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                      json=body, timeout=60)
    data = _check(r, "video/init")["data"]
    publish_id, upload_url = data["publish_id"], data["upload_url"]

    with open(path, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1      # last chunk takes the remainder
            f.seek(start)
            payload = f.read(end - start + 1)
            ur = requests.put(upload_url, data=payload, timeout=300, headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(len(payload)),
                "Content-Range": f"bytes {start}-{end}/{size}",
            })
            if ur.status_code not in (200, 201, 206):
                raise TikTokError(f"upload chunk {i+1}/{count}: HTTP {ur.status_code} {ur.text[:300]}")
    print(f"[tiktok] uploaded {size} bytes, publish_id={publish_id}")
    return wait_for_publish(token, publish_id)


def wait_for_publish(token, publish_id, timeout=240):
    t0 = time.time()
    status = None
    while time.time() - t0 < timeout:
        r = requests.post(f"{BASE}/v2/post/publish/status/fetch/",
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                          json={"publish_id": publish_id}, timeout=60)
        d = _check(r, "status/fetch")["data"]
        status = d.get("status")
        print(f"[tiktok] status: {status}")
        if status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            return publish_id
        if status == "FAILED":
            raise TikTokError(f"TikTok rejected the video: {d.get('fail_reason')}")
        time.sleep(6)
    raise TikTokError(f"timed out waiting for TikTok (last status: {status})")
