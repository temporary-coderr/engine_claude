"""Environments. Each fn(ctx, t, m) returns [(depth, svg), ...] in world coordinates
(x centred on 0, floor at y=720, 1000 units tall). depth: 0 fixed sky .. 1 world .. >1 foreground."""
import math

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


def living_room(ctx, t, m):
    """Apartment living room with sofa, gallery wall, window and low coffee table."""
    w, fl = _wall_floor(ctx, m)
    wall = w + _sky_window(ctx, m, t, -650, 120, 360, 300)
    wall += r_(-160, 130, 250, 170, "#E9DCCB", 8, extra=' stroke="#8A6A52" stroke-width="8"')
    wall += r_(-135, 155, 200, 120, "#6C5CE7", 4) + c_(-34, 215, 35, "#FFB703", .85)
    wall += r_(190, 145, 170, 190, "#F4F1EA", 5, extra=' stroke="#8A6A52" stroke-width="8"')
    wall += p_("M210 300 L275 175 L340 300 Z", "#7BDFB5", .9)
    floor = fl + e_(20, 850, 650, 78, "#6C5CE7", .3)
    # Three-seat sofa with separated cushions and feet.
    floor += r_(-540, FLOOR - 230, 700, 185, "#587A91", 34)
    floor += r_(-570, FLOOR - 170, 760, 135, "#6D91A8", 28)
    floor += r_(-520, FLOOR - 310, 220, 145, "#7FA1B8", 24)
    floor += r_(-280, FLOOR - 310, 220, 145, "#7FA1B8", 24)
    floor += r_(-40, FLOOR - 310, 220, 145, "#7FA1B8", 24)
    floor += r_(-505, FLOOR - 48, 24, 55, "#4B382F", 7) + r_(100, FLOOR - 48, 24, 55, "#4B382F", 7)
    floor += r_(260, FLOOR - 150, 360, 22, "#8A6A52", 8) + r_(285, FLOOR - 128, 20, 128, "#6B4A3A", 5)
    floor += r_(575, FLOOR - 128, 20, 128, "#6B4A3A", 5)
    floor += r_(285, FLOOR - 190, 330, 48, "#B9835A", 8)
    floor += r_(360, FLOOR - 238, 125, 48, "#F4F1EA", 12) + r_(378, FLOOR - 230, 90, 8, "#8ECAE6", 4)
    return [(0.88, wall), (1.0, floor), (1.2, plant(ctx, t, Params({"x": 840, "y": 960, "scale": 1.4}), 0, 0))]


def library(ctx, t, m):
    """Public library with tall book stacks, reading lamps and long study tables."""
    w, fl = _wall_floor(ctx, m)
    wall = w
    palette = ("#D97757", "#E9B44C", "#5C8D89", "#6C5CE7", "#8ECAE6", "#C46D8B")
    for x in (-850, -330, 190, 710):
        wall += r_(x, 70, 390, 490, "#79563F", 10)
        wall += r_(x + 16, 88, 358, 450, "#B98A61", 5)
        for row in range(4):
            yy = 115 + row * 104
            wall += r_(x + 15, yy + 74, 360, 10, "#6B4A3A", 3)
            bx = x + 28
            for col in range(8):
                ww = 24 + ((row + col) % 3) * 5
                hh = 46 + ((row * 3 + col) % 3) * 8
                wall += r_(bx, yy + 72 - hh, ww, hh, palette[(row * 2 + col) % len(palette)], 3)
                bx += ww + 15
    for x in (-520, 0, 520):
        glow = rad(ctx, [(0, "#FFE9A8", .35), (1, "#FFE9A8", 0)])
        wall += g(c_(0, 25, 85, glow) + r_(-4, -90, 8, 100, "#4F362B") + r_(-48, -100, 96, 12, "#C9A27A", 5), T(x, 60))
    floor = fl + r_(-570, FLOOR - 170, 1140, 24, "#8A6A52", 6)
    floor += r_(-540, FLOOR - 145, 18, 145, "#6B4A3A", 4) + r_(520, FLOOR - 145, 18, 145, "#6B4A3A", 4)
    floor += r_(-565, FLOOR - 220, 1130, 58, "#B9835A", 8)
    floor += r_(-510, FLOOR - 238, 170, 14, "#E9DCCB", 5) + r_(340, FLOOR - 238, 170, 14, "#E9DCCB", 5)
    return [(0.88, wall), (1.0, floor)]


def store(ctx, t, m):
    """Retail store aisle with stocked shelves, overhead signs and a checkout counter."""
    w, fl = _wall_floor(ctx, m)
    wall = w + r_(-1100, 90, 2200, 78, "#244B63", 10)
    wall += text(0, 145, "STORE", 42, "#FFFFFF", 800)
    for x in (-850, -260, 330):
        wall += r_(x, 215, 500, 365, "#9A704F", 8, extra=' stroke="#5C4030" stroke-width="8"')
        for row in range(3):
            yy = 250 + row * 105
            wall += r_(x + 15, yy + 78, 470, 10, "#6B4A3A", 3)
            for col in range(7):
                xx = x + 27 + col * 65
                colr = ("#FFB703", "#16A3A0", "#E76F51", "#8ECAE6", "#6C5CE7")[(row + col) % 5]
                wall += r_(xx, yy + 12, 42, 64, colr, 5)
                wall += r_(xx + 5, yy + 18, 32, 7, "#FFFFFF", 3, .5)
    floor = fl + p_("M-1100 730 L1100 730 L1600 1420 L-1600 1420 Z", "#C5A989", .42)
    floor += r_(510, FLOOR - 185, 520, 28, "#5C4030", 8) + r_(535, FLOOR - 157, 18, 157, "#6B4A3A", 4)
    floor += r_(980, FLOOR - 157, 18, 157, "#6B4A3A", 4) + r_(550, FLOOR - 245, 390, 62, "#E9DCCB", 8)
    floor += r_(680, FLOOR - 315, 110, 70, "#8ECAE6", 7) + r_(695, FLOOR - 305, 80, 42, "#244B63", 4)
    return [(0.88, wall), (1.0, floor)]


def hospital(ctx, t, m):
    """Bright clinical room with patient bed, privacy curtain and monitoring equipment."""
    w, fl = _wall_floor(ctx, m)
    wall = w + _sky_window(ctx, m, t, -610, 115, 420, 260)
    wall += r_(-140, 120, 300, 150, "#F7F9FC", 8, extra=' stroke="#A9B8C8" stroke-width="6"')
    wall += r_(-105, 155, 230, 78, "#DCEAF4", 5)
    wall += text(10, 220, "CARE", 34, "#47758E", 800)
    wall += r_(350, 40, 18, 500, "#D8E0E8", 6) + r_(350, 40, 360, 18, "#D8E0E8", 6)
    wall += r_(710, 55, 22, 500, "#D8E0E8", 6)
    floor = fl + r_(-760, FLOOR - 190, 1080, 30, "#E7EEF4", 9)
    floor += r_(-700, FLOOR - 160, 950, 90, "#D9E6EF", 16)
    floor += r_(-650, FLOOR - 235, 210, 92, "#FFFFFF", 24) + r_(-430, FLOOR - 230, 650, 80, "#FFFFFF", 22)
    floor += r_(-700, FLOOR - 70, 24, 70, "#8A9BAA", 5) + r_(210, FLOOR - 70, 24, 70, "#8A9BAA", 5)
    floor += r_(430, FLOOR - 310, 280, 210, "#F7F9FC", 12, extra=' stroke="#A9B8C8" stroke-width="8"')
    floor += r_(455, FLOOR - 280, 230, 140, "#1F3548", 8)
    floor += '<path d="M470 %s l35 0 22 -38 27 73 35 -54 30 0 32 18 22 0" fill="none" stroke="#7BDFB5" stroke-width="7" stroke-linejoin="round"/>' % f(FLOOR - 205)
    floor += r_(500, FLOOR - 100, 10, 100, "#64748B", 4) + r_(640, FLOOR - 100, 10, 100, "#64748B", 4)
    return [(0.88, wall), (1.0, floor)]


def gym(ctx, t, m):
    """Fitness room with mirrors, strength rack, treadmill and rubber flooring."""
    w, fl = _wall_floor(ctx, m)
    wall = w + r_(-940, 95, 1880, 360, "#A9C0D0", 8, extra=' stroke="#516477" stroke-width="9"')
    wall += r_(-900, 125, 840, 300, "#D7E8F1", 5) + r_(65, 125, 840, 300, "#D7E8F1", 5)
    wall += '<line x1="0" y1="125" x2="0" y2="425" stroke="#71889A" stroke-width="8"/>'
    for x in (-760, -540, 610, 830):
        wall += r_(x, 150, 42, 280, "#71889A", 8) + c_(x + 20, 148, 28, "#E9EEF3")
    floor = fl + r_(-2400, FLOOR, 4800, 500, "#343A46")
    # Strength rack and weights.
    floor += r_(360, FLOOR - 390, 28, 390, "#273444", 8) + r_(790, FLOOR - 390, 28, 390, "#273444", 8)
    floor += r_(330, FLOOR - 395, 520, 22, "#66788A", 8)
    for x, rad_ in ((290, 54), (870, 54), (240, 38), (920, 38)):
        floor += c_(x, FLOOR - 385, rad_, "#263444") + c_(x, FLOOR - 385, rad_ * .42, "#AAB7C4")
    # Treadmill, shown as a distinct foreground silhouette.
    floor += r_(-780, FLOOR - 115, 440, 20, "#273444", 8) + r_(-730, FLOOR - 95, 24, 95, "#273444", 6)
    floor += r_(-390, FLOOR - 95, 24, 95, "#273444", 6)
    floor += '<path d="M-700 %s L-440 %s" stroke="#8ECAE6" stroke-width="15" stroke-linecap="round"/>' % (f(FLOOR - 112), f(FLOOR - 112))
    return [(0.88, wall), (1.0, floor)]


def bus_interior(ctx, t, m):
    """Inside a city bus with panoramic windows, paired seats and overhead grab rails."""
    wall = r_(-2400, -700, 4800, 1800, "#26384A")
    wall += r_(-1180, 105, 2360, 360, "#B9D9E7", 18, extra=' stroke="#526A7D" stroke-width="14"')
    for x in (-780, -260, 260, 780):
        wall += '<line x1="%s" y1="105" x2="%s" y2="465" stroke="#71889A" stroke-width="10"/>' % (f(x), f(x))
    wall += '<path d="M-1500 20 L1500 20 M-1500 70 L1500 70" stroke="#D3DCE4" stroke-width="16" stroke-linecap="round"/>'
    for x in range(-1200, 1300, 180):
        wall += '<path d="M%s 70 q-35 20 -24 72 q12 20 24 0 q12 -20 0 -72" fill="none" stroke="#D3DCE4" stroke-width="8"/>' % f(x)
    floor = r_(-2400, FLOOR - 28, 4800, 800, "#4B5866")
    floor += r_(-2400, FLOOR - 28, 4800, 22, "#A9B8C8")
    for x in (-950, -320, 310, 940):
        floor += r_(x, FLOOR - 250, 300, 38, "#D2A56F", 10)
        floor += r_(x + 16, FLOOR - 420, 268, 180, "#47758E", 24)
        floor += r_(x + 30, FLOOR - 405, 238, 145, "#6B9BB2", 22)
        floor += r_(x + 22, FLOOR - 42, 20, 42, "#273444", 5)
        floor += r_(x + 255, FLOOR - 42, 20, 42, "#273444", 5)
    floor += r_(-120, FLOOR - 170, 240, 170, "#8A9BAA", 8)
    return [(0.88, wall), (1.0, floor)]


BACKGROUNDS = {"bedroom": bedroom, "living_room": living_room, "office": office, "kitchen": kitchen,
               "classroom": classroom, "library": library, "cafe": cafe, "store": store,
               "hospital": hospital, "gym": gym, "bus_interior": bus_interior, "park": park,
               "street": street, "social": social, "abstract": abstract, "corridor": corridor}
