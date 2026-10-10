"""Which theme has more photos on Pexels? Counts search results for typical subjects of each theme.

  export PEXELS_API_KEY=...        (free key: pexels.com/api)
  python scripts/compare_pexels.py
Uses ~24 API requests (Pexels free limit: 200 per hour).
"""
import os, sys, time
import requests

KEY = os.environ.get("PEXELS_API_KEY") or sys.exit("Set PEXELS_API_KEY first")
THEMES = {
    "animals": ["animals", "wildlife", "octopus", "owl", "wolf", "elephant", "jellyfish", "lion", "crow", "flamingo", "sea otter", "snake"],
    "ancient places": ["ancient ruins", "pyramids of giza", "machu picchu", "petra jordan", "angkor wat", "stonehenge",
                       "acropolis", "colosseum", "temple ruins", "ancient city", "great wall of china", "parthenon"],
}
for theme, terms in THEMES.items():
    total, rows = 0, []
    for t in terms:
        r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": KEY},
                         params={"query": t, "per_page": 1}, timeout=30)
        n = r.json().get("total_results", 0) if r.ok else 0
        rows.append((t, n)); total += n
        time.sleep(0.3)
    print(f"\n== {theme}: total {total:,}  (average per subject {total // len(terms):,})")
    for t, n in sorted(rows, key=lambda x: -x[1]):
        print(f"   {n:>9,}  {t}")
