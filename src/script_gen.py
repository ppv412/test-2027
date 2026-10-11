"""Script writer: Gemini writes a shocking-but-true facts slideshow, then a second pass fact-checks it."""
import json, os, re, time
import config as C

PROMPT = """You write on-screen text for a 60-70 second TikTok photo slideshow in ENGLISH. Theme: {theme}.

Rules:
- Pick ONE angle (e.g. "animals with unbelievable abilities", "ancient sites that still baffle experts"){forced}. It must NOT repeat or closely resemble these earlier videos: {titles}
- Write {smin}-{smax} slides, {wmin}-{wmax} words in total.
- Slide 1 is the HOOK: a curiosity gap in max 14 words - a concrete number, a contradiction or a question that makes people stay (e.g. "This 11,000-year-old site rewrote the history of civilisation."). Never a generic claim like "these structures prove our ancestors were smart".
- The last slide is a closing question that makes people comment: a this-or-that choice or a "which would you pick" question. No "share your thoughts".
- The slides in between are facts. Each fact: max 16 words, simple spoken English, starts with the most surprising element, no numbering, no "FACT:" prefix, no emojis, no hashtags.
- Every fact must be surprising AND verifiable. Include ONLY claims you are highly confident are accurate and widely documented. No exaggeration, no exact numbers unless certain. Prefer famous, well-documented examples.
- For every slide give "key": the 1-3 most shocking words copied EXACTLY from its text (they will be highlighted).
- For every slide give "photo": 2-4 words to search a stock-photo site: a concrete, real, photographable subject (a species name or a famous place, e.g. "octopus underwater", "Machu Picchu Peru"). Use the exact place name ONLY for very famous places; otherwise a generic visual ("ancient stone ruins"). Also give "photo2": a clearly different second picture for the same slide (another angle, detail or closely related subject). Never people's names or brands.
- No conspiracy theories as fact, no pseudo-science, no claims about aliens, no defamation, no graphic violence.

Return ONLY JSON of this shape:
{{"title": "...", "caption": "one line, max 120 chars, no hashtags",
  "hashtags": ["#tag1", "#tag2", "#tag3"],
  "slides": [{{"role": "hook|fact|outro", "text": "...", "key": "...", "photo": "...", "photo2": "..."}}]}}"""

CHECK_PROMPT = """You are a strict fact-checker for a TikTok facts channel.
Check every claim in this slideshow. Remove or rewrite anything wrong, disputed, exaggerated or unverifiable, keeping the same JSON shape,
{smin}-{smax} slides, a strong hook and a closing question. If a fact is only partly true, make it precise instead of dramatic.

Slideshow:
{script}

Return ONLY JSON: {{"verdict": "ok" | "fix" | "reject", "notes": "short", "script": <the corrected object, same shape>}}
Use "ok" only if every claim is accurate as written. Use "reject" if too many facts cannot be verified."""


def _json_call(prompt):
    from google import genai
    from google.genai import types
    import gemini_retry

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def one(model):
        r = client.models.generate_content(model=model, contents=prompt,
                                           config=types.GenerateContentConfig(response_mime_type="application/json"))
        txt = re.sub(r"^```(?:json)?|```$", "", (r.text or "").strip(), flags=re.M).strip()
        return json.loads(txt)

    return gemini_retry.call(C.TEXT_MODELS, one, "script")


def validate(s):
    slides = s.get("slides")
    if not isinstance(slides, list) or not (C.SLIDES[0] - 1 <= len(slides) <= C.SLIDES[1] + 2):
        return False
    if any(not str(x.get("text", "")).strip() for x in slides):
        return False
    words = sum(len(str(x["text"]).split()) for x in slides)
    return C.WORDS[0] - 20 <= words <= C.WORDS[1] + 30 and bool(s.get("title"))


def generate_script(history_titles, theme, forced_topic=None):
    forced = f" - the angle must be: {forced_topic}" if forced_topic else ""
    titles = "; ".join(history_titles[-80:]) or "(none yet)"
    for attempt in range(4):
        draft = _json_call(PROMPT.format(theme=theme, forced=forced, titles=titles, smin=C.SLIDES[0], smax=C.SLIDES[1],
                                         wmin=C.WORDS[0], wmax=C.WORDS[1]))
        if not validate(draft):
            print(f"[script] attempt {attempt+1}: draft failed validation, retrying")
            continue
        check = _json_call(CHECK_PROMPT.format(script=json.dumps(draft, ensure_ascii=False),
                                               smin=C.SLIDES[0], smax=C.SLIDES[1]))
        verdict = check.get("verdict")
        print(f"[script] fact-check: {verdict} - {check.get('notes', '')}")
        if verdict == "ok":
            return draft
        if verdict == "fix" and isinstance(check.get("script"), dict) and validate(check["script"]):
            return check["script"]
    raise RuntimeError("could not produce a slideshow that passed validation + fact-check")


def fake_script():
    """Offline test script (no API)."""
    rows = [
        ("hook", "This animal has three hearts and blue blood.", "three hearts and blue blood", "octopus underwater", "octopus eye"),
        ("fact", "An octopus pumps blue blood through nine brains.", "nine brains", "octopus tentacles", "coral reef fish"),
        ("fact", "Wombats are the only animals that produce cube-shaped droppings.", "cube-shaped droppings", "wombat", "wombat baby"),
        ("fact", "Honey found in Egyptian tombs was still edible after 3,000 years.", "3,000 years", "honey jar", "honey bee"),
        ("fact", "Crows recognise human faces and remember them for years.", "remember them for years", "crow bird", "crow portrait"),
        ("fact", "Sea otters hold hands while sleeping so they do not drift apart.", "hold hands", "sea otter", "otter sleeping"),
        ("fact", "A snail can sleep for up to three years in dry weather.", "three years", "snail macro", "snail leaf"),
        ("fact", "Axolotls can regrow limbs, hearts and even parts of the brain.", "regrow limbs", "axolotl", "axolotl pink"),
        ("fact", "A group of flamingos is officially called a flamboyance.", "flamboyance", "flamingo", "flamingos group"),
        ("fact", "Elephants seem to mourn: they return to the bones of the dead.", "mourn", "elephant", "elephant family"),
        ("fact", "A mantis shrimp punches with the speed of a bullet.", "speed of a bullet", "mantis shrimp", "coral reef"),
        ("fact", "Tardigrades survive the vacuum of space and extreme radiation.", "vacuum of space", "tardigrade microscope", "water bear"),
        ("outro", "Which is wilder: nine brains or a flamboyance of flamingos?", "nine brains", "forest sunrise", "wild nature"),
    ]
    return {"title": "13 Animal Facts (test)", "caption": "Animal facts that sound fake but are real.",
            "hashtags": ["#animals", "#facts"],
            "slides": [{"role": r, "text": t, "key": k, "photo": p, "photo2": p2} for r, t, k, p, p2 in rows]}
