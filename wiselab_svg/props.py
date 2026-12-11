"""Reusable animated props. Signature: fn(ctx, t, P, age, rem) -> svg string.
(x, y) come from P 'x','y' (floor-contact point). Everything is a pure function of time,
so frames are deterministic."""
import math

from .character import draw_character, pose_dict, blend
from .gfx import lin, rad, blur_filter, text, tw, wrap, icon
from .palette import BRAND, CROWD
from .util import f, g, T, R, S, rng, shade, mix_color, EASE, clamp
from .asset_library import render_asset, render_custom_svg


def _xy(P, t):
    return P.get("x", t, 0), P.get("y", t, 720)


# ------------------------------------------------------------------ furniture
def chair(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    d = P.get("dir", t, 1)
    wood, dark = P.raw("color", "#7A5A44"), shade(P.raw("color", "#7A5A44"), -0.25)
    return g('<rect x="-52" y="-84" width="104" height="12" rx="6" fill="%s"/>' % wood +
             '<rect x="-52" y="-170" width="12" height="96" rx="6" fill="%s"/>' % wood +
             '<rect x="-44" y="-164" width="8" height="70" rx="4" fill="%s"/>' % dark +
             '<rect x="-44" y="-72" width="10" height="72" rx="4" fill="%s"/>' % dark +
             '<rect x="36" y="-72" width="10" height="72" rx="4" fill="%s"/>' % wood, T(x, y) + " " + S(d, 1))


def _steam(t, seed, n=3):
    out = ""
    for i in range(n):
        ph = (t * 0.55 + i / n + seed) % 1.0
        out += ('<path d="M%s %s q8 -14 0 -26 q-8 -12 0 -26" fill="none" stroke="#fff" stroke-width="4" '
                'stroke-linecap="round" opacity="%s"/>' % (f(-10 + i * 10 + math.sin(ph * 6) * 3), f(-ph * 26), f(0.55 * math.sin(ph * math.pi))))
    return out


def workstation(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    w = P.get("w", t, 380)
    wood = P.raw("color", "#8A6A52")
    lines = ""
    for i in range(5):
        prog = clamp((t * 0.8 - i * 0.18) % 2.2 / 1.0)
        lines += '<rect x="-38" y="%s" width="%s" height="5" rx="2.5" fill="#BFE6FF" opacity=".85"/>' % (
            f(-182 + i * 13), f(max(6, 70 * clamp(prog) * (0.6 + 0.4 * ((i * 37) % 5) / 5))))
    glow = '<ellipse cx="0" cy="-150" rx="120" ry="70" fill="%s" opacity=".25"/>' % P.raw("glow", "#8ECAE6")
    return g(
        glow +
        '<rect x="%s" y="-116" width="%s" height="16" rx="5" fill="%s"/>' % (f(-w / 2), f(w), wood) +
        '<rect x="%s" y="-100" width="12" height="100" fill="%s"/>' % (f(-w / 2 + 14), shade(wood, -0.2)) +
        '<rect x="%s" y="-100" width="12" height="100" fill="%s"/>' % (f(w / 2 - 26), shade(wood, -0.2)) +
        '<rect x="-60" y="-132" width="120" height="16" rx="4" fill="#C9D1DB"/>' +
        '<g transform="translate(0 -134)"><rect x="-64" y="-52" width="128" height="52" rx="5" fill="#1F2D44"/>'
        '<rect x="-58" y="-46" width="116" height="40" rx="3" fill="#2E4B6E"/>%s</g>' % lines +
        '<g transform="translate(%s -116)">%s<rect x="-11" y="-22" width="22" height="22" rx="4" fill="#fff"/>'
        '<rect x="-11" y="-14" width="22" height="5" fill="%s"/></g>' % (f(w / 2 - 60), _steam(t, 0.3), BRAND["coral"]),
        T(x, y))


def cafe_table(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    return g('<ellipse cx="0" cy="-96" rx="108" ry="16" fill="#6B4A3A"/><rect x="-6" y="-92" width="12" height="92" fill="#4F362B"/>'
             '<ellipse cx="0" cy="0" rx="52" ry="8" fill="#4F362B"/>'
             '<g transform="translate(-44 -98)"><rect x="-13" y="-22" width="26" height="22" rx="5" fill="#fff"/>%s</g>' % _steam(t, 0.1) +
             '<g transform="translate(46 -98)"><rect x="-13" y="-22" width="26" height="22" rx="5" fill="#F6C177"/>%s</g>' % _steam(t, 0.6),
             T(x, y))


def plant(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    s = P.get("scale", t, 1.0)
    leaves = ""
    for i, a in enumerate((-48, -24, 0, 24, 48)):
        sw = math.sin(t * 1.1 + i) * 2.2
        leaves += '<ellipse cx="0" cy="-70" rx="15" ry="52" fill="%s" transform="rotate(%s 0 0)"/>' % (
            "#2E9E6A" if i % 2 else "#3DBE84", f(a + sw))
    return g('<path d="M-30 0 L-24 -46 L24 -46 L30 0 Z" fill="#C9694B"/><rect x="-28" y="-52" width="56" height="10" rx="4" fill="#B25A3E"/>'
             + g(leaves, T(0, -48)), T(x, y) + " " + S(s))


def lamp(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    on = P.get("on", t, 1.0)
    halo = rad(ctx, [(0, "#FFE9A8", 0.75 * on), (1, "#FFE9A8", 0)])
    return g('<circle cx="0" cy="-150" r="150" fill="%s"/>' % halo +
             '<rect x="-4" y="-130" width="8" height="130" fill="#46505E"/><ellipse cx="0" cy="0" rx="34" ry="7" fill="#46505E"/>'
             '<path d="M-34 -122 L-20 -168 L20 -168 L34 -122 Z" fill="%s"/>' % mix_color("#F2E2B8", "#FFE08A", on), T(x, y))


def tree(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    s = P.get("scale", t, 1.0)
    c1, c2 = P.raw("leaf", "#3FA96B"), P.raw("leaf2", "#2E8B57")
    sw = math.sin(t * 0.9 + x * 0.01) * 1.6
    return g('<path d="M-12 0 L-8 -200 L8 -200 L12 0 Z" fill="#7A5A44"/>' +
             g('<circle cx="0" cy="-250" r="100" fill="%s"/><circle cx="-70" cy="-210" r="70" fill="%s"/>'
               '<circle cx="72" cy="-214" r="72" fill="%s"/><circle cx="10" cy="-300" r="64" fill="%s"/>' % (c2, c1, c1, c2), R(sw, 0, -200)),
             T(x, y) + " " + S(s))


def bench(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    return g('<rect x="-90" y="-62" width="180" height="12" rx="5" fill="#8A6A52"/><rect x="-90" y="-112" width="180" height="40" rx="6" fill="#9A7A62"/>'
             '<rect x="-80" y="-50" width="10" height="50" fill="#3C4452"/><rect x="70" y="-50" width="10" height="50" fill="#3C4452"/>', T(x, y))


def bookshelf(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    r = rng("shelf", x)
    cols = ["#E76F51", "#2A9D8F", "#E9C46A", "#6C5CE7", "#457B9D", "#F4A261"]
    out = '<rect x="-80" y="-260" width="160" height="260" rx="6" fill="#6B4A3A"/>'
    for row in range(4):
        out += '<rect x="-72" y="%s" width="144" height="52" fill="#4F362B"/>' % (-254 + row * 62)
        px = -68
        while px < 62:
            w = 10 + r.random() * 10
            h = 30 + r.random() * 18
            out += '<rect x="%s" y="%s" width="%s" height="%s" rx="2" fill="%s"/>' % (f(px), f(-254 + row * 62 + 52 - h), f(w), f(h), r.choice(cols))
            px += w + 2
    return g(out, T(x, y))


def clock(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    r = P.get("r", t, 46)
    speed = P.get("speed", t, 1.0)
    m = (t * speed * 6) % 360
    h = (t * speed * 0.5) % 360
    return g('<circle r="%s" fill="#fff" stroke="#2B3A55" stroke-width="6"/>' % f(r) +
             "".join('<line x1="0" y1="%s" x2="0" y2="%s" stroke="#2B3A55" stroke-width="3" transform="rotate(%d)"/>' % (f(-r + 6), f(-r + 12), a)
                     for a in range(0, 360, 90)) +
             '<line x1="0" y1="0" x2="0" y2="%s" stroke="#2B3A55" stroke-width="5" stroke-linecap="round" transform="rotate(%s)"/>' % (f(-r * .5), f(h)) +
             '<line x1="0" y1="0" x2="0" y2="%s" stroke="%s" stroke-width="3.5" stroke-linecap="round" transform="rotate(%s)"/>' % (f(-r * .78), BRAND["coral"], f(m)) +
             '<circle r="4" fill="#2B3A55"/>', T(x, y))


def board(ctx, t, P, age, rem):
    """Whiteboard with a chart line that draws itself. P: progress (0-1), pts, title."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 300), P.get("h", t, 170)
    pts = P.raw("pts", [[0, .8], [.2, .6], [.4, .7], [.6, .35], [.8, .4], [1, .1]])
    prog = clamp(P.get("progress", t, 1.0))
    d = "M" + " L".join("%s %s" % (f(-w / 2 + 24 + p[0] * (w - 48)), f(-h + 28 + p[1] * (h - 56))) for p in pts)
    title = text(0, -h + 20, P.raw("title", ""), 17, "#2B3A55", 800) if P.raw("title") else ""
    return g('<rect x="%s" y="%s" width="%s" height="%s" rx="8" fill="#EEF1F5" stroke="#9AA7B5" stroke-width="6"/>' % (f(-w / 2), f(-h), f(w), f(h)) +
             title +
             '<path d="%s" pathLength="1" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" '
             'stroke-dasharray="1" stroke-dashoffset="%s"/>' % (d, P.raw("color", BRAND["teal"]), f(1 - prog)) +
             '<rect x="-30" y="2" width="60" height="8" rx="3" fill="#9AA7B5"/>', T(x, y))


# ------------------------------------------------------------------ vehicles
def bus(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    col = P.raw("color", BRAND["amber"])
    win = "".join('<rect x="%s" y="-150" width="58" height="46" rx="6" fill="#BFE6FF"/>' % f(-140 + i * 70) for i in range(5))
    return g('<rect x="-190" y="-186" width="380" height="140" rx="22" fill="%s"/>' % col + win +
             '<rect x="-190" y="-86" width="380" height="14" fill="%s"/>' % shade(col, -0.2) +
             '<circle cx="-110" cy="-44" r="30" fill="#232A36"/><circle cx="-110" cy="-44" r="13" fill="#9AA7B5"/>'
             '<circle cx="110" cy="-44" r="30" fill="#232A36"/><circle cx="110" cy="-44" r="13" fill="#9AA7B5"/>',
             T(x, y + math.sin(t * 14) * 0.8))


def car(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    col = P.raw("color", BRAND["coral"])
    scale = P.get("scale", t, 1.8)
    body = ('<path d="M-110 -34 L-96 -78 Q-90 -92 -72 -92 L40 -92 Q62 -92 74 -72 L96 -52 L110 -50 L110 -34 Z" fill="%s"/>' % col +
            '<path d="M-74 -82 L-60 -82 L-60 -56 L-86 -56 Z M-42 -82 L36 -82 L56 -56 L-42 -56 Z" fill="#BFE6FF"/>'
            '<circle cx="-62" cy="-30" r="24" fill="#232A36"/><circle cx="62" cy="-30" r="24" fill="#232A36"/>'
            '<circle cx="-62" cy="-30" r="10" fill="#9AA7B5"/><circle cx="62" cy="-30" r="10" fill="#9AA7B5"/>')
    return g(body, T(x, y + math.sin(t * 17 + x) * 0.6) + " " + S(scale))


# ------------------------------------------------------------------ psychology metaphors
def spotlight(ctx, t, P, age, rem, part="cone"):
    """Attention / self-consciousness. P: target[x,y], source[x,y], radius, intensity, sway, dim, hole[rx,ry].
    part='cone' draws the beam under actors; part='dim' (prop 'spotlight_dim') darkens everything else."""
    tx, ty = P.raw("target", [0, 720])
    tx = P.get("target_x", t, tx) + P.get("sway", t, 12) * math.sin(t * 0.9)
    sx, sy = P.raw("source", [tx, -60])
    sx = P.get("source_x", t, sx)
    r = P.get("radius", t, 150)
    k = P.get("intensity", t, 1.0)
    col = P.raw("color", "#FFF3C4")
    out = ""
    if part == "cone":
        cone = lin(ctx, [(0, col, 0.9 * k), (1, col, 0.16 * k)], sx, sy, tx, ty, True)
        pool = rad(ctx, [(0, col, 0.85 * k), (1, col, 0)])
        out = ('<path d="M%s %s L%s %s L%s %s L%s %s Z" fill="%s"/>' % (f(sx - 22), f(sy), f(sx + 22), f(sy), f(tx + r), f(ty), f(tx - r), f(ty), cone) +
               '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"/>' % (f(tx), f(ty), f(r * 1.15), f(r * 0.26), pool))
    dim = P.get("dim", t, 0.0) if part == "dim" else 0.0
    if dim > 0.01:
        hx, hy = P.raw("hole", [r * 1.1, 290])
        cy = ty - hy * 0.6
        bf = blur_filter(ctx, 42, True)
        out += ('<path fill-rule="evenodd" fill="#050913" opacity="%s" filter="%s" d="M-4000 -2000 H4000 V4000 H-4000 Z '
                'M%s %s a%s %s 0 1 0 %s 0 a%s %s 0 1 0 %s 0 Z"/>' % (f(dim), bf, f(tx - hx), f(cy), f(hx), f(hy), f(2 * hx), f(hx), f(hy), f(-2 * hx)))
    return out


def _eye(x, y, size, tx, ty, t, ph, color):
    ang = math.atan2(ty - y, tx - x)
    h = size * 0.5
    off = h * 0.32
    bl = 1 - max(0.0, 1 - abs(((t + ph) % 3.4) - 0.1) / 0.1) * 0.9
    ir = h * 0.62
    return g('<path d="M%s 0 Q0 %s %s 0 Q0 %s %s 0 Z" fill="#fff" stroke="#14213D" stroke-width="3"/>' % (f(-size), f(-h * 1.6), f(size), f(h * 1.6), f(-size)) +
             '<circle cx="%s" cy="%s" r="%s" fill="%s"/><circle cx="%s" cy="%s" r="%s" fill="#0d1326"/>' % (
                 f(math.cos(ang) * off * 1.6), f(math.sin(ang) * off), f(ir), color, f(math.cos(ang) * off * 1.6), f(math.sin(ang) * off), f(ir * 0.5)),
             T(x, y) + " " + S(1, bl))


def eyes_watching(ctx, t, P, age, rem):
    """Many eyes turned toward a target (perceived scrutiny). P: target, area[x0,y0,x1,y1], count, size, stagger."""
    tx, ty = P.raw("target", [0, 500])
    x0, y0, x1, y1 = P.raw("area", [-700, 60, 700, 420])
    n = int(P.get("count", t, 14))
    size = P.raw("size", 34)
    stagger = P.raw("stagger", 0.12)
    r = rng("eyes", n, x0, y0)
    cols = [BRAND["teal"], BRAND["violet"], BRAND["coral"], BRAND["amber"]]
    out = ""
    for i in range(n):
        for _ in range(12):  # keep eyes off the person they are looking at
            ex, ey = x0 + r.random() * (x1 - x0), y0 + r.random() * (y1 - y0)
            if abs(ex - tx) > 150 or abs(ey - ty) > 300:
                break
        s = size * (0.7 + r.random() * 0.7)
        ph, col = r.random() * 3, r.choice(cols)
        u = clamp((age - i * stagger) / 0.35)
        if u <= 0:
            continue
        out += g(_eye(0, 0, s, tx - ex, ty - ey, t, ph, col), T(ex, ey) + " " + S(max(EASE["back"](u), 0.001)))
    return out


def watchers(ctx, t, P, age, rem):
    """Bystanders. P: xs[], looks[], toward (bool), phone (bool) - others busy with themselves."""
    xs = P.raw("xs", [-300, -140, 140, 300])
    y = P.get("y", t, 720)
    sc = P.get("scale", t, 0.92)
    toward = P.raw("toward", False)
    phone = P.raw("phone", True)
    focus = P.raw("focus", 0)
    looks = P.raw("looks", CROWD)
    out = ""
    for i, x in enumerate(xs):
        look = looks[i % len(looks)]
        pose = pose_dict("phone" if phone else "stand+talk", t + i * 0.4)
        flip = (1 if x < focus else -1) if toward else (-1 if x < focus else 1)
        out += draw_character(look, pose, t + i * 0.7, x=x, y=y, flip=flip, scale=sc, seed=i + 1, hold="phone" if phone else None)
    return out


def mirror(ctx, t, P, age, rem):
    """Self-perception. P: w,h, look, pose_a, pose_b, morph (0-1), distort [sx,sy], tint."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 230), P.get("h", t, 400)
    cid = ctx.uid("mir")
    morph = clamp(P.get("morph", t, 0.0))
    pose = blend(pose_dict(P.raw("pose_a", "stand"), t), pose_dict(P.raw("pose_b", P.raw("pose_a", "stand")), t), morph)
    dist = P.get("distort", t, [1.0, 1.0])
    dx, dy = dist if isinstance(dist, (list, tuple)) else (1, 1)
    glass = lin(ctx, [(0, "#DCEBF7"), (1, "#9CB8D3")], 0, 0, 1, 1)
    sc = (h * 0.78) / 394.0
    tint = P.raw("tint")
    sheen_x = -w + ((t * 90) % (w * 3))
    ctx.defs.append('<clipPath id="%s"><rect x="%s" y="%s" width="%s" height="%s" rx="14"/></clipPath>' % (cid, f(-w / 2), f(-h), f(w), f(h)))
    inner = ('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (f(-w / 2), f(-h), f(w), f(h), glass) +
             g(draw_character(P.raw("look", "leo"), pose, t, x=0, y=-h * 0.07, flip=-1, scale=sc, shadow=False), S(dx, dy)) +
             (('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(-w / 2), f(-h), f(w), f(h), tint, f(0.18 + 0.14 * morph))) if tint else "") +
             '<polygon points="%s,%s %s,%s %s,%s %s,%s" fill="#fff" opacity=".22"/>' % (
                 f(sheen_x), f(-h), f(sheen_x + 40), f(-h), f(sheen_x - 40), f(0), f(sheen_x - 80), f(0)))
    frame = ('<rect x="%s" y="%s" width="%s" height="%s" rx="20" fill="none" stroke="#B8895B" stroke-width="16"/>' % (f(-w / 2 - 8), f(-h - 8), f(w + 16), f(h + 16)) +
             '<rect x="%s" y="%s" width="%s" height="%s" rx="14" fill="none" stroke="#E7C79A" stroke-width="3"/>' % (f(-w / 2), f(-h), f(w), f(h)))
    return g(g(inner, clip_path="url(#%s)" % cid) + frame, T(x, y))


def door(ctx, t, P, age, rem):
    """Memory / transition. P: open (0-1), glow colour, w,h."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 170), P.get("h", t, 330)
    o = clamp(P.get("open", t, 0.0))
    glow = P.raw("glow", "#FFE9A8")
    light = lin(ctx, [(0, glow, 1), (1, mix_color(glow, "#FFFFFF", .6), 1)], 0, 1, 0, 0)
    spill = lin(ctx, [(0, glow, 0.55 * o), (1, glow, 0)], 0, 0, 1, 0, False)
    sx = max(0.12, 1 - o * 0.88)
    return g('<path d="M%s 0 L%s 0 L%s 150 L%s 150 Z" fill="%s" opacity="%s"/>' % (f(-w / 2), f(w / 2), f(w / 2 + 260), f(-w / 2 + 260), spill, f(o)) +
             '<rect x="%s" y="%s" width="%s" height="%s" fill="#4F362B"/>' % (f(-w / 2 - 14), f(-h - 14), f(w + 28), f(h + 14)) +
             '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (f(-w / 2), f(-h), f(w), f(h), light) +
             g('<rect x="0" y="%s" width="%s" height="%s" rx="4" fill="#A87450"/><rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#97633F"/>'
               '<circle cx="%s" cy="%s" r="7" fill="#E9C46A"/>' % (f(-h), f(w), f(h), f(w * .14), f(-h + 28), f(w * .72), f(h * .4), f(w * .86), f(-h * .46)),
               T(-w / 2, 0) + " " + S(sx, 1)), T(x, y))


def thought_bubble(ctx, t, P, age, rem):
    """Internal thinking. P: w,h, icon, text, from[x,y], color."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 240), P.get("h", t, 170)
    fx, fy = P.raw("from", [-90, 150])
    col = P.raw("color", "#FFFFFF")
    out = ""
    for i, (u, rr) in enumerate(((0.2, 9), (0.42, 15), (0.66, 22))):
        out += '<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="#14213D" stroke-width="3"/>' % (f(fx * (1 - u)), f(fy * (1 - u)), f(rr + math.sin(t * 2 + i) * 0.8), col)
    cloud = ""
    for cx, cy, r in ((-w * .28, -h * .1, h * .38), (0, -h * .28, h * .46), (w * .28, -h * .08, h * .4), (-w * .1, h * .12, h * .38), (w * .16, h * .14, h * .36)):
        cloud += '<circle cx="%s" cy="%s" r="%s"/>' % (f(cx), f(cy), f(r))
    out += '<g fill="%s" stroke="#14213D" stroke-width="3">%s</g><g fill="%s">%s</g>' % (col, cloud, col, cloud)
    label = P.raw("text", "")
    content = icon(P.raw("icon", "question"), P.raw("icon_color", BRAND["violet"]), min(w, h) * (0.55 if label else 0.7))
    if label:
        content = g(content, T(0, -h * 0.1)) + text(0, h * 0.32, label, 22, "#14213D", 800)
    return g(out + g(content, T(0, -h * 0.05) + " " + R(math.sin(t * 1.4) * 2)), T(x, y - 4 * math.sin(t * 1.3)))


def speech_bubble(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    lines = wrap(P.raw("text", "..."), int(P.raw("wrap", 18)))
    size = P.raw("size", 28)
    w = max(tw(l, size) for l in lines) + 56
    h = len(lines) * size * 1.25 + 40
    tx, ty = P.raw("tail", [-40, 60])
    col = P.raw("color", "#FFFFFF")
    body = ('<path d="M-24 %s L%s %s L10 %s Z" fill="%s" stroke="#14213D" stroke-width="3" stroke-linejoin="round"/>' % (
        f(h / 2 - 4), f(tx), f(h / 2 + ty), f(h / 2 - 4), col) +
        '<rect x="%s" y="%s" width="%s" height="%s" rx="26" fill="%s" stroke="#14213D" stroke-width="3"/>' % (f(-w / 2), f(-h / 2), f(w), f(h), col) +
        '<rect x="-23" y="%s" width="32" height="8" fill="%s"/>' % (f(h / 2 - 6), col))
    tx_ = "".join(text(0, -h / 2 + 20 + size * 0.95 + i * size * 1.25, l, size, "#14213D", 700) for i, l in enumerate(lines))
    return g(body + tx_, T(x, y))



def smartphone_detail(ctx, t, P, age, rem):
    """Detailed editorial smartphone, lying on a surface or staged upright. x,y,scale,tilt,screen,notification."""
    x, y = _xy(P, t)
    scale = P.get("scale", t, 1.0)
    tilt = P.get("tilt", t, -7.0)
    screen = P.raw("screen", "social")
    notification = P.get("notification", t, 1.0)
    pulse = 0.5 + 0.5 * math.sin(t * 3.2)
    glow = 0.12 + 0.10 * pulse
    # Soft contact shadow, machined metal rim, glass, speaker/camera and readable UI.
    out = '<ellipse cx="0" cy="22" rx="126" ry="28" fill="#101827" opacity=".22"/>'
    out += '<g transform="rotate(%s)">' % f(tilt)
    out += '<rect x="-112" y="-292" width="224" height="292" rx="29" fill="#111827" stroke="#8C9AAE" stroke-width="8"/>'
    out += '<rect x="-103" y="-283" width="206" height="274" rx="23" fill="#050B16" stroke="#29384D" stroke-width="3"/>'
    out += '<rect x="-94" y="-270" width="188" height="248" rx="15" fill="#F3F6FB"/>'
    out += '<rect x="-94" y="-270" width="188" height="29" rx="13" fill="#17243A"/>'
    out += '<rect x="-17" y="-263" width="34" height="5" rx="2.5" fill="#8392A8"/>'
    out += '<circle cx="28" cy="-260" r="3" fill="#5D7899"/>'
    out += '<text x="-78" y="-249" font-size="8" font-weight="700" fill="#FFFFFF">9:41</text>'
    if screen == "social":
        out += '<circle cx="-67" cy="-215" r="12" fill="#E58B76"/><rect x="-48" y="-223" width="94" height="6" rx="3" fill="#27364B"/><rect x="-48" y="-212" width="65" height="4" rx="2" fill="#A8B4C4"/>'
        out += '<rect x="-80" y="-194" width="160" height="91" rx="8" fill="#D9E8F4"/>'
        out += '<circle cx="-27" cy="-156" r="25" fill="#E9B38F"/><path d="M-62 -120 Q-48 -159 -27 -130 Q-7 -160 9 -120Z" fill="#6E8DAB"/>'
        out += '<circle cx="39" cy="-167" r="18" fill="#E9C7A2"/><path d="M16 -140 Q34 -167 61 -137Z" fill="#6FA58A"/>'
        out += '<circle cx="-75" cy="-85" r="7" fill="#E66D78"/><rect x="-61" y="-89" width="116" height="5" rx="2" fill="#5B687B"/><rect x="-61" y="-78" width="83" height="4" rx="2" fill="#A8B4C4"/>'
        out += '<rect x="-78" y="-58" width="156" height="23" rx="6" fill="#E5EBF2"/>'
        out += '<circle cx="-62" cy="-46" r="5" fill="#E66D78"/><circle cx="-42" cy="-46" r="5" fill="#5D9BD1"/><circle cx="-22" cy="-46" r="5" fill="#E8B45F"/>'
    else:
        out += '<rect x="-78" y="-215" width="156" height="145" rx="9" fill="#FFFFFF" stroke="#D6DFEA" stroke-width="2"/>'
        out += '<circle cx="-53" cy="-185" r="12" fill="#7BAF9A"/><rect x="-32" y="-192" width="92" height="6" rx="3" fill="#34465E"/>'
        out += '<rect x="-60" y="-157" width="120" height="5" rx="2" fill="#B3BFCC"/><rect x="-60" y="-143" width="102" height="5" rx="2" fill="#B3BFCC"/>'
        out += '<rect x="-60" y="-123" width="120" height="38" rx="6" fill="#E6F0F8"/>'
    out += '<rect x="-94" y="-29" width="188" height="7" fill="#DCE3EC"/>'
    out += '<circle cx="-55" cy="-14" r="5" fill="#6F8DAF"/><circle cx="-18" cy="-14" r="5" fill="#6F8DAF"/><circle cx="19" cy="-14" r="5" fill="#6F8DAF"/><circle cx="56" cy="-14" r="5" fill="#6F8DAF"/>'
    out += '<circle cx="0" cy="9" r="5" fill="#536176"/>'
    if notification > 0:
        out += '<circle cx="78" cy="-228" r="%s" fill="#F05D67" opacity="%s"/>' % (f(7 + pulse * 2), f(notification))
        out += '<circle cx="78" cy="-228" r="13" fill="#F05D67" opacity="%s"/>' % f(glow * notification)
    out += '</g>'
    return g(out, T(x, y) + " " + S(scale))


def phone_charger(ctx, t, P, age, rem):
    """Phone connected by a visible cable to a wall plug, resting on a counter."""
    x, y = _xy(P, t)
    glow = 0.45 + 0.25 * math.sin(t * 3.0)
    counter = '<rect x="-210" y="-18" width="420" height="18" rx="6" fill="#8A6A52"/><rect x="-194" y="0" width="388" height="72" rx="4" fill="#6B4A3A"/>'
    phone = ('<rect x="-105" y="-92" width="72" height="112" rx="12" fill="#172033" stroke="#AAB7C8" stroke-width="5"/>'
             '<rect x="-97" y="-82" width="56" height="90" rx="6" fill="#8ED8F0"/>'
             '<circle cx="-69" cy="13" r="4" fill="#172033"/>'
             '<circle cx="-69" cy="-38" r="22" fill="#7BDFB5" opacity="%s"/>' % f(glow))
    cable = '<path d="M-33 -36 C10 -36 8 -112 70 -112 L112 -112" fill="none" stroke="#E9EDF2" stroke-width="7" stroke-linecap="round"/>'
    plug = '<path d="M112 -112 h18 v-26 h-18 v26 M118 -138 v-12 M126 -138 v-12" fill="none" stroke="#E9EDF2" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
    return g(counter + phone + cable + plug, T(x, y))


def icon_badge(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    r = P.get("size", t, 90)
    return g('<circle r="%s" fill="%s" opacity=".16"/>' % (f(r * 0.78), P.raw("color", BRAND["violet"])) +
             icon(P.raw("icon", "star"), P.raw("color", BRAND["violet"]), r), T(x, y + math.sin(t * 1.6) * 5))


def ripple(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    n, col, r = int(P.get("count", t, 3)), P.raw("color", BRAND["amber"]), P.get("radius", t, 220)
    out = ""
    for i in range(n):
        ph = ((t * 0.45) + i / n) % 1.0
        out += '<circle r="%s" fill="none" stroke="%s" stroke-width="%s" opacity="%s"/>' % (f(20 + ph * r), col, f(7 * (1 - ph) + 1), f(0.75 * (1 - ph)))
    return g(out, T(x, y))


def arrow(ctx, t, P, age, rem):
    """Animated pointer arrow drawn with a dashed path. P: from, to, color, t0, dur."""
    (x0, y0), (x1, y1) = P.raw("from", [0, 0]), P.raw("to", [200, 0])
    prog = EASE["inout"](clamp((age - P.get("t0", t, 0.0)) / max(0.05, P.get("dur", t, 0.8))))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - P.raw("curve", 60)
    col = P.raw("color", BRAND["coral"])
    ang = math.degrees(math.atan2(y1 - my, x1 - mx))
    head = g('<path d="M0 0 L-22 -12 L-22 12 Z" fill="%s"/>' % col, T(x1, y1) + " " + R(ang)) if prog > 0.97 else ""
    return ('<path d="M%s %s Q%s %s %s %s" pathLength="1" fill="none" stroke="%s" stroke-width="8" stroke-linecap="round" '
            'stroke-dasharray="1" stroke-dashoffset="%s"/>' % (f(x0), f(y0), f(mx), f(my), f(x1), f(y1), col, f(1 - prog)) + head)


def chain(ctx, t, P, age, rem):
    """Cause -> effect. P: nodes[{label, icon, color}], gap, t0, step. Vertical on portrait."""
    x, y = _xy(P, t)
    nodes = P.raw("nodes", [])
    n = len(nodes)
    gap = P.raw("gap", 210 if not ctx.portrait else 170)
    t0, step = P.get("t0", t, 0.0), P.get("step", t, 0.9)
    out, pos = "", []
    for i in range(n):
        o = (i - (n - 1) / 2) * gap
        pos.append((0, o) if ctx.portrait else (o, 0))
    for i in range(n - 1):
        (ax, ay), (bx, by) = pos[i], pos[i + 1]
        prog = EASE["inout"](clamp((age - t0 - i * step - 0.35) / 0.5))
        d = (ax, ay + 62, bx, by - 62) if ctx.portrait else (ax + 62, ay, bx - 62, by)
        out += ('<path d="M%s %s L%s %s" pathLength="1" stroke="#14213D" stroke-width="6" stroke-linecap="round" '
                'stroke-dasharray="1" stroke-dashoffset="%s" fill="none"/>' % (f(d[0]), f(d[1]), f(d[2]), f(d[3]), f(1 - prog)))
        if prog > 0.98:
            out += g('<path d="M0 0 L-16 -10 L-16 10 Z" fill="#14213D"/>', T(d[2], d[3]) + " " + R(90 if ctx.portrait else 0))
    for i, nd in enumerate(nodes):
        u = clamp((age - t0 - i * step) / 0.4)
        if u <= 0:
            continue
        col = nd.get("color", [BRAND["teal"], BRAND["amber"], BRAND["coral"], BRAND["violet"]][i % 4])
        px, py = pos[i]
        lab = wrap(nd.get("label", ""), 12)
        if ctx.portrait:  # labels beside the node so stacked nodes never collide
            labels = "".join(text(76, 8 + 26 * (j - (len(lab) - 1) / 2.0), l, 24, "#14213D", 800, anchor="start", stroke="#FFFFFF", sw=5) for j, l in enumerate(lab))
        else:
            labels = "".join(text(0, 86 + 24 * j, l, 22, "#14213D", 800) for j, l in enumerate(lab))
        out += g('<rect x="-58" y="-58" width="116" height="116" rx="26" fill="%s" stroke="#14213D" stroke-width="4"/>' % col +
                 icon(nd.get("icon", "star"), "#fff", 70) + labels, T(px, py) + " " + S(max(EASE["back"](u), 0.001)))
    return g(out, T(x, y))


def compare_orbs(ctx, t, P, age, rem):
    """Visual scale change: how big it feels vs how big it is. P: a{label,color}, b{...}, a_r, b_r."""
    x, y = _xy(P, t)
    out = ""
    for i, key in enumerate(("a", "b")):
        d = dict(P.raw(key, {}))
        r = P.get(key + "_r", t, d.get("r", 80))
        col = d.get("color", [BRAND["coral"], BRAND["teal"]][i])
        px = (-1 if i == 0 else 1) * (P.raw("gap", 150) if not ctx.portrait else 0)
        py = 0 if not ctx.portrait else (-1 if i == 0 else 1) * 150
        glow = rad(ctx, [(0, col, 0.9), (1, col, 0.55)])
        out += g('<circle r="%s" fill="%s" stroke="#14213D" stroke-width="4"/>' % (f(r), glow) +
                 text(0, r + 34, d.get("label", ""), 24, "#14213D", 800), T(px, py + math.sin(t * 1.2 + i) * 4))
    return g(out, T(x, y))


def particles(ctx, t, P, age, rem):
    x, y = _xy(P, t)
    n = int(P.get("count", t, 26))
    r = rng("part", P.raw("seed", 1))
    col, H = P.raw("color", "#FFFFFF"), P.raw("h", 700)
    out = ""
    for i in range(n):
        bx, by = (r.random() - .5) * P.raw("w", 1600), (r.random() - .5) * H
        sp, rd, ph = 0.2 + r.random() * 0.5, 2 + r.random() * 5, r.random() * 6.28
        out += '<circle cx="%s" cy="%s" r="%s" fill="%s" opacity="%s"/>' % (
            f(bx + math.sin(t * sp + ph) * 30), f(by - ((t * 14 * sp + ph * 40) % H) + H / 2 - 20), f(rd), col, f(0.25 + 0.35 * abs(math.sin(t * sp + ph))))
    return g(out, T(x, y))


def wallet(ctx, t, P, age, rem):
    """Story prop: leather wallet, with optional visible cash/card. P: x,y,w,h,color,opened,cash."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 190), P.get("h", t, 125)
    col = P.raw("color", "#6B4632")
    opened = clamp(P.get("opened", t, 0.0))
    flap_y = -h * (0.42 + 0.28 * opened)
    cash = ""
    if P.raw("cash", False):
        cash = ('<rect x="-52" y="-100" width="104" height="35" rx="4" fill="#7BDFB5" stroke="#285943" stroke-width="3"/>'
                '<path d="M-35 -83 H35" stroke="#285943" stroke-width="3"/>')
    body = ('<rect x="%s" y="%s" width="%s" height="%s" rx="18" fill="%s" stroke="#2B1D16" stroke-width="7"/>'
            '<path d="M%s %s Q0 %s %s %s" fill="none" stroke="#C99A6B" stroke-width="5" stroke-dasharray="8 8"/>'
            '<path d="M-%s -%s Q0 %s %s -%s L%s -%s Q0 %s -%s -%s Z" fill="%s" stroke="#2B1D16" stroke-width="6"/>'
            '<circle cx="0" cy="%s" r="10" fill="#E9C46A" stroke="#2B1D16" stroke-width="3"/>'
            % (f(-w/2), f(-h/2), f(w), f(h), col, f(-w/2+16), f(-h/2+18), f(-h/2+36), f(w/2-16), f(-h/2+18),
               f(w*.34), f(h*.5), f(flap_y), f(w*.34), f(h*.5), f(w*.34), f(h*.5), f(flap_y), f(w*.34), f(h*.5), col,
               f(flap_y + 4)) + cash)
    return g(body, T(x, y) + " " + S(P.get("scale", t, 1.0)))


def photo(ctx, t, P, age, rem):
    """Story prop: framed photograph of people. P: x,y,w,h,color,people."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 180), P.get("h", t, 145)
    frame = P.raw("color", "#8A6A52")
    people = max(1, min(3, int(P.get("people", t, 2))))
    art = '<rect x="%s" y="%s" width="%s" height="%s" rx="5" fill="#DCEBF7"/>' % (f(-w/2+12), f(-h/2+12), f(w-24), f(h-24))
    for i in range(people):
        px = (i - (people - 1)/2) * min(48, w/(people+1))
        art += '<circle cx="%s" cy="%s" r="16" fill="#D9A27A"/><path d="M%s %s Q%s %s %s %s Z" fill="%s"/>' % (
            f(px), f(-h*.12), f(px-24), f(h*.34), f(px), f(-h*.02), f(px+24), f(h*.34),
            ("#6C5CE7", "#16A3A0", "#FF6B6B")[i % 3])
    frame_svg = ('<rect x="%s" y="%s" width="%s" height="%s" rx="10" fill="%s" stroke="#2B3A55" stroke-width="7"/>'
                 % (f(-w/2), f(-h/2), f(w), f(h), frame))
    return g(frame_svg + art, T(x, y) + " " + S(P.get("scale", t, 1.0)))


def rain(ctx, t, P, age, rem):
    """Animated rain overlay. P: x,y,w,h,count,color,speed,seed."""
    x, y = _xy(P, t)
    w, h = P.raw("w", 1900), P.raw("h", 1100)
    n = max(1, min(220, int(P.get("count", t, 85))))
    speed = P.raw("speed", 520)
    col = P.raw("color", "#BFE6FF")
    r = rng("rain", P.raw("seed", 7))
    out = ""
    for i in range(n):
        bx, by = (r.random() - .5) * w, ((r.random() * h + t * speed) % h) - h/2
        ln = 18 + r.random() * 26
        out += '<path d="M%s %s l-10 %s" stroke="%s" stroke-width="3" stroke-linecap="round" opacity=".58"/>' % (
            f(bx), f(by), f(ln), col)
    return g(out, T(x, y))


def bus_stop(ctx, t, P, age, rem):
    """Story prop: roadside bus-stop sign and shelter. P: x,y,w,h,color."""
    x, y = _xy(P, t)
    w, h = P.get("w", t, 250), P.get("h", t, 300)
    col = P.raw("color", "#16A3A0")
    sign = ('<rect x="-42" y="%s" width="84" height="62" rx="8" fill="%s" stroke="#14213D" stroke-width="5"/>'
            '<rect x="-5" y="%s" width="10" height="%s" fill="#65758B"/>'
            '<path d="M-%s 0 H%s" stroke="#65758B" stroke-width="8"/>'
            % (f(-h), col, f(-h+62), f(h), f(w*.55), f(w*.55)))
    shelter = ('<path d="M-%s -40 V0 M%s -40 V0 M-%s -40 H%s" stroke="#65758B" stroke-width="9" fill="none"/>'
               '<path d="M-%s -40 L%s -92 H%s L%s -40 Z" fill="#BFE6FF" fill-opacity=".55" stroke="#65758B" stroke-width="7"/>'
               % (f(w*.55), f(w*.55), f(w*.55), f(w*.55), f(w*.55), f(-w*.55), f(w*.55), f(w*.55)))
    seat = '<rect x="-85" y="-92" width="170" height="12" rx="5" fill="#8A6A52"/><path d="M-70 -80 V0 M70 -80 V0" stroke="#65758B" stroke-width="8"/>'
    return g(sign + shelter + seat, T(x, y))


# name -> (fn, defaults)
PROPS = {
    "chair": (chair, dict(z=30)), "workstation": (workstation, dict(z=30)), "cafe_table": (cafe_table, dict(z=45)),
    "plant": (plant, dict(z=30)), "lamp": (lamp, dict(z=30)), "tree": (tree, dict(z=20)), "bench": (bench, dict(z=30)),
    "bookshelf": (bookshelf, dict(z=20)), "clock": (clock, dict(z=20)), "board": (board, dict(z=20)),
    "bus": (bus, dict(z=25)), "car": (car, dict(z=25)),
    "wallet": (wallet, dict(z=65, pop=True)), "photo": (photo, dict(z=65, pop=True)),
    "phone_charger": (phone_charger, dict(z=65, pop=True)),
    "smartphone_detail": (smartphone_detail, dict(z=66, pop=True)),
    "rain": (rain, dict(z=82)), "bus_stop": (bus_stop, dict(z=28)),
    "spotlight": (spotlight, dict(z=45)),
    "spotlight_dim": (lambda c, t, P, a, r: spotlight(c, t, P, a, r, "dim"), dict(z=90)),
    "eyes_watching": (eyes_watching, dict(z=60)), "watchers": (watchers, dict(z=35)),
    "mirror": (mirror, dict(z=28)), "door": (door, dict(z=22)),
    "thought_bubble": (thought_bubble, dict(z=70, pop=True)), "speech_bubble": (speech_bubble, dict(z=70, pop=True)),
    "icon_badge": (icon_badge, dict(z=65, pop=True)), "ripple": (ripple, dict(z=55)), "arrow": (arrow, dict(z=75)),
    "chain": (chain, dict(z=60)), "compare_orbs": (compare_orbs, dict(z=60, pop=True)), "particles": (particles, dict(z=10)),
    "asset": (render_asset, dict(z=65, pop=True)),
    "custom_svg": (render_custom_svg, dict(z=65, pop=True)),
}
