#!/usr/bin/env python3
"""Turn stats.json into an animated vertical video and a share card."""
import argparse, calendar, json, math, random, re, subprocess, sys
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 60
S = 2  # draw at twice the size, then scale down for smooth edges
ASSETS = Path(__file__).resolve().parent.parent / "assets"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
INK, BLACK = (255, 250, 240), (18, 12, 30)
LIME, PINK, ORANGE, BLUE, VIOLET, YELLOW = (200, 255, 80), (255, 92, 170), (255, 118, 60), (90, 180, 255), (150, 110, 255), (255, 214, 70)

def pretty(model):
    m = re.match(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)", model)
    if not m:
        return model
    name, major, minor = m.groups()
    return f"{name.title()} {major}" + (f".{minor}" if minor else "")

WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()

def records(s):
    """Highlights worth a line each. Anything that is zero is left out."""
    days = {date.fromisoformat(k): v for k, v in s.get("days", {}).items() if v}
    out = []
    if days:
        best = max(days, key=days.get)
        by_weekday = Counter()
        for d, v in days.items():
            by_weekday[d.weekday()] += v
        weekend = round(100 * (by_weekday[5] + by_weekday[6]) / sum(days.values()))
        out.append((f"{MONTHS[best.month - 1]} {best.day}", f"biggest day, {days[best]} contributions"))
        out.append((WEEKDAYS[by_weekday.most_common(1)[0][0]] + "s", "your favorite day to ship"))
        if weekend:
            out.append((f"{weekend}%", "of your work landed on weekends"))
    t = s.get("totals", {})
    for key, label in (("prs_opened", "pull requests opened"), ("reviews", "code reviews given"), ("issues", "issues opened")):
        if t.get(key):
            out.append((str(t[key]), label))
    return out

def summarize(s):
    prs = [m["prs"] for m in s["months"]]
    commits = [m["commits"] for m in s["months"]]
    unit, series = ("PRs merged", prs) if sum(prs) >= 12 else ("commits", commits)
    eras = []
    for i, m in enumerate(s["models"]):
        if not sum(m["tokens"].values()):
            continue
        top = pretty(max(m["tokens"], key=m["tokens"].get))
        if eras and eras[-1]["model"] == top and eras[-1]["end"] == i - 1:
            eras[-1]["end"] = i
            eras[-1]["approx"] |= m["approximate"]
        else:
            eras.append({"model": top, "start": i, "end": i, "approx": m["approximate"]})
    active = [m["languages"] for m in s["months"] if m["languages"]]
    shift = (max(active[0], key=active[0].get), max(active[-1], key=active[-1].get)) if active else None
    total_langs = Counter()
    for l in active:
        total_langs.update(l)
    claude = s.get("claude_commits")
    total = sum(series)
    peak = series.index(max(series))
    new = len(s.get("created", []))
    if new >= 10:
        builder = ("The Serial Starter", f"{new} new repos")
    elif s["streak"] >= 30:
        builder = ("The Streak Keeper", f"{s['streak']} days in a row")
    elif total and series[peak] / total >= 0.3:
        builder = ("The Sprinter", f"{series[peak]} {unit} in {MONTHS[peak]} alone")
    elif len(total_langs) >= 4:
        builder = ("The Polyglot", f"{len(total_langs)} languages")
    else:
        builder = ("The Steady Shipper", f"{sum(1 for x in series if x)} active months")
    return dict(records=records(s), unit=unit, series=series, total=total, peak=peak, eras=eras, shift=shift,
                claude=claude, builder=builder)

# ---------- drawing helpers ----------
def clamp(v):
    return max(0.0, min(1.0, v))

def ease(v):
    return 1 - (1 - clamp(v)) ** 3

def pop(v):
    v = clamp(v) - 1
    return 1 + 2.7 * v ** 3 + 1.7 * v ** 2

def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

@lru_cache(maxsize=None)
def font(kind, size):
    return ImageFont.truetype(str(ASSETS / f"{kind}.ttf"), size)

def up(v):
    return [up(i) for i in v] if isinstance(v, (list, tuple)) else v * S

class canvas:
    """ImageDraw that takes 1080x1920 coordinates."""
    def __init__(self, img):
        self.d = ImageDraw.Draw(img)

    def rounded_rectangle(self, box, radius, fill=None):
        self.d.rounded_rectangle(up(box), radius * S, fill=fill)

    def ellipse(self, box, fill=None):
        self.d.ellipse(up(box), fill=fill)

    def arc(self, box, start, end, fill=None, width=1):
        self.d.arc(up(box), start, end, fill=fill, width=width * S)

    def line(self, xy, fill=None, width=1):
        self.d.line(up(xy), fill=fill, width=width * S)

    def polygon(self, xy, fill=None):
        self.d.polygon([tuple(up(p)) for p in xy], fill=fill)

    def text(self, xy, s, font, fill=None, anchor=None):
        big = ImageFont.truetype(font.path, font.size * S)
        self.d.text(tuple(up(xy)), s, font=big, fill=fill, anchor=anchor)

@lru_cache(maxsize=512)
def sprite(s, size, color, kind, outline):
    f = font(kind, size)
    l, t, r, b = f.getbbox(s, stroke_width=outline)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), color + (0,))
    ImageDraw.Draw(im).text((4 - l, 4 - t), s, font=f, fill=color + (0 if outline else 255,),
                            stroke_width=outline, stroke_fill=color + (255,))
    return im

def paste(img, im, x, y, alpha=1.0):
    if alpha <= 0.01:
        return
    mask = im.getchannel("A")
    if alpha < 1:
        mask = mask.point(lambda p: int(p * alpha))
    img.paste(im, (round(x * S - im.width / 2), round(y * S - im.height / 2)), mask)

def say(img, s, y, size, color=INK, kind="display", x=W / 2, at=1.0, rise=60, scale=1.0, width=960, outline=0, alpha=1.0):
    """Text that fades and slides up as `at` goes from 0 to 1. Long text shrinks to fit."""
    long = font(kind, size).getlength(s)
    if long > width:
        size = int(size * width / long)
    a = ease(at)
    if scale <= 0.02 or a <= 0:
        return
    # rendered at its real size on every frame, so growing text never blurs
    im = sprite(s, max(1, round(size * scale * S)), color, kind, outline * S)
    paste(img, im, x, y + rise * (1 - a), a * alpha)

def background(t, base, c1, c2):
    small = Image.new("RGB", (135, 240), base)
    d = ImageDraw.Draw(small)
    for color, cx, cy, r, sp in ((c1, 20, 40, 62, 0.7), (c2, 118, 205, 74, -0.5)):
        x, y = cx + 22 * math.sin(t * sp * 2), cy + 22 * math.cos(t * sp * 1.6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)
    return small.filter(ImageFilter.GaussianBlur(24)).resize((W * S, H * S), Image.BICUBIC)

def confetti(img, t, origin, n=90, seed=7):
    """A burst that starts at t=0 seconds and falls under gravity."""
    if t <= 0:
        return
    rnd = random.Random(seed)
    d = canvas(img)
    for _ in range(n):
        ang, speed = rnd.uniform(0, 2 * math.pi), rnd.uniform(250, 1100)
        x = origin[0] + math.cos(ang) * speed * t
        y = origin[1] + math.sin(ang) * speed * t * 0.8 + 620 * t * t
        r, spin = rnd.randint(9, 20), rnd.uniform(-9, 9) * t
        c = rnd.choice([LIME, PINK, ORANGE, BLUE, YELLOW, INK])
        d.polygon([(x + r * math.cos(spin + k), y + r * 0.6 * math.sin(spin + k)) for k in (0, 1.6, 3.14, 4.7)], fill=c)

# ---------- scenes: t is seconds since the scene started ----------
def hook(t, s, x):
    img = background(t, (38, 12, 80), VIOLET, PINK)
    year = str(s["year"])
    for i in range(-1, 7):
        off = ((t * 140 + i * 330) % 2310) - 200
        say(img, year, off, 400, INK, outline=3, alpha=0.16, x=W / 2 + (60 if i % 2 else -60))
    say(img, year, 800, 430, LIME, scale=max(0.05, pop(t / 0.8)), rise=0)
    say(img, f"@{s['login']}", 1090, 64, INK, "medium", at=(t - 0.7) / 0.5)
    say(img, "Let's see what", 1300, 92, at=(t - 1.1) / 0.5)
    say(img, "you shipped.", 1420, 92, at=(t - 1.35) / 0.5)
    return img

def grid(t, s, x):
    img = background(t, (6, 40, 44), (10, 120, 100), (30, 60, 140))
    days, year = s.get("days", {}), s["year"]
    top = max(days.values(), default=0) or 1
    active = sum(1 for v in days.values() if v)
    say(img, "Your year,", 230, 100, at=t / 0.5)
    say(img, "one square a day", 345, 80, at=(t - 0.15) / 0.5)
    d = canvas(img)
    cell, gap, n = 34, 8, 0
    for m in range(1, 13):
        ox, oy = 100 + ((m - 1) % 3) * 312, 470 + ((m - 1) // 3) * 290
        d.text((ox, oy), MONTHS[m - 1], font=font("bold", 34), fill=INK)
        first, length = calendar.monthrange(year, m)
        for day in range(1, length + 1):
            n += 1
            k = first + day - 1
            cx, cy = ox + (k % 7) * (cell + gap) + cell / 2, oy + 60 + (k // 7) * 37 + cell / 2
            p = pop((t - 0.4 - n * 0.006) / 0.3)
            if p <= 0:
                continue
            v = days.get(f"{year}-{m:02d}-{day:02d}", 0)
            color = mix((60, 120, 105), LIME, math.sqrt(v / top)) if v else (24, 66, 70)
            r = cell / 2 * p
            d.rounded_rectangle([cx - r, cy - r, cx + r, cy + r], max(0, min(8, r / 2)), fill=color)
    say(img, f"{int(active * ease((t - 0.4) / 2.4))} active days", 1720, 100, LIME, at=(t - 0.4) / 0.5)
    say(img, f"longest streak: {s['streak']} days", 1830, 48, kind="medium", at=(t - 2.2) / 0.5)
    return img

def total(t, s, x):
    img = background(t, (255, 100, 50), (255, 60, 140), (255, 190, 40))
    d = canvas(img)
    for i in range(3):
        r = 300 + i * 75
        start = t * (50 - i * 30) + i * 100
        d.arc([W / 2 - r, 860 - r, W / 2 + r, 860 + r], start, start + 250 * ease(t / 1.2), fill=BLACK, width=16 - i * 4)
    say(img, "You closed out", 300, 80, BLACK, "bold", at=t / 0.5)
    n = round(x["total"] * ease((t - 0.2) / 1.6))
    say(img, str(n), 860, 340, BLACK, width=560, scale=1 + 0.08 * math.sin(clamp((t - 1.8) / 0.4) * math.pi), rise=0)
    say(img, x["unit"], 1420, 104, BLACK, at=(t - 0.6) / 0.5)
    c = x["claude"]
    if c and c["count"]:
        a = (t - 1.9) / 0.5
        if a > 0:
            d.rounded_rectangle([90, 1560, 990, 1690], 65, fill=BLACK)
        say(img, f"at least {c['count']} commits with Claude", 1625, 48, LIME, "bold", at=a, width=820, rise=0)
    confetti(img, t - 1.8, (W / 2, 860))
    return img

def projects(t, s, x):
    img = background(t, (10, 44, 30), (20, 130, 80), (120, 100, 20))
    worked, new = s["projects"], s.get("created", [])
    say(img, f"{int(len(worked) * ease(t / 1.2))}", 300, 260, LIME, at=t / 0.4)
    say(img, "project you worked on" if len(worked) == 1 else "projects you worked on", 490, 66, at=(t - 0.2) / 0.5)
    if new:
        stars = sum(r["stars"] for r in new)
        line = f"{len(new)} new this year" + (f"  |  {stars} stars on them" if stars else "")
        say(img, line, 590, 48, YELLOW, "bold", at=(t - 0.5) / 0.5)
    d = canvas(img)
    for i, p in enumerate(worked[:4]):
        a = (t - 0.8 - i * 0.25) / 0.5
        if a <= 0:
            continue
        left, y = 80 + 500 * (1 - ease(a)), 700 + i * 260
        d.rounded_rectangle([left, y, left + 920, y + 225], 40, fill=(14, 32, 28))
        name = p["name"] or "A private project"
        size = max(46, min(64, int(64 * 560 / max(1, font("display", 64).getlength(name)))))
        if font("display", size).getlength(name) > 560:
            while font("display", size).getlength(name + "...") > 560:
                name = name[:-1]
            name += "..."
        d.text((left + 45, y + 62), name, font=font("display", size), fill=INK, anchor="lm")
        d.text((left + 875, y + 62), f"{p['commits']} commits", font=font("bold", 36), fill=LIME, anchor="rm")
        for m in range(12):  # which months you touched it
            cx, on = left + 75 + m * 70, m + 1 in p["months"]
            r = 22 * pop((t - 1.2 - i * 0.25 - m * 0.04) / 0.3)
            if r > 1:
                d.ellipse([cx - r, y + 140 - r, cx + r, y + 140 + r], fill=LIME if on else (45, 80, 68))
            d.text((cx, y + 192), MONTHS[m][0], font=font("medium", 26), fill=INK, anchor="mm")
    return img

def highlights(t, s, x):
    img = background(t, (70, 24, 10), (200, 80, 30), (120, 20, 90))
    say(img, "For the", 260, 100, at=t / 0.5)
    say(img, "record", 390, 150, YELLOW, at=(t - 0.15) / 0.5)
    shown = x["records"][:5]
    for i, (value, label) in enumerate(shown):
        y = 640 + i * 235
        a = (t - 0.5 - i * 0.3) / 0.5
        say(img, value, y, 120, [LIME, INK, PINK, BLUE, YELLOW][i], at=a)
        say(img, label, y + 95, 42, kind="medium", at=a)
    return img

def trend(t, s, x):
    img = background(t, (20, 16, 60), (60, 40, 170), (0, 110, 160))
    say(img, "Month", 270, 130, at=t / 0.5)
    say(img, "by month", 400, 100, BLUE, at=(t - 0.15) / 0.5)
    d = canvas(img)
    top = max(x["series"]) or 1
    for i, v in enumerate(x["series"]):
        y = 560 + i * 98
        g = pop((t - 0.4 - i * 0.09) / 0.7)
        peak = i == x["peak"]
        d.text((110, y + 32), MONTHS[i], font=font("bold", 40), fill=INK, anchor="lm")
        if g > 0:
            length = max(12, 640 * v / top * g)
            d.rounded_rectangle([220, y, 220 + length, y + 64], min(32, length / 2), fill=LIME if peak else mix(VIOLET, BLUE, i / 11))
            d.text((245 + length, y + 32), str(round(v * clamp(g))), font=font("bold", 40), fill=LIME if peak else INK, anchor="lm")
    say(img, f"{MONTHS[x['peak']]} went hard.", 1790, 76, LIME, at=(t - 2.1) / 0.5)
    return img

def eras(t, s, x):
    img = background(t, (52, 8, 52), (130, 30, 110), (60, 20, 140))
    say(img, "Your", 240, 110, at=t / 0.5)
    say(img, "model eras", 370, 130, PINK, at=(t - 0.15) / 0.5)
    shown = x["eras"][-5:]
    step = min(270, 1200 // len(shown))
    d = canvas(img)
    d.line([150, 560, 150, 560 + step * (len(shown) - 1) * ease((t - 0.4) / 2.2)], fill=INK, width=8)
    for i, e in enumerate(shown):
        a = (t - 0.5 - i * 0.5) / 0.5
        if a <= 0:
            continue
        y, color = 560 + i * step, [LIME, BLUE, ORANGE, YELLOW, PINK][i % 5]
        r = 34 * pop(a)
        d.ellipse([150 - r, y - r, 150 + r, y + r], fill=color)
        slide = 120 * (1 - ease(a))
        d.text((240 + slide, y - 18), e["model"], font=font("display", 82), fill=color, anchor="lm")
        span = MONTHS[e["start"]] + ("" if e["start"] == e["end"] else f" to {MONTHS[e['end']]}")
        d.text((244 + slide, y + 58), span + (" (approx.)" if e["approx"] else ""), font=font("medium", 42), fill=INK, anchor="lm")
    say(img, "from Claude Code history on this computer", 1820, 36, INK, "medium", at=(t - 2) / 0.5)
    return img

def languages(t, s, x):
    img = background(t, (8, 24, 56), (20, 90, 160), (110, 40, 150))
    first, last = x["shift"]
    say(img, "What you spoke", 230, 100, at=t / 0.5)
    counts = Counter()
    for m in s["months"]:
        counts.update(m["languages"])
    top = counts.most_common(4)
    rest = sum(counts.values()) - sum(n for _, n in top)
    if rest:
        top.append(("Other", rest))
    colors, d = [LIME, BLUE, PINK, ORANGE, VIOLET], ImageDraw.Draw(img)
    whole, angle, sweep = sum(n for _, n in top), -90, 360 * ease((t - 0.3) / 1.4)
    for (name, n), c in zip(top, colors):
        end = angle + 360 * n / whole
        stop = min(end, -90 + sweep)
        if stop > angle:
            d.arc([250, 390, 830, 970], angle, stop, fill=c, width=120)
        angle = end
    say(img, f"{round(100 * top[0][1] / whole)}%", 650, 120, at=(t - 1) / 0.5, width=300)
    say(img, top[0][0], 750, 44, kind="medium", at=(t - 1.1) / 0.5, width=300)
    for i, ((name, _), c) in enumerate(zip(top, colors)):
        a = (t - 0.9 - i * 0.12) / 0.4
        if a > 0:
            y = 1060 + i * 72
            d.ellipse([330, y - 20, 370, y + 20], fill=c)
            d.text((400, y), name, font=font("bold", 46), fill=INK, anchor="lm")
    if first == last:
        say(img, "You stayed loyal to", 1560, 64, kind="bold", at=(t - 2) / 0.5)
        say(img, first, 1680, 130, LIME, at=(t - 2.3) / 0.5)
    else:
        say(img, "You started the year in", 1480, 52, kind="medium", at=(t - 1.8) / 0.5)
        say(img, first, 1570, 100, BLUE, at=(t - 2) / 0.5)
        say(img, "and ended it in", 1690, 52, kind="medium", at=(t - 2.5) / 0.5)
        say(img, last, 1785, 100, LIME, at=(t - 2.7) / 0.5)
    return img

def reveal(t, s, x):
    img = background(t, BLACK, (90, 30, 160), (170, 40, 90))
    d = canvas(img)
    if t > 1.4:
        g = ease((t - 1.4) / 0.6)
        for i in range(24):
            a = i * math.pi / 12 + t * 0.35
            d.polygon([(W / 2, 960), (W / 2 + 1400 * g * math.cos(a), 960 + 1400 * g * math.sin(a)),
                       (W / 2 + 1400 * g * math.cos(a + 0.11), 960 + 1400 * g * math.sin(a + 0.11))], fill=(92, 40, 150))
        d.ellipse([W / 2 - 490 * g, 960 - 490 * g, W / 2 + 490 * g, 960 + 490 * g], fill=BLACK)
    say(img, "So that makes you", 340, 70, kind="bold", at=t / 0.5)
    if t <= 1.4:
        say(img, "." * (1 + int(t * 4) % 3), 930, 200, LIME)
    else:
        words = x["builder"][0].split()
        for i, w in enumerate(words):
            say(img, w, 960 - 85 * (len(words) - 1) + i * 170, 180, LIME, scale=max(0.05, pop((t - 1.4 - i * 0.15) / 0.6)), rise=0, width=800)
        say(img, x["builder"][1], 1580, 58, kind="medium", at=(t - 2.2) / 0.5, width=900)
    confetti(img, t - 1.45, (W / 2, 900), 130, 3)
    return img

def card(t, s, x):
    img = background(t, (36, 14, 74), (110, 50, 200), (220, 60, 130))
    say(img, f"{s['year']} shipped", 190, 120, at=t / 0.4)
    say(img, f"@{s['login']}", 300, 48, kind="medium", at=(t - 0.1) / 0.4)
    say(img, x["builder"][0], 440, 100, LIME, at=(t - 0.2) / 0.4)
    used = Counter()
    for m in s["models"]:
        for name, n in m["tokens"].items():
            used[pretty(name)] += n
    active = sum(1 for v in s.get("days", {}).values() if v)
    tiles = [(str(x["total"]), x["unit"], LIME), (str(active), "active days", BLUE),
             (str(s["streak"]), "day streak", ORANGE), (MONTHS[x["peak"]], "busiest month", YELLOW)]
    if s.get("projects"):
        tiles.append((str(len(s["projects"])), "projects", INK))
        tiles.append((str(len(s.get("created", []))), "new repos", VIOLET))
    if used:
        tiles.append((used.most_common(1)[0][0], "top model in Claude Code", PINK))
    d = canvas(img)
    for i, (value, label, color) in enumerate(tiles):
        wide = i == len(tiles) - 1 and i % 2 == 0
        w, cx = (920, W / 2) if wide else (445, 302 + (i % 2) * 475)
        cy = 660 + (i // 2) * 270
        p = pop((t - 0.3 - i * 0.1) / 0.6)
        if p <= 0.05:
            continue
        hw, hh = w / 2 * p, 122 * p
        d.rounded_rectangle([cx - hw, cy - hh, cx + hw, cy + hh], min(48, hh / 2), fill=color)
        say(img, value, cy - 24, 112, BLACK, x=cx, width=w - 70, scale=p, rise=0)
        say(img, label, cy + 72, 36, BLACK, "bold", x=cx, width=w - 50, scale=p, rise=0)
    say(img, "Make yours: shippedwrapped.site", 1810, 46, kind="medium", at=(t - 1.2) / 0.5)
    return img

# ---------- timeline ----------
def plan(s, x):
    scenes = [(hook, 2.8)]
    if any(s.get("days", {}).values()):
        scenes.append((grid, 3.8))
    scenes += [(total, 3.4), (trend, 3.5)]
    if s.get("projects"):
        scenes.append((projects, 4.2))
    if x["records"]:
        scenes.append((highlights, 3.8))
    if x["eras"]:
        scenes.append((eras, 3.6))
    if x["shift"]:
        scenes.append((languages, 4.0))
    return scenes + [(reveal, 3.4), (card, 4.5)]

WIPE = 0.4

def frames(s, x):
    scenes = plan(s, x)
    for i, (scene, secs) in enumerate(scenes):
        for n in range(int(secs * FPS)):
            t = n / FPS
            img = scene(t, s, x)
            if i and t < WIPE:  # next scene opens as a growing circle
                prev, plen = scenes[i - 1]
                mask = Image.new("L", img.size, 0)
                r = 1160 * ease(t / WIPE)
                canvas(mask).ellipse([W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r], fill=255)
                img = Image.composite(img, prev(plen, s, x), mask)
            d = canvas(img)  # story progress bars
            seg = (W - 80 - 10 * (len(scenes) - 1)) / len(scenes)
            for k in range(len(scenes)):
                left = 40 + k * (seg + 10)
                d.rounded_rectangle([left, 60, left + seg, 72], 6, fill=(120, 110, 140))
                done = 1 if k < i else (t / secs if k == i else 0)
                if done > 0.15:
                    d.rounded_rectangle([left, 60, left + seg * done, 72], 6, fill=INK)
            yield img.reduce(S)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("stats")
    p.add_argument("--video", default="wrapped.mp4")
    p.add_argument("--card", default="wrapped-card.png")
    a = p.parse_args()
    with open(a.stats, encoding="utf-8") as f:
        s = json.load(f)
    x = summarize(s)
    if not x["total"]:
        sys.exit("No GitHub activity found for this year, so there is nothing to show.")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-tune", "animation",
        "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", a.video], stdin=subprocess.PIPE)
    for img in frames(s, x):
        ff.stdin.write(img.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    card(10, s, x).reduce(S).save(a.card)
    print(f"Wrote {a.video} and {a.card}")

if __name__ == "__main__":
    main()
