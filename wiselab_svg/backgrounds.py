"""Environments. Each fn(ctx, t, m) returns [(depth, svg), ...] in world coordinates
(x centred on 0, floor at y=720, 1000 units tall). depth: 0 fixed sky .. 1 world .. >1 foreground."""
import math
import hashlib

from .gfx import lin, rad, text
from .palette import BRAND
from .props import car, plant, clock, board, lamp, tree
from .util import f, g, T, R, S, rng, shade, mix_color, Params, clamp

FLOOR = 720


def r_(x, y, w, h, fill, rx=0, op=None, extra=""):
    return '<rect x="%s" y="%s" width="%s" height="%s"%s fill="%s"%s%s/>' % (
        f(x), f(y), f(w), f(h), (' rx="%s"' % f(rx)) if rx else "", fill, (' opacity="%s"' % f(op)) if op is not None else "", extra)


def c_(x, y, r, fill, op=None):
    return '<circle cx="%s" cy="%s" r="%s" fill="%s"%s/>' % (f(x), f(y), f(r), fill, (' opacity="%s"' % f(op)) if op is not None else "")


def e_(x, y, rx, ry, fill, op=None):
    return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"%s/>' % (f(x), f(y), f(rx), f(ry), fill, (' opacity="%s"' % f(op)) if op is not None else "")


def p_(d, fill, op=None, extra=""):
    return '<path d="%s" fill="%s"%s%s/>' % (d, fill, (' opacity="%s"' % f(op)) if op is not None else "", extra)


def _wall_floor(ctx, m):
    wall = lin(ctx, [(0, m["wall"]), (1, m["wall2"])], 0, 0, 0, 1)
    fl = lin(ctx, [(0, m["floor"]), (1, m["floor2"])], 0, 0, 0, 1)
    w = r_(-2400, -700, 4800, 1800, wall) + r_(-2400, FLOOR - 26, 4800, 26, shade(m["wall2"], -0.12))
    floor = r_(-2400, FLOOR, 4800, 700, fl)
    floor += "".join('<line x1="-2400" y1="%s" x2="2400" y2="%s" stroke="%s" stroke-width="2" opacity=".35"/>' % (
        f(FLOOR + 20 * i * i + 20), f(FLOOR + 20 * i * i + 20), shade(m["floor2"], -0.3)) for i in range(1, 7))
    return w, floor


def _sky_window(ctx, m, t, x, y, w, h, night=None, sun=True):
    night = (m["lamp"] >= 0.9) if night is None else night
    sky = lin(ctx, [(0, m["sky_top"]), (1, m["sky_bot"])], 0, 0, 0, 1)
    cid = ctx.uid("win")
    ctx.defs.append('<clipPath id="%s"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath>' % (cid, f(x), f(y), f(w), f(h)))
    inner = r_(x, y, w, h, sky)
    r = rng("win", x, y)
    if night:
        inner += "".join(c_(x + r.random() * w, y + r.random() * h * .8, 1.2 + r.random() * 1.8, "#fff", 0.4 + 0.6 * abs(math.sin(t * (.6 + r.random()) + r.random() * 6))) for _ in range(26))
        inner += c_(x + w * .72, y + h * .25, 22, "#FFF7DC") + c_(x + w * .72 + 9, y + h * .25 - 5, 20, m["sky_top"])
    elif sun:
        inner += c_(x + w * .75, y + h * .28, 36, "#FFE9A8", .9) + c_(x + w * .75, y + h * .28, 60, "#FFE9A8", .25)
    for i in range(3):
        cx = x + ((t * (5 + i * 3) + i * w * .45) % (w + 160)) - 80
        op = .15 if night else .75
        inner += e_(cx, y + h * (.3 + i * .14), 46, 14, "#fff", op) + e_(cx + 26, y + h * (.3 + i * .14) - 8, 26, 12, "#fff", op)
    dk = shade(m["wall2"], -0.35)
    frame = r_(x - 8, y - 8, w + 16, h + 16, "none", 4, extra=' stroke="%s" stroke-width="10"' % dk)
    frame += '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="7"/>' % (f(x + w / 2), f(y), f(x + w / 2), f(y + h), dk)
    return g(inner, clip_path="url(#%s)" % cid) + frame


def _skyline(m, x0, x1, base, hmin, hmax, color, seed, t=0, lit=False):
    r = rng("sky", seed)
    out, x = "", x0
    while x < x1:
        w, h = 60 + r.random() * 90, hmin + r.random() * (hmax - hmin)
        out += r_(x, base - h, w, h, color)
        if lit:
            for yy in range(int(base - h + 14), int(base - 10), 26):
                for xx in range(int(x + 10), int(x + w - 14), 22):
                    if r.random() > 0.55:
                        out += r_(xx, yy, 9, 12, "#FFE08A", op=0.5 + 0.4 * abs(math.sin(t * .4 + xx)))
        x += w + 4
    return out


def _shaft(ctx, x, y, w, color="#FFF3C4", op=0.18, t=0, slant=220):
    gr = lin(ctx, [(0, color, op), (1, color, 0)], 0, 0, 0, 1)
    sway = math.sin(t * 0.5) * 6
    return p_("M%s %s L%s %s L%s %s L%s %s Z" % (f(x), f(y), f(x + w), f(y), f(x + w + slant + sway), f(FLOOR), f(x + slant + sway), f(FLOOR)), gr)


# ------------------------------------------------------------------ environments
def bedroom(ctx, t, m):
    w, fl = _wall_floor(ctx, m)
    night = m["lamp"] >= 0.9
    wall = w + _sky_window(ctx, m, t, -430, 150, 250, 300, night)
    wall += p_("M-448 140 Q-400 260 -440 460 L-500 460 L-500 140 Z", "#B66A6A") + p_("M-170 140 Q-210 260 -176 460 L-120 460 L-120 140 Z", "#B66A6A")
    wall += r_(60, 200, 150, 190, "#F4F1EA", 6, extra=' stroke="#8A6A52" stroke-width="8"') + c_(135, 290, 44, BRAND["coral"], .8) + p_("M105 330 L135 262 L165 330 Z", BRAND["amber"], .9)
    wall += r_(260, 210, 120, 80, shade(m["wall2"], -0.1), 6) + "".join(r_(272, 222 + i * 20, 96 - i * 14, 8, "#fff", 4, .5) for i in range(3))
    floor = fl + _shaft(ctx, -430, 150, 250, op=0.0 if night else 0.2, t=t) + e_(-250, 880, 330, 60, BRAND["violet"], .35)
    bx = 520
    floor += (r_(bx - 20, FLOOR - 250, 40, 250, "#6B4A3A", 8) + r_(bx, FLOOR - 120, 460, 70, "#8A6A52", 12) + r_(bx + 10, FLOOR - 190, 440, 80, "#F4F1EA", 16)
              + r_(bx + 20, FLOOR - 205, 130, 40, "#fff", 16) + r_(bx + 140, FLOOR - 195, 310, 82, BRAND["teal"], 14) + r_(bx + 140, FLOOR - 165, 310, 8, "#fff", 4, .3)
              + r_(bx + 470, FLOOR - 70, 12, 70, "#4F362B"))
    floor += r_(380, FLOOR - 100, 90, 100, "#6B4A3A", 6) + r_(392, FLOOR - 70, 66, 6, "#4F362B")
    glow = 0.55 + 0.1 * math.sin(t * 1.3)
    floor += lamp(ctx, t, Params({"x": 425, "y": FLOOR - 100, "on": max(glow, m["lamp"])}), 0, 0)
    return [(0.88, wall), (1.0, floor), (1.2, plant(ctx, t, Params({"x": -820, "y": 960, "scale": 1.6}), 0, 0))]


def office(ctx, t, m):
    w, fl = _wall_floor(ctx, m)
    sk = mix_color(m["sky_bot"], "#5B6F8A", .45)
    wall = w + _sky_window(ctx, m, t, -620, 120, 520, 330) + _sky_window(ctx, m, t, 0, 120, 520, 330)
    wall += _skyline(m, -612, -108, 450, 40, 180, sk, 3) + _skyline(m, 8, 512, 450, 40, 200, sk, 4)
    wall += "".join(r_(-420 + i * 400, 0, 260, 22, "#fff", 8, .85) for i in range(0, 4))
    wall += clock(ctx, t, Params({"x": 700, "y": 220, "speed": 2}), 0, 0) + board(ctx, t, Params({"x": 1000, "y": 450, "progress": clamp((t % 8) / 5), "title": "Q3"}), 0, 0)
    floor = fl + "".join(r_(-2400 + i * 160, FLOOR, 2, 600, shade(m["floor2"], -.3), op=.3) for i in range(30))
    for i, x in enumerate((-760, 760, 1180, -1180)):
        floor += (r_(x - 150, FLOOR - 112, 300, 14, "#8A6A52", 5) + r_(x - 140, FLOOR - 98, 10, 98, "#6B4A3A") + r_(x + 130, FLOOR - 98, 10, 98, "#6B4A3A")
                  + r_(x - 46, FLOOR - 190, 92, 62, "#1F2D44", 5) + r_(x - 40, FLOOR - 184, 80, 48, mix_color("#2E4B6E", "#8ECAE6", 0.25 + 0.2 * math.sin(t + i)), 3) + r_(x - 6, FLOOR - 126, 12, 14, "#9AA7B5"))
    floor += plant(ctx, t, Params({"x": 1500, "y": FLOOR, "scale": 1.3}), 0, 0) + plant(ctx, t, Params({"x": -1480, "y": FLOOR, "scale": 1.3}), 0, 0)
    fore = r_(-2000, 940, 4000, 200, shade(m["floor2"], -0.15)) + r_(-900, 884, 330, 12, "#8A6A52", 6)
    return [(0.88, wall), (1.0, floor), (1.18, fore)]


def classroom(ctx, t, m):
    w, fl = _wall_floor(ctx, m)
    wall = w + r_(-520, 110, 760, 330, "#2F6B57", 8, extra=' stroke="#8A6A52" stroke-width="14"')
    r = rng("chalk")
    for i in range(6):
        wall += '<path d="M%s %s q40 -30 80 0 t90 -6" fill="none" stroke="#EAF4EE" stroke-width="4" stroke-linecap="round" opacity=".6"/>' % (f(-470 + (i % 3) * 230), f(190 + i // 3 * 100 + r.random() * 20))
    wall += text(-140, 330, "?", 130, "#EAF4EE", 800, opacity=0.35 + 0.15 * math.sin(t))
    wall += _sky_window(ctx, m, t, 420, 140, 260, 300) + clock(ctx, t, Params({"x": 340, "y": 70, "r": 34, "speed": 3}), 0, 0)
    wall += "".join(r_(760 + i * 100, 170, 80, 110, c, 4) for i, c in enumerate((BRAND["amber"], BRAND["coral"], BRAND["sky"], BRAND["mint"])))
    floor = fl + _shaft(ctx, 420, 140, 260, op=.14, t=t)
    for row, (y0, s) in enumerate(((FLOOR + 30, 1.0), (FLOOR + 160, 1.25))):
        for i in range(-3, 4):
            x = i * 330 * s + (90 if row else 0)
            floor += g(r_(-70, -100, 140, 14, "#C9A27A", 4) + r_(-60, -86, 8, 86, "#6B7A8C") + r_(52, -86, 8, 86, "#6B7A8C") + r_(-52, -62, 104, 10, "#8A6A52", 3), T(x, y0) + " " + S(s))
    return [(0.88, wall), (1.0, floor), (1.2, plant(ctx, t, Params({"x": 840, "y": 940, "scale": 1.5}), 0, 0))]


def cafe(ctx, t, m):
    w, fl = _wall_floor(ctx, m)
    brick = "".join(r_(-2400 + ((i + (j % 2) * 0.5) * 120), -100 + j * 44, 112, 38, "#B5654A", 3, op=0.55 + 0.1 * ((i * 7 + j * 3) % 4) / 4) for j in range(20) for i in range(-1, 41))
    wall = r_(-2400, -700, 4800, 1800, "#9C4F3A") + brick
    wall += _sky_window(ctx, m, t, -560, 190, 460, 330) + _skyline(m, -552, -108, 520, 30, 130, mix_color(m["sky_bot"], "#5B6F8A", .5), 8)
    wall += r_(160, 150, 300, 200, "#2B2A2E", 8, extra=' stroke="#8A6A52" stroke-width="10"') + text(310, 205, "TODAY", 36, "#FFE08A", 800)
    wall += "".join(text(310, 250 + i * 34, s, 24, "#EDEDED", 600) for i, s in enumerate(("Flat white", "Cold brew", "Cappuccino")))
    for i, x in enumerate((-300, 100, 520)):
        sw = math.sin(t * 0.9 + i) * 4
        glow = rad(ctx, [(0, "#FFD27A", .75), (1, "#FFD27A", 0)])
        wall += g('<line x1="0" y1="-120" x2="0" y2="0" stroke="#222" stroke-width="3"/><path d="M-26 28 L-14 0 L14 0 L26 28 Z" fill="#E9C46A"/>' + c_(0, 40, 90, glow), T(x, 60) + " " + R(sw, 0, -120))
    floor = fl + r_(620, FLOOR - 170, 520, 170, "#6B4A3A", 6) + r_(600, FLOOR - 186, 560, 22, "#3C2A21", 8)
    floor += r_(700, FLOOR - 270, 90, 84, "#C9D1DB", 8) + r_(720, FLOOR - 296, 50, 26, "#9AA7B5", 6) + r_(840, FLOOR - 244, 60, 58, "#E9C46A", 8)
    floor += "".join(c_(-1100 + i * 80, FLOOR + 50 + (i % 2) * 40, 8, shade(m["floor2"], -.2), .4) for i in range(24))
    return [(0.88, wall), (1.0, floor), (1.2, plant(ctx, t, Params({"x": -840, "y": 950, "scale": 1.5}), 0, 0))]


def kitchen(ctx, t, m):
    """Warm apartment kitchen with cabinets, refrigerator and counter."""
    w, fl = _wall_floor(ctx, m)
    wall = w
    for x in (-520, -120, 280):
        wall += r_(x, 110, 340, 210, "#D9C7AE", 10, extra=' stroke="#8A6A52" stroke-width="8"')
        wall += r_(x + 150, 126, 8, 178, "#8A6A52", 3)
    wall += r_(-620, 350, 1280, 12, "#E9DCCB", 2)
    wall += r_(650, 90, 260, 420, "#DCE5EC", 14, extra=' stroke="#65758B" stroke-width="10"')
    wall += r_(670, 110, 220, 190, "#A9D4E8", 6) + r_(670, 310, 220, 180, "#A9D4E8", 6)
    wall += r_(-930, 90, 250, 530, "#D9E1E8", 12, extra=' stroke="#65758B" stroke-width="10"')
    wall += r_(-905, 120, 200, 220, "#EFF4F8", 8) + r_(-905, 365, 200, 230, "#EFF4F8", 8)
    floor = fl + r_(-900, FLOOR - 170, 1800, 18, "#8A6A52", 5) + r_(-900, FLOOR - 152, 1800, 152, "#D9C7AE", 4)
    return [(0.88, wall), (1.0, floor)]


def park(ctx, t, m):
    sky = lin(ctx, [(0, m["sky_top"]), (1, m["sky_bot"])], 0, 0, 0, 1)
    s = r_(-3000, -900, 6000, 1900, sky) + c_(-380, 190, 60, "#FFE9A8", .95) + c_(-380, 190, 110, "#FFE9A8", .25)
    clouds = ""
    for i in range(5):
        cx = ((t * (7 + i * 2) + i * 700) % 3600) - 1800
        cy = 120 + (i % 3) * 90
        clouds += e_(cx, cy, 120, 34, "#fff", .85) + e_(cx + 70, cy - 22, 70, 34, "#fff", .85) + e_(cx - 60, cy - 14, 60, 28, "#fff", .85)
    night = m["lamp"] >= 0.5
    hills = p_("M-2400 560 Q-1600 380 -800 520 T700 500 T2400 470 L2400 760 L-2400 760 Z", shade("#7FC48A", -.35 if night else -.1))
    mid = p_("M-2400 640 Q-1200 520 0 620 T2400 600 L2400 780 L-2400 780 Z", "#2F6B52" if night else "#5FB574")
    far_trees = "".join(g(c_(0, -90, 62, "#3FA96B", .9) + r_(-8, -40, 16, 50, "#6B4A3A"), T(-1500 + i * 320, 650) + " " + S(0.7)) for i in range(11))
    ground = r_(-2400, FLOOR - 40, 4800, 700, "#2F6B52" if night else "#6DBB6B") + p_("M-2400 800 Q-800 740 0 780 T2400 770 L2400 860 L-2400 860 Z", "#D9C29A", .85)
    ground += p_("M-300 1100 Q-80 860 20 740 L100 740 Q200 880 500 1100 Z", "#D9C29A")
    trees = (tree(ctx, t, Params({"x": -820, "y": FLOOR + 10, "scale": 1.15}), 0, 0) +
             tree(ctx, t, Params({"x": 860, "y": FLOOR + 10, "scale": 1.0, "leaf": "#52B788", "leaf2": "#40916C"}), 0, 0))
    fore = "".join('<path d="M%s 1040 q%s -%s %s -%s" stroke="#2F8F4E" stroke-width="6" fill="none" stroke-linecap="round"/>' % (
        f(-1000 + i * 90), f(math.sin(t * 1.5 + i) * 6), f(40 + (i % 3) * 14), f(math.sin(t * 1.5 + i) * 10), f(70 + (i % 4) * 12)) for i in range(24))
    return [(0, s), (0.2, clouds), (0.45, hills), (0.7, mid + far_trees), (1.0, ground + trees), (1.2, fore)]


def street(ctx, t, m):
    sky = lin(ctx, [(0, m["sky_top"]), (1, m["sky_bot"])], 0, 0, 0, 1)
    s = r_(-3000, -900, 6000, 1900, sky)
    far = _skyline(m, -2400, 2400, 640, 160, 420, mix_color(m["sky_bot"], "#3A4468", .55), 1, t, lit=m["lamp"] > 0.4)
    mid = _skyline(m, -2400, 2400, 720, 220, 520, mix_color(m["wall2"], "#1F2D44", .55), 2, t, lit=m["lamp"] > 0.3)
    road = r_(-2400, FLOOR - 10, 4800, 700, "#3A3F4B") + r_(-2400, FLOOR - 10, 4800, 40, "#9AA7B5") + "".join(r_(-2400 + i * 260, 905, 130, 12, "#F4F1EA", 4, .85) for i in range(20))
    cars = ""
    for i, col in enumerate((BRAND["coral"], BRAND["sky"], BRAND["amber"])):
        x = ((t * (90 + i * 25) + i * 1100) % 4400) - 2200
        cars += car(ctx, t, Params({"x": x, "y": 850, "color": col}), 0, 0)
    posts = ""
    for i in range(-3, 4):
        x = i * 520 + 120
        glow = rad(ctx, [(0, "#FFE9A8", .55 * max(.25, m["lamp"])), (1, "#FFE9A8", 0)])
        posts += c_(x, FLOOR - 270, 100, glow) + r_(x - 4, FLOOR - 260, 8, 260, "#2B3A55") + r_(x - 28, FLOOR - 270, 40, 8, "#2B3A55")
    return [(0, s), (0.35, far), (0.7, mid), (1.0, road + posts + cars)]


def social(ctx, t, m):
    w, fl = _wall_floor(ctx, {**m, "wall": "#3B2F5E", "wall2": "#2A2048", "floor": "#4A3A6E", "floor2": "#352A55"})
    r = rng("party")
    bokeh = "".join(c_(-1400 + r.random() * 2800, 60 + r.random() * 500, 14 + r.random() * 36, r.choice((BRAND["amber"], BRAND["coral"], BRAND["sky"], BRAND["mint"])),
                        0.12 + 0.16 * abs(math.sin(t * (.4 + r.random()) + r.random() * 6))) for _ in range(30))
    pts = [(x, 90 + 60 * math.sin((x + 1600) / 3200 * math.pi)) for x in range(-1600, 1601, 160)]
    lights = '<path d="M%s" fill="none" stroke="#14102B" stroke-width="3"/>' % " L".join("%s %s" % (f(a), f(b)) for a, b in pts)
    lights += "".join(c_(a, b + 8, 7, (BRAND["amber"], "#FFFFFF", BRAND["coral"])[i % 3], .55 + .45 * math.sin(t * 2 + i)) for i, (a, b) in enumerate(pts))
    crowd = ""
    for i in range(-9, 10):
        x = i * 150 + (i % 3) * 20
        col = ("#241A40", "#2D2150", "#1D1535")[i % 3]
        bob = math.sin(t * 2.4 + i) * 4
        crowd += g(c_(0, -150, 36, col) + p_("M-52 0 Q-52 -110 0 -112 Q52 -110 52 0 Z", col), T(x, FLOOR - 40 + bob) + " " + S(0.95 + 0.1 * (i % 2)))
    floor = fl + r_(-300, FLOOR - 120, 620, 120, "#5A4A80", 10) + "".join(r_(-260 + i * 90, FLOOR - 150, 28, 36, c, 5) for i, c in enumerate((BRAND["coral"], BRAND["amber"], BRAND["sky"], BRAND["mint"], BRAND["violet"])))
    return [(0.88, w + bokeh + lights), (0.95, crowd), (1.0, floor)]


def abstract(ctx, t, m):
    bg = lin(ctx, [(0, shade(m["sky_top"], -0.35)), (1, shade(m["sky_bot"], -0.5))], 0, 0, 0, 1)
    s = r_(-3000, -900, 6000, 1900, bg)
    grid = "".join('<line x1="%s" y1="-400" x2="%s" y2="1400" stroke="#fff" stroke-width="1.5" opacity=".07"/>' % (f(x), f(x)) for x in range(-2400, 2401, 120))
    grid += "".join('<line x1="-2400" y1="%s" x2="2400" y2="%s" stroke="#fff" stroke-width="1.5" opacity=".07"/>' % (f(y), f(y)) for y in range(-400, 1401, 120))
    r = rng("abs")
    orbs = ""
    for i in range(18):
        bx, by, rr = -1400 + r.random() * 2800, r.random() * 900, 20 + r.random() * 90
        col = (BRAND["violet"], BRAND["teal"], BRAND["amber"], BRAND["coral"])[i % 4]
        orbs += c_(bx + math.sin(t * .3 + i) * 40, by + math.cos(t * .25 + i * 2) * 30, rr * 1.6, rad(ctx, [(0, col, .55), (1, col, 0)]))
    rings = "".join('<circle cx="0" cy="560" r="%s" fill="none" stroke="#fff" stroke-width="2" opacity="%s"/>' % (
        f(120 + ((t * 30 + i * 140) % 700)), f(0.18 * (1 - ((t * 30 + i * 140) % 700) / 700))) for i in range(5))
    return [(0, s), (0.4, grid), (0.6, orbs), (0.9, rings), (1.0, e_(0, 760, 700, 70, "#000", .25))]


def corridor(ctx, t, m):
    """One-point perspective hallway for memory / transitions; vanishing point at (0, 430)."""
    s = r_(-3000, -900, 6000, 1900, "#1B1B2F")
    lightr = rad(ctx, [(0, "#FFF3C4", 1), (0.5, "#FFE9A8", .55 + .1 * math.sin(t * 1.2)), (1, "#FFE9A8", 0)])
    wallL = p_("M-1600 -400 L-90 340 L-90 520 L-1600 1300 Z", mix_color(m["wall2"], "#1B1B2F", .35))
    wallR = p_("M1600 -400 L90 340 L90 520 L1600 1300 Z", mix_color(m["wall2"], "#1B1B2F", .45))
    floor = p_("M-1600 1300 L-90 520 L90 520 L1600 1300 Z", mix_color(m["floor"], "#1B1B2F", .45))
    ceil = p_("M-1600 -400 L-90 340 L90 340 L1600 -400 Z", "#161626")
    end = r_(-90, 340, 180, 180, "#FFF3C4") + c_(0, 430, 420, lightr)
    doors = ""
    for i in range(5):
        k = 1 / (1 + i * 0.62)
        for side in (-1, 1):
            xw = side * (90 + 1510 * (k ** 1.9) * 0.55)
            hh, ww = 330 * (k ** 1.35), 120 * (k ** 1.3)
            glow = 0.55 + 0.4 * math.sin(t * 1.1 + i * 1.7 + side)
            doors += r_(xw - ww / 2, 430 - hh * 0.55, ww, hh, "#4F362B", 4) + r_(xw - ww / 2 + ww * .12, 430 - hh * .5, ww * .76, hh * .9, mix_color("#A87450", "#FFE9A8", .35 * glow), 3)
    return [(0, s + floor + ceil + wallL + wallR + end), (1.0, doors)]


BACKGROUNDS = {"bedroom": bedroom, "office": office, "kitchen": kitchen, "classroom": classroom, "cafe": cafe, "park": park,
               "street": street, "social": social, "abstract": abstract, "corridor": corridor}

# Story-aware environment combinations. The base location remains readable, while
# each scene receives a stable palette + architectural detail kit derived from its
# narration. This avoids identical-looking rooms across different videos without
# making the same scene flicker between frames.
_VARIANT_PALETTES = (
    ("#E7B98A", "#6F8FA8", "#E8DCC8"),
    ("#9AB7B0", "#536B7A", "#D5D0C4"),
    ("#C5A5C8", "#5D5478", "#E4C9B5"),
    ("#D6B56D", "#526B55", "#D7C3A3"),
    ("#A9B9D0", "#394A68", "#C8D2DF"),
    ("#D99A83", "#754E4A", "#E7C9B4"),
)


def _story_seed(name, key):
    raw = (str(name) + "|" + str(key)).encode("utf-8", "replace")
    return int.from_bytes(hashlib.blake2b(raw, digest_size=8).digest(), "big")


def _environment_details(name, variant, m):
    """Small background-only detail kits; kept behind actors and story props."""
    warm, deep, pale = _VARIANT_PALETTES[variant % len(_VARIANT_PALETTES)]
    out = ""
    if name in ("bedroom", "office", "classroom", "cafe", "kitchen"):
        # Different wall treatment and a small, location-neutral detail cluster.
        if variant % 3 == 0:
            out += r_(-1040, 190, 170, 220, pale, 8, op=.72, extra=' stroke="%s" stroke-width="10"' % deep)
            out += r_(-1015, 215, 120, 170, warm, 4, op=.78)
            out += p_("M-1000 350 L-950 255 L-900 350 Z", deep, .72)
        elif variant % 3 == 1:
            out += r_(900, 170, 240, 18, deep, 5, op=.72)
            out += "".join(r_(920 + i * 62, 90 + (i % 2) * 12, 42, 78, c, 4, op=.82)
                           for i, c in enumerate((warm, pale, BRAND["teal"])))
        else:
            out += "".join(r_(x, 80, 12, 470, deep, 5, op=.12) for x in (-1160, -760, 760, 1160))
            out += r_(900, 205, 190, 125, warm, 8, op=.22)
    elif name in ("park", "street"):
        if variant % 3 == 0:
            out += e_(-1120, 570, 220, 42, warm, .18) + e_(1120, 590, 260, 50, deep, .18)
        elif variant % 3 == 1:
            out += "".join(c_(x, 190 + (i % 2) * 85, 34 + i * 5, pale, .18)
                           for i, x in enumerate((-1050, -520, 480, 1030)))
        else:
            out += p_("M-1500 620 Q-1000 480 -500 620 T500 600 T1500 620 L1500 720 L-1500 720 Z", deep, .12)
    elif name == "social":
        out += "".join(c_(x, 260 + (i % 2) * 90, 18 + (variant % 4) * 4, warm, .18)
                       for i, x in enumerate((-1050, -700, 700, 1050)))
    return out


def render_background(ctx, t, mood_data, name, variation_key=""):
    """Render a location with story-specific palette and decor combinations."""
    seed = _story_seed(name, variation_key)
    variant = seed % len(_VARIANT_PALETTES)
    warm, deep, pale = _VARIANT_PALETTES[variant]
    m = dict(mood_data)
    # Blend rather than replace the story mood, preserving day/night/emotional tone.
    m["wall"] = mix_color(m["wall"], pale, .16)
    m["wall2"] = mix_color(m["wall2"], deep, .10)
    m["floor"] = mix_color(m["floor"], warm, .10)
    m["floor2"] = mix_color(m["floor2"], deep, .08)
    m["sky_bot"] = mix_color(m["sky_bot"], pale, .08)
    layers = list(BACKGROUNDS[name](ctx, t, m))
    layers.append((0.94, _environment_details(name, variant, m)))
    return layers

