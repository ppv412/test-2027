"""Photos: Pexels photo search (free API key) -> fallback to your own images -> fallback to a dark texture."""
import glob, os, random
import requests
import config as C

PEXELS = os.environ.get("PEXELS_API_BASE") or "https://api.pexels.com"


def _search(key, term, orientation):
    params = {"query": term, "per_page": 15}
    if orientation:
        params["orientation"] = orientation
    r = requests.get(f"{PEXELS}/v1/search", headers={"Authorization": key}, params=params, timeout=30)
    r.raise_for_status()
    d = r.json()
    return d.get("photos", []), d.get("total_results")


def find_photo(term, workdir, used, rng):
    """Returns (path or None, total_results or None)."""
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return None, None
    try:
        photos, total = _search(key, term, "portrait")
        if len(photos) < 3:                                   # too few portrait results -> any orientation
            photos, total = _search(key, term, None)
    except Exception as e:
        print(f"[photos] pexels search failed for '{term}': {e}")
        return None, None
    fresh = [p for p in photos if p.get("id") not in used]
    pool = (fresh or photos)[:5]                              # best matches first; reuse an earlier photo if all were used
    rng.shuffle(pool)
    for p in pool:
        url = (p.get("src") or {}).get(C.PEXELS_SIZE) or (p.get("src") or {}).get("large")
        if not url:
            continue
        path = os.path.join(workdir, f"pexels_{p['id']}.jpg")
        try:
            if not os.path.exists(path):
                dl = requests.get(url, timeout=60)
                dl.raise_for_status()
                open(path, "wb").write(dl.content)
        except Exception as e:
            print(f"[photos] download failed: {e}")
            continue
        used.add(p["id"])
        return path, total
    return None, total


def local_images(root):
    return sorted(glob.glob(os.path.join(root, "assets/backgrounds/*.[jp][pn]g")))
