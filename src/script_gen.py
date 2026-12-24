"""Script writer: Gemini writes a shocking-but-true facts slideshow, then a second pass fact-checks it."""
import json, os, re, time
import config as C

LANG_RULES = {
    "en": {
        "lang": "ENGLISH",
        "style": "simple spoken English",
        "hook_example": '"This 11,000-year-old site rewrote the history of civilisation."',
        "tags": "3 relevant English hashtags",
    },
    "fa": {
        "lang": "PERSIAN (Farsi), written in Persian script",
        "style": "natural, modern, conversational Persian like a popular facts creator - short punchy sentences, NOT a word-for-word translation from English; keep names of animals and places in their usual Persian spelling",
        "hook_example": '"این مکان ۱۱ هزار ساله تاریخ تمدن را عوض کرد."',
        "tags": "3 relevant Persian hashtags (use an underscore between words, e.g. #حقایق_جالب)",
    },
}

PROMPT = """You write on-screen text for a 60-70 second TikTok photo slideshow. Write ALL on-screen text in {lang}. Theme: {theme}.

Rules:
- Pick ONE angle (e.g. "animals with unbelievable abilities", "ancient sites that still baffle experts"){forced}. It must NOT repeat or closely resemble these earlier videos: {titles}
- Write {smin}-{smax} slides, {wmin}-{wmax} words in total.
- Slide 1 is the HOOK: a curiosity gap in max 14 words - a concrete number, a contradiction or a question that makes people stay (e.g. {hook_example}). Never a generic claim like "these structures prove our ancestors were smart".
- The last slide is a closing question that makes people comment: a this-or-that choice or a "which would you pick" question. No "share your thoughts".
- The slides in between are facts. Each fact: max 16 words, {style}, starts with the most surprising element, no numbering, no "FACT:" prefix, no emojis, no hashtags.
- Every fact must be surprising AND verifiable. Include ONLY claims you are highly confident are accurate and widely documented. No exaggeration, no exact numbers unless certain. Prefer famous, well-documented examples.
- For every slide give "key": the 1-3 most shocking words copied EXACTLY (same spelling) from its text (they will be highlighted).
- For every slide give "photo": 2-4 ENGLISH words to search a stock-photo site: a concrete, real, photographable subject (a species name or a famous place, e.g. "octopus underwater", "Machu Picchu Peru"). Use the exact place name ONLY for very famous places; otherwise a generic visual ("ancient stone ruins"). Also give "photo2": a clearly different second picture for the same slide (another angle, detail or closely related subject), also in English. Never people's names or brands.
- "title" and "caption" are in {lang} too. Give {tags}.
- No conspiracy theories as fact, no pseudo-science, no claims about aliens, no defamation, no graphic violence.

Return ONLY JSON of this shape:
{{"title": "...", "caption": "one line, max 120 chars, no hashtags",
  "hashtags": ["#tag1", "#tag2", "#tag3"],
  "slides": [{{"role": "hook|fact|outro", "text": "...", "key": "...", "photo": "...", "photo2": "..."}}]}}"""

CHECK_PROMPT = """You are a strict fact-checker for a TikTok facts channel.
Check every claim in this slideshow. Remove or rewrite anything wrong, disputed, exaggerated or unverifiable, keeping the same JSON shape and the SAME LANGUAGE and script as the original text ("photo" and "photo2" stay English),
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
        lr = LANG_RULES.get(C.LANG, LANG_RULES["en"])
        draft = _json_call(PROMPT.format(theme=theme, forced=forced, titles=titles, smin=C.SLIDES[0], smax=C.SLIDES[1],
                                         wmin=C.WORDS[0], wmax=C.WORDS[1], lang=lr["lang"], style=lr["style"],
                                         hook_example=lr["hook_example"], tags=lr["tags"]))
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
    if C.LANG == "fa":
        rows = [
            ("hook", "این حیوان سه قلب و خون آبی دارد.", "سه قلب", "octopus underwater", "octopus eye"),
            ("fact", "اختاپوس نه مغز دارد: یک مغز اصلی و یک مغز کوچک در هر بازو.", "نه مغز", "octopus tentacles", "coral reef fish"),
            ("fact", "ومبت‌ها تنها حیواناتی هستند که فضله مکعبی تولید می‌کنند.", "فضله مکعبی", "wombat", "wombat baby"),
            ("fact", "کلاغ‌ها چهره انسان‌ها را به خاطر می‌سپارند و سال‌ها یادشان می‌ماند.", "سال‌ها یادشان می‌ماند", "crow bird", "crow portrait"),
            ("fact", "سمورهای دریایی هنگام خواب دست یکدیگر را می‌گیرند تا از هم جدا نشوند.", "دست یکدیگر را می‌گیرند", "sea otter", "otter sleeping"),
            ("fact", "حلزون‌ها در هوای خشک تا سه سال می‌توانند بخوابند.", "تا سه سال", "snail macro", "snail leaf"),
            ("fact", "آکسولوتل می‌تواند اندام‌ها و حتی بخشی از مغزش را دوباره بسازد.", "دوباره بسازد", "axolotl", "axolotl pink"),
            ("fact", "به گروهی از فلامینگوها رسماً «فلامبویانس» می‌گویند.", "فلامبویانس", "flamingo", "flamingos group"),
            ("fact", "فیل‌ها به‌نظر می‌رسد برای مرده‌های خود سوگواری می‌کنند.", "سوگواری", "elephant", "elephant family"),
            ("fact", "میگوی آخوندک با سرعت یک گلوله مشت می‌زند.", "سرعت یک گلوله", "mantis shrimp", "coral reef"),
            ("fact", "تاردیگرادها خلأ فضا و پرتوهای شدید را تحمل می‌کنند.", "خلأ فضا", "tardigrade microscope", "water bear"),
            ("fact", "عسل در مقبره‌های مصر باستان پس از هزاران سال هنوز خوردنی بود.", "هزاران سال", "honey jar", "honey bee"),
            ("outro", "کدام عجیب‌تر است: نه مغز اختاپوس یا مشت گلوله‌ای میگوی آخوندک؟", "نه مغز", "forest sunrise", "wild nature"),
        ]
        title, caption, tags = "۱۳ حقیقت عجیب درباره حیوانات (تست)", "حقایقی درباره حیوانات که باورنکردنی‌اند اما واقعی‌اند.", ["#حیوانات", "#دانستنی"]
    else:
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
        title, caption, tags = "13 Animal Facts (test)", "Animal facts that sound fake but are real.", ["#animals", "#facts"]
    return {"title": title, "caption": caption, "hashtags": tags,
            "slides": [{"role": r, "text": t, "key": k, "photo": p, "photo2": p2} for r, t, k, p, p2 in rows]}
