"""Deterministic helpers: easing, keyframe tracks, number formatting, seeded RNG."""
import math
import random
import zlib


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def lerp(a, b, u):
    return a + (b - a) * u


def f(x):
    """Format a number for SVG output. Refuses NaN/inf so bad maths can never reach a frame."""
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("non-finite number in SVG output")
    s = "%.2f" % x
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def rng(*parts):
    """Seeded RNG that is stable across processes (unlike hash())."""
    return random.Random(zlib.crc32("|".join(str(p) for p in parts).encode()))


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def mix_color(a, b, u):
    """Blend two #rrggbb colours."""
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(int(round(lerp(x, y, u))) for x, y in zip(ca, cb))


def shade(c, amt):
    """amt<0 darkens, amt>0 lightens."""
    return mix_color(c, "#000000", -amt) if amt < 0 else mix_color(c, "#ffffff", amt)


# ---------------------------------------------------------------- easing
def _in(u): return u * u * u
def _out(u): return 1 - (1 - u) ** 3
def _inout(u): return 4 * u * u * u if u < 0.5 else 1 - ((-2 * u + 2) ** 3) / 2
def _sine(u): return -(math.cos(math.pi * u) - 1) / 2
def _back(u):
    c1, c3 = 1.2, 2.2  # gentle overshoot - use sparingly
    return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2


EASE = {
    "linear": lambda u: u, "in": _in, "out": _out, "inout": _inout,
    "sine": _sine, "back": _back, "hold": lambda u: 1.0 if u >= 1 else 0.0,
}


def mix(a, b, u):
    if isinstance(a, (list, tuple)):
        return tuple(mix(x, y, u) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * u
    return a if u < 1 else b


class Track:
    """Keyframes [(t, value[, ease]), ...]. Value at t is clamped outside the key range.
    The ease on a key shapes the segment that *arrives* at that key."""

    def __init__(self, keys, ease="inout"):
        ks = []
        for k in keys:
            ks.append((float(k[0]), k[1], k[2] if len(k) > 2 else ease))
        ks.sort(key=lambda k: k[0])
        if not ks:
            raise ValueError("Track needs at least one key")
        self.keys = ks

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][1]
        if t >= ks[-1][0]:
            return ks[-1][1]
        for i in range(1, len(ks)):
            if t <= ks[i][0]:
                t0, v0, _ = ks[i - 1]
                t1, v1, e = ks[i]
                u = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
                return mix(v0, v1, EASE[e](u))
        return ks[-1][1]


def is_keyframes(v):
    return (isinstance(v, (list, tuple)) and len(v) > 0
            and all(isinstance(k, (list, tuple)) and len(k) >= 2
                    and isinstance(k[0], (int, float)) for k in v))


def resolve(v, t):
    """Constant, or keyframe list [[t, value], ...] sampled at t."""
    return Track(v).at(t) if is_keyframes(v) else v


class Params:
    """Prop/actor parameter bag. Numeric values may be constants or keyframe lists."""

    def __init__(self, d):
        self.d = dict(d or {})

    def get(self, key, t, default=None):
        return resolve(self.d.get(key, default), t)

    def raw(self, key, default=None):
        return self.d.get(key, default)


# ---------------------------------------------------------------- transform helpers
def T(x, y=0):
    return "translate(%s %s)" % (f(x), f(y))


def R(a, cx=None, cy=None):
    return "rotate(%s)" % f(a) if cx is None else "rotate(%s %s %s)" % (f(a), f(cx), f(cy))


def S(sx, sy=None):
    return "scale(%s %s)" % (f(sx), f(sx if sy is None else sy))


def g(content, transform=None, **attrs):
    a = "".join(' %s="%s"' % (k.replace("_", "-"), v) for k, v in attrs.items() if v is not None)
    if transform:
        a = ' transform="%s"' % transform + a
    return "<g%s>%s</g>" % (a, content)
