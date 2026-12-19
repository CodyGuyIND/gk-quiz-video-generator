#!/usr/bin/env python3
"""GK Quiz — all-in-one LOCAL video builder (zero quota).

Everything runs on this machine: PIL draws the quiz card, Piper (hi_IN-pratham-medium)
reads the question + options, ffmpeg assembles the video. No Flow credits, no weekly
additional-token quota — only the optional topic image comes from Flow Nano Banana
(0 credits), and the card works fine without one.

Format per video (user-locked Dec 6, tile-photo + sequenced reveal Dec 7):
  Phase 1: Piper reads the question, then each option in turn — each option
           row + its tile photo appear in sequence with its voice line;
           timer NOT running, bar full.
  Phase 2: 8-second timer — bar drains over 8s, one tick sound per second.
  Phase 3: correct answer reveals (green row + checkmark, timer 0s) for 2s,
           with a bell-ding reveal sound.
  Phase 4: CTA end card (LIKE / FOLLOW / SUBSCRIBE) with the female voice
           speaking the CTA line.

Usage:
  python3 build-quiz-video.py questions.json [index] [--topic path/to/image.png]
  python3 build-quiz-video.py questions.json --all [--topic-dir dir/]
"""
import importlib.util, json, math, os, random, struct, subprocess, sys, wave

HERE = os.path.dirname(os.path.abspath(__file__))
PIPER = os.environ.get("PIPER_BIN", "piper")
MODEL = os.environ.get("PIPER_MODEL", "hi_IN-priyamvada-medium.onnx")
MODEL_M = os.environ.get("PIPER_MODEL_MALE", "hi_IN-pratham-medium.onnx")
LENGTH_SCALE = 1.0
# Daily variety (user order Dec 14): voice + pace rotate per 10-question block.
def pick_voice(qn):
    global MODEL, LENGTH_SCALE
    # mixed 50/50, randomised per question (user order Dec 14)
    rng = random.Random(qn * 7919)
    MODEL = MODEL_M if rng.random() < 0.5 else os.environ.get("PIPER_MODEL", "hi_IN-priyamvada-medium.onnx")
    LENGTH_SCALE = rng.choice([1.0, 0.95, 1.05])
CTA_LINES = [
    "ऐसे ही competitive GK questions हमारी playlists से पढ़ो और exam crack करो! वीडियो पसंद आया तो like, share और subscribe करो!",
    "रोज़ ऐसे ही GK सवालों के लिए हमारी playlists देखो और exam की तैयारी पक्की करो! Like, share और subscribe ज़रूर करना!",
    "SSC, Railway, Police — हर exam के GK questions हमारी playlists में मिलेंगे! वीडियो अच्छा लगा तो like, share और subscribe करो!",
]
BELL = os.environ.get("BELL_SFX", "bell-ding.mp3")
POP = os.environ.get("POP_SFX", "pop.mp3")
TICK = os.path.join(HERE, "tick.wav")
LETTER_HI = {"A": "ए", "B": "बी", "C": "सी", "D": "डी"}


# Years spoken as years (user order Dec 14): 1960 = "उन्नीस सौ साठ",
# never "एक हज़ार नौ सौ साठ". 2000s = "दो हज़ार ...".
_HI_NUM = ["", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस",
    "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस",
    "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस",
    "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस",
    "इकतालीस", "बयालीस", "तैंतालीस", "चौवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास",
    "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ",
    "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर", "सत्तर",
    "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी", "अस्सी",
    "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी", "नब्बे",
    "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे"]
import re as _re2
def speak_years(text):
    def rep(m):
        y = int(m.group())
        if y < 1100:
            return m.group()
        if y >= 2000:
            return "दो हज़ार" + (f" {_HI_NUM[y-2000]}" if y > 2000 else "")
        return f"{_HI_NUM[y//100]} सौ" + (f" {_HI_NUM[y%100]}" if y % 100 else "")
    return _re2.sub(r"\b(?:1[1-9][0-9]{2}|20[0-9]{2})\b", rep, text)

spec = importlib.util.spec_from_file_location("quiz_card", os.path.join(HERE, "build-quiz-card.py"))
qc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qc)

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def ffprobe_dur(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())

def make_tick(path, freq=1400, dur=0.07, sr=44100):
    """Synthesise one crisp clock-tick (sine burst, fast decay) — local, zero quota."""
    frames = int(sr * dur)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        data = b"".join(
            struct.pack("<h", int(0.7 * 32767 * math.sin(2 * math.pi * freq * i / sr) * math.exp(-i / sr * 60)))
            for i in range(frames))
        w.writeframes(data)

def build_cta_card(path):
    """End card: LIKE / FOLLOW / SUBSCRIBE — same blue theme as the quiz card."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1080, 1920), qc.BG_BOT)
    d = ImageDraw.Draw(img)
    # Mixed Hindi+English lines: Devanagari font has no Latin glyphs (tofu
    # boxes, caught Dec 14) — draw English with LAT_BOLD, Hindi with DEV_BOLD.
    def mixed_center(segments, y, size, fill):
        parts = [(t, qc.font(qc.LAT_BOLD if latin else qc.DEV_BOLD, size))
                 for t, latin in segments]
        total = sum(qc.text_w(d, t, f) for t, f in parts)
        x = (1080 - total) / 2
        for t, f in parts:
            d.text((x, y), t, font=f, fill=fill)
            x += qc.text_w(d, t, f)
    mixed_center([("Exam Crack ", True), ("करो!", False)], 480, 92, qc.NAVY)
    mixed_center([("Playlists ", True), ("से पढ़ो, फिर…", False)], 600, 54, qc.NAVY)
    pills = [("LIKE", qc.COLORS["A"]), ("SHARE", qc.COLORS["B"]), ("SUBSCRIBE", qc.COLORS["D"])]
    f_eng = qc.font(qc.LAT_BOLD, 64)
    f_hi = qc.font(qc.DEV_BOLD, 64)
    y = 760
    for eng, color in pills:
        qc.rr(d, [220 + 4, y + 6, 860 + 4, y + 130 + 6], 65, fill=qc.SHADOW)
        qc.rr(d, [220, y, 860, y + 130], 65, fill=color)
        hi = "करें"
        total_w = qc.text_w(d, eng, f_eng) + 20 + qc.text_w(d, hi, f_hi)
        x = (1080 - total_w) / 2
        cy = y + 65
        be = d.textbbox((0, 0), eng, font=f_eng)
        bh = d.textbbox((0, 0), hi, font=f_hi)
        d.text((x, cy - (be[1] + be[3]) / 2), eng, font=f_eng, fill=qc.WHITE)
        d.text((x + qc.text_w(d, eng, f_eng) + 20, cy - (bh[1] + bh[3]) / 2), hi, font=f_hi, fill=qc.WHITE)
        y += 180
    f_foot = qc.font(qc.LAT_BOLD, 46)
    foot = "DAILY GK DOSE"
    d.text(((1080 - qc.text_w(d, foot, f_foot)) / 2, 1820), foot, font=f_foot, fill=(100, 116, 139))
    img.save(path, quality=95)
    print("saved", path)

def make_strips(out_dir, seconds):
    from PIL import Image, ImageDraw
    os.makedirs(out_dir, exist_ok=True)
    n = int(seconds * 2)  # 2 fps
    for i in range(n):
        t = i * 0.5
        cover_w = int(320 * t / seconds)
        im = Image.new("RGBA", (320, 36), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if cover_w > 0:
            d.rectangle([320 - cover_w, 4, 320, 32], fill=(255, 255, 255, 255))
        im.save(os.path.join(out_dir, f"strip-{i:02d}.png"))
    return n

def find_tile_imgs(qn):
    """Per-option tile photos: tiles/q<qn>/{A,B,C,D}.jpg|png|webp.
    Missing letters fall back to the generic tile icons."""
    out = {}
    d = os.path.join(HERE, "tiles", f"q{qn}")
    for letter in ("A", "B", "C", "D"):
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            p = os.path.join(d, letter + ext)
            if os.path.exists(p):
                out[letter] = p
                break
    return out

def build_one(item, topic_img=None, tag=""):
    qn = item.get("q_no", 1)
    pick_voice(qn)
    total = item.get("total", 10)
    question = item["question"]
    options = [(k, v) for k, v in item["options"]]
    correct = item.get("correct", "A")
    work = os.path.join(HERE, f"q{qn}{tag}")
    os.makedirs(work, exist_ok=True)

    tile_imgs = find_tile_imgs(qn)

    # --- cards: one per reveal step (0..4 options shown) + full reveal card ---
    cards = []
    split_cards = {}
    for k in range(5):
        ck = os.path.join(work, f"card{k}.jpg")
        qc.build(question, options, qn, total, 8, ck, topic_img=topic_img,
                 tile_imgs=tile_imgs, show_upto=k)
        cards.append(ck)
        if k >= 1:
            # split layout (Dec 11): question left half, option photo right half
            sk = os.path.join(work, f"split{k}.jpg")
            qc.build(question, options, qn, total, 8, sk, topic_img=topic_img,
                     tile_imgs=tile_imgs, show_upto=k, question_split=True)
            split_cards[k] = sk
    card = cards[4]
    reveal = os.path.join(work, "reveal.jpg")
    qc.build(question, options, qn, total, 8, reveal, reveal=True, correct=correct,
             topic_img=topic_img, tile_imgs=tile_imgs)

    # --- Piper TTS, split per part so each option + its tile photo appear with its voice line ---
    def synth(text, name):
        txt = os.path.join(work, name + ".txt")
        wav = os.path.join(work, name + ".wav")
        with open(txt, "w", encoding="utf-8") as fh:
            fh.write(speak_years(text))
        subprocess.run(f"{PIPER} --model {MODEL} --length-scale {LENGTH_SCALE} --output_file {wav} < {txt}",
                       shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return wav

    part_texts = [question] + [f"विकल्प {LETTER_HI.get(k, k)}: {v}।" for k, v in options]
    part_wavs = [synth(t, f"tts-p{i}") for i, t in enumerate(part_texts)]
    part_durs = [ffprobe_dur(w) for w in part_wavs]
    voice_dur = sum(part_durs)

    strips = os.path.join(work, "strips8")
    make_strips(strips, 8)

    seg1 = os.path.join(work, "seg1.mp4")
    seg2 = os.path.join(work, "seg2.mp4")
    seg3 = os.path.join(work, "seg3.mp4")
    final = os.path.join(HERE, f"daily-gk-dose-q{qn}{tag}.mp4")

    # --- seg1: options + tile photos appear one by one, in sync with the voice ---
    part_files = []
    for i in range(5):
        dur_i = part_durs[i] + (0.5 if i == 0 else 0) + (0.5 if i == 4 else 0)
        delay = 500 if i == 0 else 0
        pf = os.path.join(work, f"seg1-p{i}.mp4")
        # Big option image (user order Dec 11, 50/50 layout): small top tiles
        # stay fixed; the current option's photo sits in the RIGHT half of the
        # question area (x 560-1020, y 450-760) while the question text takes
        # the LEFT half — it never overlaps the option rows below.
        big = tile_imgs.get(options[i - 1][0]) if i >= 1 else None
        if big and i == 4:
            # Last option: split layout, then as its image fades out the
            # question expands back to the FULL question area (0.5s tail on
            # the full card) before the timer segment starts.
            dur_a = dur_i - 0.5
            fade_out_st = max(0.3, dur_a - 0.45)
            pa = os.path.join(work, "seg1-p4a.mp4")
            pb = os.path.join(work, "seg1-p4b.mp4")
            run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{dur_a:.2f}",
                 "-i", split_cards[i], "-i", part_wavs[i], "-loop", "1", "-t", f"{dur_a:.2f}", "-i", big,
                 "-i", POP,
                 "-filter_complex",
                 f"[2:v]scale=460:310:force_original_aspect_ratio=increase,crop=460:310,format=rgba,"
                 f"fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st={fade_out_st:.2f}:d=0.45:alpha=1[big];"
                 f"[0:v][big]overlay=560:450,format=yuv420p[v];"
                 f"[1:a]atrim=0:{dur_a:.2f},asetpts=PTS-STARTPTS,apad=whole_dur={dur_a:.2f}[voice];"
                 f"[3:a]atrim=0:0.45,asetpts=PTS-STARTPTS,volume=0.55,apad=whole_dur={dur_a:.2f}[pop];"
                 f"[voice][pop]amix=inputs=2:normalize=0,atrim=0:{dur_a:.2f}[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{dur_a:.2f}",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pa])
            run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", "0.5",
                 "-i", cards[i], "-f", "lavfi", "-t", "0.5", "-i", "anullsrc=r=44100:cl=stereo",
                 "-filter_complex", "[0:v]format=yuv420p[v];[1:a]apad=whole_dur=0.5[a]",
                 "-map", "[v]", "-map", "[a]", "-t", "0.5",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pb])
            run(["ffmpeg", "-y", "-v", "error", "-i", pa, "-i", pb,
                 "-filter_complex", "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{dur_i:.2f}",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pf])
        elif big:
            fade_out_st = max(0.3, dur_i - 0.45)
            run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{dur_i:.2f}",
                 "-i", split_cards[i], "-i", part_wavs[i], "-loop", "1", "-t", f"{dur_i:.2f}", "-i", big,
                 "-i", POP,
                 "-filter_complex",
                 f"[2:v]scale=460:310:force_original_aspect_ratio=increase,crop=460:310,format=rgba,"
                 f"fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st={fade_out_st:.2f}:d=0.45:alpha=1[big];"
                 f"[0:v][big]overlay=560:450,format=yuv420p[v];"
                 f"[1:a]adelay={delay}|{delay},apad=whole_dur={dur_i:.2f}[voice];"
                 f"[3:a]atrim=0:0.45,asetpts=PTS-STARTPTS,volume=0.55,apad=whole_dur={dur_i:.2f}[pop];"
                 f"[voice][pop]amix=inputs=2:normalize=0,atrim=0:{dur_i:.2f}[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{dur_i:.2f}",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pf])
        else:
            if i >= 1:  # option row appears -> pop SFX at the same moment
                run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{dur_i:.2f}",
                     "-i", cards[i], "-i", part_wavs[i], "-i", POP, "-filter_complex",
                     f"[0:v]format=yuv420p[v];"
                     f"[1:a]adelay={delay}|{delay},apad=whole_dur={dur_i:.2f}[voice];"
                     f"[2:a]atrim=0:0.45,asetpts=PTS-STARTPTS,volume=0.55,apad=whole_dur={dur_i:.2f}[pop];"
                     f"[voice][pop]amix=inputs=2:normalize=0,atrim=0:{dur_i:.2f}[a]",
                     "-map", "[v]", "-map", "[a]", "-t", f"{dur_i:.2f}",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pf])
            else:
                run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{dur_i:.2f}",
                     "-i", cards[i], "-i", part_wavs[i], "-filter_complex",
                     f"[0:v]format=yuv420p[v];[1:a]adelay={delay}|{delay},apad=whole_dur={dur_i:.2f}[a]",
                     "-map", "[v]", "-map", "[a]", "-t", f"{dur_i:.2f}",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", pf])
        part_files.append(pf)
    _inputs = []
    for pf in part_files:
        _inputs += ["-i", pf]
    _fc = "".join(f"[{i}:v][{i}:a]" for i in range(5)) + "concat=n=5:v=1:a=1[v][a]"
    run(["ffmpeg", "-y", "-v", "error"] + _inputs +
        ["-filter_complex", _fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", seg1])
    # --- seg2: 8s timer, draining bar + one tick per second (synthesised locally) ---
    if not os.path.exists(TICK):
        make_tick(TICK)
    tick_branches = ";".join(f"[2:a]adelay={i * 1000}|{i * 1000}[t{i}]" for i in range(8))
    tick_mix = "".join(f"[t{i}]" for i in range(8)) + "amix=inputs=8:normalize=0,volume=0.9,apad=whole_dur=8[a]"
    run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", "8",
         "-i", card, "-framerate", "2", "-i", os.path.join(strips, "strip-%02d.png"),
         "-i", TICK,
         "-filter_complex", f"[0:v][1:v]overlay=300:1502,format=yuv420p[v];{tick_branches};{tick_mix}",
         "-map", "[v]", "-map", "[a]", "-t", "8",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", seg2])
    # --- seg3: reveal + bell + spoken correct answer (user order Dec 14) ---
    ans_tts = os.path.join(work, "ans-tts.wav")
    with open(os.path.join(work, "ans-tts.txt"), "w", encoding="utf-8") as fh:
        fh.write(speak_years(f"सही उत्तर है, Option {LETTER_HI[correct]}, {dict(options)[correct]}।"))
    subprocess.run(f"{PIPER} --model {MODEL} --length-scale {LENGTH_SCALE} --output_file {ans_tts} < {work}/ans-tts.txt",
                   shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    seg3_dur = max(2.0, 0.7 + ffprobe_dur(ans_tts) + 0.6)
    run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{seg3_dur:.2f}",
         "-i", reveal, "-i", BELL, "-i", ans_tts,
         "-filter_complex",
         f"[1:a]atrim=0:1.2,volume=0.7[b];[2:a]adelay=700|700[v];"
         f"[b][v]amix=inputs=2:normalize=0,apad=whole_dur={seg3_dur:.2f},atrim=0:{seg3_dur:.2f}[a]",
         "-map", "0:v", "-map", "[a]", "-t", f"{seg3_dur:.2f}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", seg3])
    # --- seg4: CTA end card (LIKE / FOLLOW / SUBSCRIBE), female voice ---
    cta_card = os.path.join(work, "cta.jpg")
    build_cta_card(cta_card)
    cta_tts = os.path.join(work, "cta-tts.wav")
    with open(os.path.join(work, "cta-tts.txt"), "w", encoding="utf-8") as fh:
        fh.write(CTA_LINES[((qn - 1) // 10) % len(CTA_LINES)])
    subprocess.run(f"{PIPER} --model {MODEL} --length-scale {LENGTH_SCALE} --output_file {cta_tts} < {work}/cta-tts.txt",
                   shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cta_dur = ffprobe_dur(cta_tts)
    seg4_dur = 0.3 + cta_dur + 0.5
    seg4 = os.path.join(work, "seg4.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1", "-t", f"{seg4_dur:.2f}",
         "-i", cta_card, "-i", cta_tts, "-filter_complex",
         f"[0:v]format=yuv420p[v];[1:a]adelay=300|300,apad=whole_dur={seg4_dur:.2f}[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{seg4_dur:.2f}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", seg4])
    run(["ffmpeg", "-y", "-v", "error", "-i", seg1, "-i", seg2, "-i", seg3, "-i", seg4,
         "-filter_complex", "[0:v][0:a][1:v][1:a][2:v][2:a][3:v][3:a]concat=n=4:v=1:a=1[v][a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", final])
    dur = ffprobe_dur(final)
    print(f"Q{qn}: {final}  {dur:.2f}s  (voice {voice_dur:.2f}s + 8s timer + 2s reveal + CTA {cta_dur:.2f}s)")
    return final

if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        data = json.load(fh)
    args = sys.argv[2:]
    topic = None
    if "--topic" in args:
        topic = args[args.index("--topic") + 1]
    if "--all" in args:
        for item in data:
            build_one(item, topic_img=topic)
    else:
        idx = int(args[0]) if args and args[0].isdigit() else 0
        build_one(data[idx], topic_img=topic)
