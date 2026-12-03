"""Articulated 2D character rig (stylised side/3-quarter view) built purely from SVG shapes.

Coordinates inside the rig are relative to the hip joint; angles are degrees, forward-positive
(0 = limb hangs straight down, +90 = pointing forward). The renderer pins the lowest foot to
y=0 automatically, so poses never float or sink.
"""
import math

from .palette import LOOKS
from .util import T, R, S, g, f, shade, rng

NEUTRAL = dict(lean=0, head_tilt=0, head_turn=0.35,
               l_sh=4, l_el=8, r_sh=-4, r_el=8,            # l = far side, r = near side
               l_hip=7, l_kn=0, r_hip=-7, r_kn=0,
               brow=0, brow_tilt=0, mouth=0.3, open=0, eyes=1, px=0.3, py=0,
               bob=0, sweat=0, blush=0)

POSES = {
    "stand": {},
    "sit": dict(l_hip=86, l_kn=-86, r_hip=90, r_kn=-90, l_sh=22, l_el=72, r_sh=28, r_el=76, lean=2),
    "type": dict(l_sh=48, l_el=62, r_sh=54, r_el=58, head_tilt=5, py=0.3, mouth=0.1),
    "think": dict(r_sh=40, r_el=150, l_sh=22, l_el=104, head_tilt=-5, brow=0.15, brow_tilt=0.35,
                  mouth=-0.05, px=0.7, py=-0.6),
    "worry": dict(lean=5, head_tilt=9, brow=0.1, brow_tilt=1.0, mouth=-0.65, open=0.1, sweat=1,
                  r_sh=26, r_el=112, l_sh=20, l_el=108, py=0.5, px=0.1, eyes=1.08),
    "sad": dict(lean=7, head_tilt=11, brow_tilt=0.9, mouth=-0.8, eyes=0.82, py=0.8, px=0.1,
                l_sh=2, r_sh=-2),
    "smile": dict(mouth=0.95, open=0.25, blush=0.35, brow=0.25, head_tilt=-2),
    "surprised": dict(lean=-6, head_tilt=-4, brow=1.0, mouth=-0.1, open=0.85, eyes=1.22,
                      r_sh=58, r_el=24, l_sh=36, l_el=18, px=0.2),
    "confident": dict(lean=-2, head_tilt=-4, mouth=0.75, brow=0.15, brow_tilt=-0.2,
                      r_sh=-35, r_el=63, l_sh=-14, l_el=24, px=0.5),
    "point": dict(r_sh=86, r_el=8, mouth=0.35, brow=0.2, px=0.9),
    "embarrassed": dict(r_sh=150, r_el=90, blush=0.85, sweat=1, head_tilt=5, mouth=0.1, brow_tilt=0.6,
                        px=-0.3, py=0.3),
    "shrug": dict(r_sh=18, r_el=70, l_sh=12, l_el=66, head_tilt=-6, mouth=-0.2, brow=0.4),
    "phone": dict(r_sh=46, r_el=100, l_sh=6, l_el=10, head_tilt=12, py=0.9, px=0.2, mouth=0.15, lean=3),
    "hands_up": dict(r_sh=120, r_el=30, l_sh=108, l_el=26, brow=0.6, open=0.4, mouth=0.1),
    "sleep": dict(lean=8, head_tilt=18, brow_tilt=0.8, mouth=0.05, eyes=0.12, r_sh=18, r_el=92, l_sh=12, l_el=88, py=0.4),
}


def _dynamic(name, t, speed=1.0):
    """Time-driven poses: returns overrides for time t."""
    if name == "cook":
        p = t * 2 * math.pi * 1.7 * speed
        return dict(r_sh=42 + 24 * math.sin(p), r_el=78 + 28 * math.sin(p + 1.1), l_sh=38 + 22 * math.sin(p + 2.0), l_el=72 + 24 * math.sin(p + 3.1), lean=4 + 2 * math.sin(p), head_tilt=5 * math.sin(p * .5), py=-0.2)
    if name == "walk":
        p = t * 2 * math.pi * 0.95 * speed
        s, c = math.sin(p), math.cos(p)
        return dict(r_hip=27 * s, l_hip=-27 * s,
                    r_kn=-34 * max(0.0, c), l_kn=-34 * max(0.0, -c),
                    r_sh=-24 * s, l_sh=24 * s, r_el=14 + 8 * max(0, -s), l_el=14 + 8 * max(0, s),
                    lean=3, bob=-3.5 * abs(c))
    if name == "wave":
        return dict(r_sh=150, r_el=24 + 22 * math.sin(t * 9), mouth=0.9, open=0.2, brow=0.3)
    if name == "talk":
        a = abs(math.sin(t * 9.5)) * (0.55 + 0.45 * math.sin(t * 3.1) ** 2)
        return dict(open=a * 0.7, mouth=0.25, head_tilt=1.5 * math.sin(t * 2.3))
    if name == "gesture":
        return dict(r_sh=40 + 12 * math.sin(t * 2.6), r_el=60 + 14 * math.sin(t * 2.6 + 1),
                    l_sh=14 + 6 * math.sin(t * 2.1), l_el=40)
    return None


def pose_dict(spec, t):
    """'sit+think+talk' -> merged param dict at time t. A dict is merged on top of NEUTRAL."""
    p = dict(NEUTRAL)
    if isinstance(spec, dict):
        p.update(spec)
        return p
    for part in str(spec).split("+"):
        part = part.strip()
        speed = 1.0
        if ":" in part:
            part, sp = part.split(":")
            speed = float(sp)
        if part in POSES:
            p.update(POSES[part])
        else:
            d = _dynamic(part, t, speed)
            if d is None:
                raise ValueError("unknown pose %r" % part)
            p.update(d)
    return p


def hand_pos(p, rotate=True):
    """Near-hand position relative to the hip (forward kinematics), used for held props."""
    a1, a2 = math.radians(p["r_sh"]), math.radians(p["r_sh"] + p["r_el"])
    x = 4 + 66 * math.sin(a1) + 62 * math.sin(a2)
    y = -120 + 66 * math.cos(a1) + 62 * math.cos(a2)
    if not rotate:
        return x, y
    th = math.radians(p["lean"])
    return x * math.cos(th) - y * math.sin(th), x * math.sin(th) + y * math.cos(th)


def _phone(t):
    glow = 0.55 + 0.25 * math.sin(t * 3)
    return ('<g transform="rotate(-18)"><rect x="-9" y="-16" width="18" height="32" rx="4" fill="#1b1f2a"/>'
            '<rect x="-7" y="-13" width="14" height="26" rx="2" fill="#8ECAE6" opacity="%s"/></g>' % f(glow))


def _cup(t):
    return ('<rect x="-9" y="-13" width="18" height="24" rx="4" fill="#fff"/>'
            '<rect x="-9" y="-4" width="18" height="6" fill="#FFB703"/>'
            '<path d="M9 -8 q9 2 0 12" fill="none" stroke="#fff" stroke-width="3"/>')


def _book(t):
    return ('<g transform="rotate(-12)"><rect x="-16" y="-12" width="32" height="24" rx="2" fill="#6C5CE7"/>'
            '<rect x="-14" y="-10" width="28" height="20" fill="#fff" opacity=".9"/></g>')


HOLD = {"phone": _phone, "cup": _cup, "book": _book}


def blend(a, b, u):
    return {k: a[k] + (b[k] - a[k]) * u for k in a}


def foot_drop(p):
    d = []
    for hip, kn in ((p["l_hip"], p["l_kn"]), (p["r_hip"], p["r_kn"])):
        a, b = math.radians(hip), math.radians(hip + kn)
        d.append(74 * math.cos(a) + 86 * math.cos(b))
    return max(d)


# ------------------------------------------------------------------ parts
def _arm(L, sh, el, x, far):
    sk = shade(L["skin"], -0.12) if far else L["skin"]
    sl = shade(L["shirt"], -0.2) if far else L["shirt"]
    cuff = shade(L["shirt"], -0.3)
    return g(
        '<rect x="-10" y="-8" width="20" height="76" rx="10" fill="%s"/>' % sl +
        g('<rect x="-8.5" y="-6" width="17" height="66" rx="8.5" fill="%s"/>' % sk +
          '<rect x="-9.5" y="-7" width="19" height="15" rx="7" fill="%s"/>' % (shade(cuff, -0.1) if far else cuff) +
          '<circle cx="0" cy="62" r="10.5" fill="%s"/>' % sk, T(0, 66) + " " + R(-el)),
        T(x, -120) + " " + R(-sh))


def _leg(L, hip, kn, x, far):
    pants = shade(L["pants"], -0.22) if far else L["pants"]
    shoe = shade(L["shoe"], -0.15) if far else L["shoe"]
    return g(
        '<rect x="-14" y="-6" width="28" height="82" rx="13" fill="%s"/>' % pants +
        g('<path d="M-12 -4 L12 -4 L10 70 L-10 70 Z" fill="%s"/>' % pants +
          '<circle cx="0" cy="-1" r="12.5" fill="%s"/>' % pants +
          '<path d="M-11 64 L11 64 Q12 76 31 80 Q37 82 37 86 L-12 86 Z" fill="%s"/>' % shoe +
          '<rect x="-12" y="82" width="49" height="4" rx="2" fill="%s"/>' % shade(L["shoe"], -0.35),
          T(0, 74) + " " + R(-kn)),
        T(x, 0) + " " + R(-hip))


def _torso(L):
    s, sd = L["shirt"], shade(L["shirt"], -0.22)
    return (
        '<rect x="-31" y="-8" width="62" height="30" rx="13" fill="%s"/>' % L["pants"] +
        '<path d="M-31 -112 Q-37 -126 -20 -129 L20 -129 Q37 -126 33 -110 L37 -22 Q38 8 24 10 L-24 10 '
        'Q-40 8 -37 -22 Z" fill="%s"/>' % s +
        '<path d="M-37 -22 Q-40 8 -24 10 L24 10 Q38 8 37 -22 L37 -10 Q36 14 22 14 L-22 14 Q-38 14 -37 -10 Z" '
        'fill="%s"/>' % sd +
        '<path d="M-14 -129 Q0 -112 14 -129 Z" fill="%s"/>' % sd +
        '<circle cx="14" cy="-84" r="9" fill="#fff" opacity=".92"/>'
        '<path d="M9.5 -88 L12 -80 L14 -86 L16 -80 L18.5 -88" fill="none" stroke="%s" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/>' % L["shirt"]
    )


def _hair_back(L):
    h, st = L["hair"], L["hair_style"]
    if st == "bald":
        return ""
    out = '<ellipse cx="-5" cy="-8" rx="42" ry="44" fill="%s"/>' % h
    if st == "long":
        out += '<path d="M-47 -10 C-56 40 -46 84 -28 90 L24 90 C42 62 42 20 40 -10 Z" fill="%s"/>' % h
    if st == "bun":
        out += '<circle cx="-18" cy="-56" r="19" fill="%s"/>' % h
    return out


def _hair_front(L):
    h, st = L["hair"], L["hair_style"]
    if st == "bald":
        return ""
    if st == "curly":
        r = rng("curly", h)
        pts = [(-36, -22), (-30, -38), (-16, -49), (0, -52), (16, -49), (30, -38), (38, -22), (-42, -6)]
        return "".join('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(x), f(y), f(14 + r.random() * 3), h)
                       for x, y in pts)
    return ('<path d="M-44 -6 C-50 -46 -26 -58 4 -56 C34 -56 52 -38 44 -4 C40 -22 28 -34 6 -34 '
            'C-14 -34 -30 -28 -44 -6 Z" fill="%s"/>' % h)


def _blink(t, seed):
    period = 3.7
    ph = (t + seed * 1.37) % period
    return 1 - math.sin(math.pi * ph / 0.16) if ph < 0.16 else 1.0


def _head(L, p, t, seed):
    turn = p["head_turn"]
    cx = turn * 11
    ink = shade(L["hair"], -0.2)
    blink = _blink(t, seed)
    eo = max(0.06, min(1.25, p["eyes"] * blink))
    eyes = ""
    for i, ex in enumerate((-16, 16)):
        x = ex + cx * (0.85 if i == 0 else 1.1)
        ry = 9.5 * eo
        pr = min(4.8, ry * 0.9)
        px = max(-3.5, min(3.5, p["px"] * 3.5))
        py = max(-(ry - pr), min(ry - pr, p["py"] * 4))
        eyes += ('<ellipse cx="%s" cy="-3" rx="9" ry="%s" fill="#fff"/>' % (f(x), f(ry)) +
                 '<circle cx="%s" cy="%s" r="%s" fill="#1d1a22"/>' % (f(x + px), f(-3 + py), f(pr)) +
                 ('<circle cx="%s" cy="%s" r="1.3" fill="#fff"/>' % (f(x + px + 1.4), f(-3 + py - 1.4))
                  if eo > 0.35 else ""))
    if L["glasses"]:
        eyes += ('<circle cx="%s" cy="-3" r="14" fill="#fff" opacity=".10" stroke="#222" stroke-width="2.6"/>' % f(-16 + cx * .85) +
                 '<circle cx="%s" cy="-3" r="14" fill="#fff" opacity=".10" stroke="#222" stroke-width="2.6"/>' % f(16 + cx * 1.1) +
                 '<path d="M%s -5 Q%s -9 %s -5" fill="none" stroke="#222" stroke-width="2.4"/>' % (f(-2 + cx), f(cx + 7), f(12 + cx)))
    # brows: raise lifts both; tilt>0 lifts inner ends (worry), tilt<0 lowers them (determined)
    by = -25 - p["brow"] * 8
    tl = p["brow_tilt"]
    brows = ""
    for side in (0, 1):
        if side == 0:
            x1, y1, x2, y2 = -28 + cx * .85, by + 3 * tl, -5 + cx * .95, by - 7 * tl
        else:
            x1, y1, x2, y2 = 5 + cx * 1.0, by - 7 * tl, 28 + cx * 1.1, by + 3 * tl
        brows += ('<path d="M%s %s L%s %s" stroke="%s" stroke-width="4.6" stroke-linecap="round"/>'
                  % (f(x1), f(y1), f(x2), f(y2), ink))
    c, o = p["mouth"], p["open"]
    my = 25
    if o < 0.05:
        mouth = ('<path d="M%s %s Q%s %s %s %s" fill="none" stroke="#5a2a2a" stroke-width="3.6" '
                 'stroke-linecap="round"/>' % (f(cx - 13), f(my - c * 2), f(cx), f(my + c * 14), f(cx + 13), f(my - c * 2)))
    else:
        mouth = ('<path d="M%s %s Q%s %s %s %s Q%s %s %s %s Z" fill="#4a1c1c"/>'
                 % (f(cx - 13), f(my - c * 2), f(cx), f(my + c * 10), f(cx + 13), f(my - c * 2),
                    f(cx), f(my + c * 10 + o * 28), f(cx - 13), f(my - c * 2)) +
                 '<ellipse cx="%s" cy="%s" rx="6" ry="%s" fill="#d96b6b" opacity=".9"/>' % (f(cx), f(my + 6 + o * 9), f(2 + o * 3)))
    nose = '<path d="M%s 4 Q%s 13 %s 15" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % (
        f(cx + 3), f(cx + 10), f(cx + 2), shade(L["skin"], -0.28))
    blush = ""
    if p["blush"] > 0.02:
        blush = ('<ellipse cx="%s" cy="14" rx="9" ry="5.5" fill="#ff6b6b" opacity="%s"/>'
                 '<ellipse cx="%s" cy="14" rx="9" ry="5.5" fill="#ff6b6b" opacity="%s"/>'
                 % (f(cx - 24), f(p["blush"] * .45), f(cx + 24), f(p["blush"] * .45)))
    sweat = ""
    if p["sweat"] > 0.02:
        drip = (t * 14 + seed * 3) % 22
        sweat = ('<path d="M44 %s q-6 10 0 14 q6 -4 0 -14 Z" fill="#8ECAE6" opacity="%s"/>'
                 % (f(-30 + drip), f(p["sweat"] * (1 - drip / 26))))
    return (
        '<ellipse cx="-39" cy="6" rx="8" ry="10" fill="%s"/>' % shade(L["skin"], -0.18) +
        _hair_back(L) +
        '<ellipse cx="0" cy="0" rx="41" ry="45" fill="%s"/>' % L["skin"] +
        '<path d="M-30 30 Q0 52 30 30 Q0 46 -30 30 Z" fill="%s" opacity=".35"/>' % shade(L["skin"], -0.3) +
        blush + eyes + brows + nose + mouth + _hair_front(L) +
        (('<path d="M-31 17 Q-20 10 -10 18 Q0 23 10 18 Q20 10 31 17 Q23 33 10 29 Q0 26 -10 29 Q-23 33 -31 17Z" fill="%s"/>' % shade(L["hair"], -0.08))
         if L.get("facial_hair") == "moustache" else "") +
        (('<path d="M-31 8 Q-23 14 -30 19 M31 8 Q23 14 30 19 M-26 28 Q-19 31 -13 28 M26 28 Q19 31 13 28" fill="none" stroke="%s" stroke-width="2.2" stroke-linecap="round"/>' % shade(L["skin"], -0.28))
         if L.get("age") == "elderly" else "") + sweat)



def _head_side(L, p, t, seed):
    """Right-facing profile with a single eye and projecting nose."""
    h = L["hair"]
    eye = ('<ellipse cx="13" cy="-5" rx="5.5" ry="7" fill="#fff"/><circle cx="15" cy="%s" r="3.2" fill="#1d1a22"/>' % f(-5 + p["py"] * 2))
    mouth = '<path d="M8 26 Q18 31 27 25" fill="none" stroke="#5a2a2a" stroke-width="3.5" stroke-linecap="round"/>'
    if p["open"] > .08:
        mouth += '<ellipse cx="19" cy="27" rx="6" ry="%s" fill="#4a1c1c"/>' % f(3 + p["open"] * 7)
    hair = "" if L["hair_style"] == "bald" else '<path d="M-39 8 Q-52 -48 -7 -54 Q37 -61 43 -14 Q25 -34 8 -34 Q-16 -36 -39 8Z" fill="%s"/>' % h
    if L["hair_style"] == "curly":
        hair += "".join('<circle cx="%s" cy="%s" r="13" fill="%s"/>' % (f(x), f(y), h) for x, y in [(-30,-28),(-14,-48),(8,-51),(29,-36)])
    return ('<ellipse cx="-39" cy="6" rx="8" ry="10" fill="%s"/>' % shade(L["skin"],-.18) +
            '<ellipse cx="0" cy="0" rx="39" ry="45" fill="%s"/>' % L["skin"] +
            '<path d="M25 -1 Q45 7 29 17 Q24 19 23 12" fill="%s"/>' % shade(L["skin"],-.15) +
            eye + '<path d="M29 2 Q47 9 33 14" fill="none" stroke="%s" stroke-width="3"/>' % shade(L["skin"],-.28) +
            mouth + hair +
            (('<path d="M-8 18 Q0 11 8 18 Q17 24 25 18" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % shade(L["hair"], -0.08))
             if L.get("facial_hair") == "moustache" else "") +
            (('<path d="M-28 10 L-19 15 M-27 20 L-18 23" stroke="%s" stroke-width="2" opacity=".8"/>' % shade(L["skin"], -0.28))
             if L.get("age") == "elderly" else ""))


def _head_back(L):
    """Rear-facing head with hair silhouette and no visible face."""
    h = L["hair"]
    hair = "" if L["hair_style"] == "bald" else '<path d="M-42 20 Q-55 -49 -10 -55 Q42 -58 44 18 L35 39 Q0 53 -35 39Z" fill="%s"/>' % h
    if L["hair_style"] == "long":
        hair += '<path d="M-42 0 Q-50 42 -30 65 L30 65 Q50 42 42 0Z" fill="%s"/>' % h
    if L["hair_style"] == "bun":
        hair += '<circle cx="0" cy="-48" r="18" fill="%s"/>' % h
    return ('<ellipse cx="-41" cy="8" rx="8" ry="11" fill="%s"/>' % shade(L["skin"],-.18) +
            '<ellipse cx="41" cy="8" rx="8" ry="11" fill="%s"/>' % shade(L["skin"],-.18) +
            '<ellipse cx="0" cy="0" rx="41" ry="45" fill="%s"/>' % L["skin"] + hair)

def draw_character(look, pose, t, x=0, y=0, flip=1, scale=1.0, seed=0, alpha=1.0, shadow=True, hold=None, view='front'):
    """Render one character. `look` is a LOOKS key or a dict; `pose` a merged param dict."""
    L = dict(LOOKS[look]) if isinstance(look, str) else dict(look)
    p = dict(pose) if view == "three_quarter" else pose
    if view == "three_quarter":
        p["head_turn"] = max(p.get("head_turn", 0.35), 0.85)
    hip_y = -foot_drop(p) + p["bob"]
    breath = 0.012 * math.sin(t * 2.1 + seed)
    sway = 0.8 * math.sin(t * 0.8 + seed)
    head_fn = _head_side if view == "side" else _head_back if view == "back" else _head
    head = g(head_fn(L, p, t, seed) if view != "back" else _head_back(L), T(0, -130) + " " + R(p["head_tilt"] + sway) + " " + T(0, -62) + " " + S(1.12))
    neck = '<rect x="-11" y="-146" width="22" height="26" rx="8" fill="%s"/>' % shade(L["skin"], -0.18)
    held = ""
    if hold:
        hx, hy = hand_pos(p, rotate=False)
        held = g(HOLD[hold](t), T(hx, hy))
    upper = (_arm(L, p["l_sh"], p["l_el"], -3, True) + neck + _torso(L) + head +
             _arm(L, p["r_sh"], p["r_el"], 4, False) + held)
    body = (_leg(L, p["l_hip"], p["l_kn"], -4, True) +
            g(upper, R(p["lean"]) + " " + S(1, 1 + breath)) +
            _leg(L, p["r_hip"], p["r_kn"], 5, False))
    sc = scale * L.get("scale", 1.0)
    sh = ('<ellipse cx="6" cy="2" rx="64" ry="9" fill="#000" opacity=".18"/>' if shadow else "")
    inner = sh + g(body, T(0, hip_y))
    return g(inner, T(x, y) + " " + S(flip * sc, sc), opacity=(None if alpha >= 0.999 else f(alpha)))
