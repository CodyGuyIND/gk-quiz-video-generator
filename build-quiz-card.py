#!/usr/bin/env python3
"""GK Quiz — quiz card template (1080x1920 Shorts).

Fixes the reference image's defect: the question text was printed TWICE,
overlapping itself. Here the question is drawn ONCE, measured and wrapped
to fit its card — never duplicated.

Usage: edit QUESTION / OPTIONS / Q_NO / TOTAL below, or pass a JSON file:
    python3 build-quiz-card.py [questions.json] [index]
"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

DEV_BOLD = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
DEV_REG  = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
LAT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

NAVY   = (26, 42, 74)
BG_TOP = (217, 235, 255)
BG_BOT = (186, 214, 255)
WHITE  = (255, 255, 255)
SHADOW = (120, 150, 200)
COLORS = {"A": (59, 130, 246), "B": (34, 197, 94), "C": (250, 204, 21), "D": (239, 68, 68)}
YELLOW = (255, 210, 31)

# Daily variety (user order Dec 14): theme rotates per 10-question block
# (= one day of uploads) so the channel never looks like one fixed template.
THEMES = [
    ((217,235,255),(186,214,255),(26,42,74),(120,150,200),[(59,130,246),(34,197,94),(250,204,21),(239,68,68)]),   # blue
    ((255,237,213),(254,215,170),(124,45,18),(217,160,110),[(249,115,22),(236,72,153),(34,197,94),(59,130,246)]), # orange
    ((220,252,231),(187,247,208),(20,83,45),(110,190,140),[(22,163,74),(245,158,11),(59,130,246),(239,68,68)]),  # green
    ((243,232,255),(233,213,255),(76,29,149),(170,140,220),[(147,51,234),(236,72,153),(245,158,11),(34,197,94)]),# purple
    ((255,228,230),(254,205,211),(136,19,55),(220,140,160),[(225,29,72),(249,115,22),(147,51,234),(59,130,246)]),# rose
    ((207,250,254),(165,243,252),(21,94,117),(110,190,205),[(8,145,178),(34,197,94),(245,158,11),(225,29,72)]),  # teal
    ((254,249,195),(253,224,171),(113,63,18),(210,180,110),[(217,119,6),(22,163,74),(225,29,72),(147,51,234)]),  # amber
]
def apply_theme(q_no):
    global BG_TOP, BG_BOT, NAVY, SHADOW, COLORS
    t = THEMES[((q_no - 1) // 10) % len(THEMES)]
    BG_TOP, BG_BOT, NAVY, SHADOW = t[0], t[1], t[2], t[3]
    COLORS = dict(zip("ABCD", t[4]))

# ---- default question (Q1) ----
QUESTION = "पौधों के अध्ययन से संबंधित विज्ञान की शाखा कौन सी है?"
OPTIONS  = [("A", "वनस्पति विज्ञान"), ("B", "जीव विज्ञान"), ("C", "इतिहास"), ("D", "अर्थशास्त्र")]
Q_NO, TOTAL = 1, 10
TIMER_SEC = 8

def font(path, size):
    return ImageFont.truetype(path, size)

def rr(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)

def text_w(d, s, f):
    b = d.textbbox((0, 0), s, font=f)
    return b[2] - b[0]

def wrap(d, s, f, max_w):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(d, t, f) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def draw_centered_lines(d, lines, f, cx, y, color, lh=None):
    if lh is None:
        lh = int(f.size * 1.35)
    for ln in lines:
        w = text_w(d, ln, f)
        d.text((cx - w / 2, y), ln, font=f, fill=color)
        y += lh
    return y

# Mixed Hindi+English text (Dec 14 fix): NotoSansDevanagari has NO Latin
# glyphs, so English words/abbreviations (RBI, CPU, H2O, Vitamin B12...)
# rendered as tofu boxes. Draw Latin runs with LAT_BOLD, the rest DEV_BOLD.
import re as _re
_LATIN_RUN = _re.compile(r"[A-Za-z0-9×^/._+\-]+")
def _segments(s):
    out, pos = [], 0
    for m in _LATIN_RUN.finditer(s):
        if m.start() > pos:
            out.append((s[pos:m.start()], False))
        out.append((m.group(), True))
        pos = m.end()
    if pos < len(s):
        out.append((s[pos:], False))
    return out

def mixed_w(d, s, size):
    return sum(text_w(d, t, font(LAT_BOLD if lat else DEV_BOLD, size))
               for t, lat in _segments(s))

def draw_mixed(d, x, y, s, size, color):
    for t, lat in _segments(s):
        f = font(LAT_BOLD if lat else DEV_BOLD, size)
        d.text((x, y), t, font=f, fill=color)
        x += text_w(d, t, f)
    return x

def wrap_mixed(d, s, size, max_w):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if mixed_w(d, t, size) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def draw_centered_mixed(d, lines, size, cx, y, color, lh=None):
    if lh is None:
        lh = int(size * 1.35)
    for ln in lines:
        draw_mixed(d, cx - mixed_w(d, ln, size) / 2, y, ln, size, color)
        y += lh
    return y

def star(d, cx, cy, r, color):
    pts = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.38
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    d.polygon(pts, fill=color)

def paste_tile_photo(img, x0, y0, tile_w, tile_h, path):
    """Paste an option photo into a tile body (below the letter header band).

    Center-crops to the body aspect (tile_w x tile_h-74), rounds only the
    bottom corners (the header band covers the top).
    """
    photo = Image.open(path).convert("RGB")
    bw, bh = tile_w, tile_h - 74
    tw_, th_ = photo.size
    target = bw / bh
    if tw_ / th_ > target:  # too wide -> crop sides
        nw = int(th_ * target)
        x = (tw_ - nw) // 2
        photo = photo.crop((x, 0, x + nw, th_))
    else:  # too tall -> crop top/bottom
        nh = int(tw_ / target)
        y = (th_ - nh) // 2
        photo = photo.crop((0, y, tw_, y + nh))
    photo = photo.resize((bw, bh), Image.LANCZOS)
    mask = Image.new("L", (bw, bh), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, bw, bh], radius=26, fill=255)
    md.rectangle([0, 0, bw, 26], fill=255)  # square top corners
    img.paste(photo, (x0, y0 + 74), mask)

def build(question, options, q_no, total, timer_sec, out_path, reveal=False, correct="A", topic_img=None, tile_imgs=None, show_upto=None, question_split=False):
    apply_theme(q_no)
    """question_split=True (Dec 11, user order): question card takes only the
    LEFT half of the question area (x 60-540) so the current option's photo
    can sit in the RIGHT half (x 560-1020) — question and image 50/50, the
    big image never overlaps the option rows below."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    # vertical gradient background
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3)))
    # decorations: soft stars + dots
    for (x, y, r) in [(70, 240, 12), (1010, 300, 10), (960, 90, 9), (120, 80, 8),
                      (60, 1500, 10), (1020, 1620, 12), (90, 1760, 9), (990, 1860, 9),
                      (520, 60, 7), (40, 900, 8), (1040, 900, 8)]:
        star(d, x, y, r, (255, 255, 255))
    for (x, y, r) in [(180, 180, 5), (880, 160, 5), (150, 1450, 5), (930, 1420, 5), (500, 1870, 5)]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 210, 31))

    # ---- title ----
    f_title = font(LAT_BOLD, 78)
    tw = text_w(d, "GK Challenge", f_title)
    d.text(((W - tw) / 2, 64), "GK Challenge", font=f_title, fill=NAVY)

    # ---- top: topic image (Flow) replaces the category tiles when given ----
    if topic_img:
        top = Image.open(topic_img).convert("RGB")
        tw_, th_ = top.size
        target = 960 / 360
        if tw_ / th_ > target:  # too wide -> crop sides
            nw = int(th_ * target)
            x0 = (tw_ - nw) // 2
            top = top.crop((x0, 0, x0 + nw, th_))
        else:  # too tall -> crop top/bottom
            nh = int(tw_ / target)
            y0 = (th_ - nh) // 2
            top = top.crop((0, y0, tw_, y0 + nh))
        top = top.resize((960, 360), Image.LANCZOS)
        mask = Image.new("L", (960, 360), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 960, 360], radius=30, fill=255)
        img.paste(top, (60, 160), mask)
        qy0, qy1, oy_start = 550, 860, 880
    else:
        # ---- category tiles ----
        tile_w, tile_h, gap, y0 = 225, 215, 20, 190
        for i, (letter, color) in enumerate(COLORS.items()):
            x0 = 60 + i * (tile_w + gap)
            x1, y1 = x0 + tile_w, y0 + tile_h
            # shadow + body
            rr(d, [x0 + 4, y0 + 6, x1 + 4, y1 + 6], 26, fill=SHADOW)
            rr(d, [x0, y0, x1, y1], 26, fill=WHITE)
            # header band
            d.rounded_rectangle([x0, y0, x1, y0 + 74], radius=26, fill=color)
            d.rectangle([x0, y0 + 48, x1, y0 + 74], fill=color)
            f_let = font(LAT_BOLD, 52)
            lw = text_w(d, letter, f_let)
            d.text((x0 + (tile_w - lw) / 2, y0 + 8), letter, font=f_let, fill=WHITE)
            # tile body: option photo when revealed, else generic icon;
            # hidden (blank body) until this option's turn in the sequence
            if show_upto is not None and i >= show_upto:
                pass  # photo not appeared yet
            elif tile_imgs and letter in tile_imgs:
                paste_tile_photo(img, x0, y0, tile_w, tile_h, tile_imgs[letter])
            else:
                # simple icon in the tile body
                cx, cy = x0 + tile_w / 2, y0 + 145
                if letter == "A":  # sprout
                    d.line([cx, cy + 42, cx, cy - 8], fill=(34, 197, 94), width=6)
                    d.ellipse([cx - 52, cy - 34, cx - 6, cy + 2], fill=(34, 197, 94))
                    d.ellipse([cx + 6, cy - 34, cx + 52, cy + 2], fill=(74, 222, 128))
                    d.ellipse([cx - 46, cy + 18, cx + 46, cy + 44], fill=(139, 94, 60))
                elif letter == "B":  # atom
                    d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(59, 130, 246))
                    d.ellipse([cx - 52, cy - 22, cx + 52, cy + 22], outline=(37, 99, 235), width=4)
                    d.ellipse([cx - 22, cy - 52, cx + 22, cy + 52], outline=(37, 99, 235), width=4)
                elif letter == "C":  # monument + globe
                    d.polygon([(cx - 26, cy - 44), (cx + 26, cy - 44), (cx, cy - 62)], fill=(120, 84, 40))
                    d.rectangle([cx - 22, cy - 44, cx + 22, cy + 40], fill=(180, 140, 60))
                    d.ellipse([cx + 14, cy + 6, cx + 52, cy + 44], fill=(59, 130, 246))
                else:  # calculator + coins
                    rr(d, [cx - 42, cy - 48, cx + 42, cy + 40], 12, fill=(51, 65, 85))
                    d.rectangle([cx - 30, cy - 36, cx + 30, cy - 8], fill=(147, 197, 253))
                    for gy in (-2, 16):
                        for gx in (-30, -8, 14):
                            d.rectangle([cx + gx, cy + gy, cx + gx + 16, cy + gy + 12], fill=(203, 213, 225))
        qy0, qy1, oy_start = 450, 760, 800

    # ---- question card (drawn ONCE — the fix) ----
    if question_split:
        qx0, qx1 = 60, 540
        qcx = (qx0 + qx1) / 2
    else:
        qx0, qx1 = 60, 1020
        qcx = W / 2
    rr(d, [qx0 + 4, qy0 + 6, qx1 + 4, qy1 + 6], 30, fill=SHADOW)
    rr(d, [qx0, qy0, qx1, qy1], 30, fill=WHITE)
    if question_split:
        # shrink the font until the question fits in the half-width card
        for _sz in (48, 44, 40):
            lines = wrap_mixed(d, question, _sz, qx1 - qx0 - 60)
            if len(lines) <= 4:
                break
        lh = int(_sz * 1.35)
    else:
        _sz = 56
        lines = wrap_mixed(d, question, _sz, qx1 - qx0 - 90)
        lh = 76
    total_h = len(lines) * lh
    y = qy0 + (qy1 - qy0 - total_h) / 2
    draw_centered_mixed(d, lines, _sz, qcx, y, NAVY, lh)

    # ---- options ----
    f_opt = font(DEV_BOLD, 50)
    oy = oy_start
    for _oi, (letter, text) in enumerate(options):
        if show_upto is not None and _oi >= show_upto:
            oy += 152
            continue
        color = COLORS[letter]
        if reveal and letter == correct:
            # correct answer: green row, white text, checkmark
            rr(d, [60 + 3, oy + 5, 1020 + 3, oy + 135], 34, fill=SHADOW)
            rr(d, [60, oy, 1020, oy + 130], 34, fill=(34, 197, 94))
            ccx, ccy = 60 + 66, oy + 65
            d.ellipse([ccx - 42, ccy - 42, ccx + 42, ccy + 42], fill=WHITE)
            f_l = font(LAT_BOLD, 52)
            lw = text_w(d, letter, f_l)
            d.text((ccx - lw / 2, ccy - 34), letter, font=f_l, fill=(34, 197, 94))
            draw_mixed(d, 195, oy + 36, text, 50, WHITE)
            # checkmark at right end
            ckx, cky = 1020 - 66, oy + 65
            d.ellipse([ckx - 36, cky - 36, ckx + 36, cky + 36], fill=WHITE)
            d.line([ckx - 18, cky, ckx - 4, cky + 14], fill=(34, 197, 94), width=8)
            d.line([ckx - 4, cky + 14, ckx + 20, cky - 16], fill=(34, 197, 94), width=8)
        else:
            row_fill = WHITE
            row_text = NAVY
            if reveal:
                row_fill = (235, 242, 252)  # dim the wrong options
                row_text = (120, 135, 160)
            rr(d, [60 + 3, oy + 5, 1020 + 3, oy + 135], 34, fill=SHADOW)
            rr(d, [60, oy, 1020, oy + 130], 34, fill=row_fill)
            ccx, ccy = 60 + 66, oy + 65
            d.ellipse([ccx - 42, ccy - 42, ccx + 42, ccy + 42], fill=color)
            f_l = font(LAT_BOLD, 52)
            lw = text_w(d, letter, f_l)
            d.text((ccx - lw / 2, ccy - 34), letter, font=f_l, fill=WHITE)
            draw_mixed(d, 195, oy + 36, text, 50, row_text)
        oy += 152

    # ---- bottom: 15-sec timer + question counter ----
    ty = 1480
    # stopwatch icon
    scx, scy = 110, ty + 40
    d.ellipse([scx - 42, scy - 42, scx + 42, scy + 42], outline=NAVY, width=7)
    d.line([scx, scy - 42, scx, scy - 54], fill=NAVY, width=7)
    d.line([scx, scy, scx, scy - 24], fill=NAVY, width=6)
    d.line([scx, scy, scx + 18, scy + 12], fill=NAVY, width=6)
    f_t = font(LAT_BOLD, 56)
    d.text((170, ty + 8), f"{0 if reveal else timer_sec}s", font=f_t, fill=NAVY)
    # draining bar (full at template time; drains over 15s in the video; empty on reveal)
    bx0, bx1, by = 300, 620, ty + 22
    rr(d, [bx0, by, bx1, by + 36], 18, fill=(255, 255, 255))
    rr(d, [bx0, by, bx1, by + 36], 18, outline=(150, 180, 220), width=3)
    if not reveal:
        rr(d, [bx0 + 4, by + 4, bx1 - 4, by + 32], 14, fill=YELLOW)
    # question counter
    f_c = font(LAT_BOLD, 54)
    cnt = f"{q_no}/{total}"
    cw = text_w(d, cnt, f_c)
    d.text((880 - cw, ty + 10), cnt, font=f_c, fill=NAVY)

    # ---- footer ----
    f_f = font(LAT_BOLD, 34)
    ft = "DAILY GK DOSE"
    fw = text_w(d, ft, f_f)
    d.text(((W - fw) / 2, 1820), ft, font=f_f, fill=(90, 110, 150))

    img.save(out_path, quality=92)
    print("saved", out_path, "question lines:", len(lines))

if __name__ == "__main__":
    q, opts, qn, tot = QUESTION, OPTIONS, Q_NO, TOTAL
    args = sys.argv[1:]
    reveal = "--reveal" in args
    correct = "A"
    if "--reveal" in args:
        i = args.index("--reveal")
        if i + 1 < len(args):
            correct = args[i + 1]
    json_arg = next((a for a in args if a.endswith(".json")), None)
    topic = None
    if "--topic" in args:
        i = args.index("--topic")
        if i + 1 < len(args):
            topic = args[i + 1]
    tile_imgs = None
    if "--tiles" in args:
        i = args.index("--tiles")
        if i + 1 < len(args):
            tile_imgs = {}
            for _L in ("A", "B", "C", "D"):
                for _ext in (".jpg", ".jpeg", ".png", ".webp"):
                    _p = os.path.join(args[i + 1], _L + _ext)
                    if os.path.exists(_p):
                        tile_imgs[_L] = _p
                        break
    show_upto = None
    if "--show-upto" in args:
        i = args.index("--show-upto")
        if i + 1 < len(args):
            show_upto = int(args[i + 1])
    if json_arg:
        with open(json_arg, encoding="utf-8") as fh:
            data = json.load(fh)
        idx = int(args[args.index(json_arg) + 1]) if len(args) > args.index(json_arg) + 1 and args[args.index(json_arg) + 1].isdigit() else 0
        item = data[idx]
        q = item["question"]
        opts = [(k, v) for k, v in item["options"]]
        qn, tot = item.get("q_no", idx + 1), item.get("total", len(data))
    out = os.path.join(OUT_DIR, f"quiz-card-q{qn}.jpg")
    build(q, opts, qn, tot, TIMER_SEC, out, topic_img=topic, tile_imgs=tile_imgs, show_upto=show_upto)
    if reveal:
        out_r = os.path.join(OUT_DIR, f"quiz-card-q{qn}-reveal.jpg")
        build(q, opts, qn, tot, TIMER_SEC, out_r, reveal=True, correct=correct, topic_img=topic, tile_imgs=tile_imgs)
