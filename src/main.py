import argparse, json, os, random, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import config as C
import tts, audio, photos, slides as S, render, script_gen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="fake script + fake narration (no Gemini calls) - for testing")
    ap.add_argument("--no-upload", action="store_true", help="make the video but do not send it to TikTok")
    ap.add_argument("--topic", help="force an angle instead of letting Gemini choose")
    ap.add_argument("--theme", type=int, help="force theme index (0 = animals, 1 = ancient places)")
    args = ap.parse_args()

    hist_path = os.path.join(ROOT, "data/history.json")
    history = json.load(open(hist_path))
    items = history.setdefault("items", [])
    rng = random.Random(time.time())
    theme = C.NICHE or C.THEMES[(args.theme if args.theme is not None else len(items)) % len(C.THEMES)]
    print(f"[theme] {theme}")

    # 1) script
    script = script_gen.fake_script() if args.dry_run else script_gen.generate_script([i["title"] for i in items], theme, args.topic)
    sl = script["slides"]
    clean = [S.clean_text(s["text"]) for s in sl]
    print(f"[script] {script['title']}  ({len(sl)} slides, {sum(len(t.split()) for t in clean)} words)")
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    json.dump(script, open(os.path.join(ROOT, "output", f"script_{stamp}.json"), "w"), indent=2, ensure_ascii=False)
    work = os.path.join(ROOT, "output/work")
    os.makedirs(work, exist_ok=True)

    # 2) optional narration
    clips = tts.narrate(clean, work, dry_run=args.dry_run) if C.NARRATE else None
    durs = S.plan_durations(sl, [d for _, d in clips] if clips else None)
    starts = [sum(durs[:i]) for i in range(len(durs))]
    total = sum(durs)
    print(f"[timeline] {len(sl)} slides, {total:.1f}s")

    # 3) photos: 1-2 per slide (a second picture in the middle of the slide keeps the rhythm fast)
    used, stats, slide_photos = set(), [], []
    local = photos.local_images(ROOT)
    rng.shuffle(local)
    photo_dir = os.path.join(work, "photos")
    os.makedirs(photo_dir, exist_ok=True)
    li = 0
    for i, s in enumerate(sl):
        queries = [s.get("photo", "nature")]
        if C.PHOTOS_PER_SLIDE > 1:
            queries.append(s.get("photo2") or s.get("photo", "nature"))
        plist = []
        for q in queries:
            p, tot = photos.find_photo(q, photo_dir, used, rng)
            how = "pexels" if p else ("local" if local else "dark")
            if not p and local:
                p = local[li % len(local)]; li += 1
            stats.append({"slide": i, "query": q, "source": how, "pexels_total_results": tot})
            print(f"[photos] {i:02d} '{q}' -> {how}" + (f" ({tot} results)" if tot is not None else ""))
            plist.append(p)
        slide_photos.append(plist)
    json.dump({"theme": theme, "photos": stats}, open(os.path.join(ROOT, "output", f"photo_stats_{stamp}.json"), "w"), indent=1)

    # 4) background + text + progress bar + channel name
    bg = S.build_background(slide_photos, starts, durs, os.path.join(work, "seg"), os.path.join(work, "bg.mp4"), rng)
    events = S.frame_events(sl, starts, durs, total, ROOT)
    silent_video = os.path.join(work, "silent.mp4")
    frames = render.composite(bg, events, silent_video, S.watermark(ROOT))
    print(f"[render] {frames} frames")

    # 5) audio (silence or narration) + mux
    mix_wav = os.path.join(work, "mix.wav")
    if clips:
        audio.narration([(wav, starts[i] + 0.3) for i, (wav, _) in enumerate(clips)], total, mix_wav)
    else:
        audio.silent(total, mix_wav)
    out = os.path.join(ROOT, "output", f"video_{stamp}.mp4")
    subprocess.run(["ffmpeg", "-y", "-i", silent_video, "-i", mix_wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", out], check=True, stderr=subprocess.DEVNULL)
    print("done ->", out)

    # 6) caption (copy/paste it in draft mode) + upload
    tags, seen = [], set()
    for t in [*script.get("hashtags", []), *C.HASHTAGS_EXTRA.split()]:
        if t.lower() not in seen:
            seen.add(t.lower()); tags.append(t)
    desc = script.get("caption", script["title"]).strip()
    if any(x["source"] == "pexels" for x in stats):          # Pexels API terms: credit Pexels where the photos are shown
        desc += " Photos: Pexels (pexels.com)"
    hashtags = " ".join(tags)
    caption = f"{desc} {hashtags}".strip()
    open(os.path.join(ROOT, "output", f"caption_{stamp}.txt"), "w", encoding="utf-8").write(f"{desc}\n\n{hashtags}\n")
    print("[caption]", caption)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        open(summary, "a", encoding="utf-8").write(f"### {script['title']}\n\nCaption to paste in TikTok:\n\n```\n{desc}\n\n{hashtags}\n```\n")
    import telegram
    telegram.send(script["title"], desc, hashtags, out, C.TELEGRAM_SEND_VIDEO)
    skip = args.no_upload or os.environ.get("REVIEW_FIRST") == "1" or not os.environ.get("TIKTOK_REFRESH_TOKEN")
    if skip:
        print("[tiktok] upload skipped (--no-upload / REVIEW_FIRST=1 / no TIKTOK_REFRESH_TOKEN)")
    else:
        import tiktok
        try:
            tiktok.upload_video(out, caption, privacy=C.TIKTOK_PRIVACY, ai_generated=C.AI_LABEL, mode=C.TIKTOK_MODE)
        except Exception as e:
            print(f"[tiktok] UPLOAD FAILED: {e}")
            sys.exit(1)           # video + script stay in Artifacts

    if not args.dry_run:
        items.append({"title": script["title"], "theme": theme, "date": time.strftime("%Y-%m-%d")})
        json.dump(history, open(hist_path, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
