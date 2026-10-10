"""Script writer: Gemini writes a shocking-but-true facts slideshow, then a second pass fact-checks it."""
import json, os, re, time
import config as C

PROMPT = """You write on-screen text for a 60-70 second TikTok photo slideshow in ENGLISH. Theme: {theme}.

Rules:
- Pick ONE angle (e.g. "animals with unbelievable abilities", "ancient sites that still baffle experts"){forced}. It must NOT repeat or closely resemble these earlier videos: {titles}
- Write {smin}-{smax} slides, {wmin}-{wmax} words in total. Slide 1 is the HOOK (a bold promise or question that makes people stay). The last slide is a closing question that invites comments. The slides in between are numbered facts.
- Every fact must be surprising AND verifiable. Include ONLY claims you are highly confident are accurate and widely documented. No exaggeration, no "scientists say" without substance, no exact numbers unless certain. Prefer well-known examples over obscure ones.
- Each slide's text: max 24 words, plain language, no emojis, no hashtags.
- Each slide needs "photo": 2-4 words to search a stock-photo site. It must be a concrete, real, photographable subject: a species name or a famous place (e.g. "octopus underwater", "Machu Picchu Peru", "Petra Jordan"). For obscure subjects use a generic visual ("ancient stone ruins", "deep sea fish"). Never people's names or brands.
- No conspiracy theories as fact, no pseudo-science, no claims about aliens, no defamation, no graphic violence.

Return ONLY JSON of this shape:
{{"title": "...", "caption": "one line, max 120 chars, no hashtags",
  "hashtags": ["#tag1", "#tag2", "#tag3"],
  "slides": [{{"role": "hook|fact|outro", "text": "...", "photo": "..."}}]}}"""

CHECK_PROMPT = """You are a strict fact-checker for a TikTok facts channel.
Check every claim in this slideshow. Remove or rewrite anything wrong, disputed, exaggerated or unverifiable, keeping the same JSON shape,
{smin}-{smax} slides, a strong hook and a closing question. If a fact is only partly true, make it precise instead of dramatic.

Slideshow:
{script}

Return ONLY JSON: {{"verdict": "ok" | "fix" | "reject", "notes": "short", "script": <the corrected object, same shape>}}
Use "ok" only if every claim is accurate as written. Use "reject" if too many facts cannot be verified."""


def _json_call(prompt, temperature=0.9):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    last = None
    for attempt in range(4):
        try:
            r = client.models.generate_content(
                model=C.TEXT_MODEL, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=temperature))
            txt = re.sub(r"^```(?:json)?|```$", "", r.text.strip(), flags=re.M).strip()
            return json.loads(txt)
        except Exception as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Gemini text call failed: {last}")


def validate(s):
    slides = s.get("slides")
    if not isinstance(slides, list) or not (C.SLIDES[0] - 1 <= len(slides) <= C.SLIDES[1] + 2):
        return False
    if any(not str(x.get("text", "")).strip() for x in slides):
        return False
    words = sum(len(str(x["text"]).split()) for x in slides)
    return C.WORDS[0] - 25 <= words <= C.WORDS[1] + 35 and bool(s.get("title"))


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
                                               smin=C.SLIDES[0], smax=C.SLIDES[1]), temperature=0.2)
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
        ("hook", "10 animals that break everything you thought you knew", "wildlife"),
        ("fact", "FACT: An octopus has three hearts, and two of them stop when it swims.", "octopus underwater"),
        ("fact", "FACT: Wombats produce cube-shaped droppings, the only known animal to do so.", "wombat"),
        ("fact", "FACT: A group of flamingos is called a flamboyance.", "flamingo"),
        ("fact", "FACT: Honey never spoils. Edible honey was found in ancient Egyptian tombs.", "honey bee"),
        ("fact", "FACT: Crows can recognise human faces and hold grudges for years.", "crow bird"),
        ("fact", "FACT: Sea otters hold hands while sleeping so they do not drift apart.", "sea otter"),
        ("fact", "FACT: A snail can sleep for up to three years in dry weather.", "snail macro"),
        ("fact", "FACT: Axolotls can regrow limbs, parts of their heart and even brain tissue.", "axolotl"),
        ("fact", "FACT: Elephants are among the few animals that seem to mourn their dead.", "elephant"),
        ("outro", "Which of these shocked you the most? Tell us below.", "forest sunrise"),
    ]
    return {"title": "10 Animal Facts (test)", "caption": "Animal facts that sound fake but are real.",
            "hashtags": ["#animals", "#facts"],
            "slides": [{"role": r, "text": t, "photo": p} for r, t, p in rows]}
