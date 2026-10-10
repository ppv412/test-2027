"""Call Gemini with a model fallback chain: best model first, N retries 20 s apart, then the next model, down to the last one."""
import time
import config as C


def _is_fatal(low):
    """Errors that no other model can fix (bad key)."""
    return any(k in low for k in ("api key not valid", "api_key_invalid", "unauthenticated", "api key expired"))


def _skip_model(low):
    """Model retired / not available for this key: retrying is pointless, go to the next model at once."""
    return any(k in low for k in ("404", "not_found", "is not found", "no longer available", "permission_denied", "403"))


_start = {}     # only used when GEMINI_STICKY=1


def call(models, fn, what):
    """fn(model_id) -> result. Raises RuntimeError if every model fails."""
    total = C.GEMINI_RETRIES + 1
    last = None
    key = tuple(models)
    first = _start.get(key, 0) if C.GEMINI_STICKY else 0
    for mi, model in enumerate(models):
        if mi < first:
            continue
        for attempt in range(1, total + 1):
            try:
                result = fn(model)
                if mi or attempt > 1:
                    print(f"[gemini] {what}: OK with {model} (attempt {attempt})")
                if C.GEMINI_STICKY:
                    _start[key] = mi
                return result
            except Exception as e:
                last = e
                msg = str(e).replace("\n", " ")
                low = msg.lower()
                if _is_fatal(low):
                    raise RuntimeError(f"{what}: the Gemini API key is invalid or expired: {msg[:200]}")
                print(f"[gemini] {what}: {model} attempt {attempt}/{total} failed: {msg[:200]}")
                if _skip_model(low):
                    break
                if attempt < total:
                    time.sleep(C.GEMINI_RETRY_WAIT)
        nxt = models[mi + 1] if mi + 1 < len(models) else None
        print(f"[gemini] {what}: giving up on {model}" + (f", switching to {nxt}" if nxt else ", no models left"))
    raise RuntimeError(f"{what}: all {len(models)} models failed. Last error: {str(last)[:300]}")
