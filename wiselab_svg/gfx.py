"""Shared drawing helpers: gradients, text, icons."""
from .util import f, esc, g, T, R, S

FONT = "Inter, 'Segoe UI', 'Helvetica Neue', Arial, 'DejaVu Sans', sans-serif"


def _stops(stops):
    return "".join('<stop offset="%s" stop-color="%s"%s/>' % (f(s[0]), s[1], (' stop-opacity="%s"' % f(s[2])) if len(s) > 2 else "")
                   for s in stops)


def lin(ctx, stops, x1=0, y1=0, x2=0, y2=1, user=False):
    i = ctx.uid("lg")
    ctx.defs.append('<linearGradient id="%s" x1="%s" y1="%s" x2="%s" y2="%s"%s>%s</linearGradient>'
                    % (i, f(x1), f(y1), f(x2), f(y2), ' gradientUnits="userSpaceOnUse"' if user else "", _stops(stops)))
    return "url(#%s)" % i


def rad(ctx, stops, cx=0.5, cy=0.5, r=0.5, user=False):
    i = ctx.uid("rg")
    ctx.defs.append('<radialGradient id="%s" cx="%s" cy="%s" r="%s"%s>%s</radialGradient>'
                    % (i, f(cx), f(cy), f(r), ' gradientUnits="userSpaceOnUse"' if user else "", _stops(stops)))
    return "url(#%s)" % i


def blur_filter(ctx, std, big=False):
    i = ctx.uid("bf")
    region = ' filterUnits="userSpaceOnUse" x="-4000" y="-2000" width="8000" height="6000"' if big else ' x="-30%" y="-30%" width="160%" height="160%"'
    ctx.defs.append('<filter id="%s"%s><feGaussianBlur stdDeviation="%s"/></filter>' % (i, region, f(std)))
    return "url(#%s)" % i


def text(x, y, s, size=40, fill="#14213D", weight=800, anchor="middle", stroke=None, sw=0, opacity=None, spacing=None):
    a = ""
    if stroke:
        a += ' stroke="%s" stroke-width="%s" stroke-linejoin="round" paint-order="stroke"' % (stroke, f(sw))
    if opacity is not None:
        a += ' opacity="%s"' % f(opacity)
    if spacing:
        a += ' letter-spacing="%s"' % f(spacing)
    return ('<text x="%s" y="%s" font-family="%s" font-size="%s" font-weight="%s" fill="%s" text-anchor="%s"%s>%s</text>'
            % (f(x), f(y), FONT, f(size), weight, fill, anchor, a, esc(s)))


def tw(s, size):
    """Rough text width for layout (no font metrics available without assets)."""
    return len(s) * size * 0.58


def wrap(s, n):
    words, lines, cur = str(s).split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= n:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _ln(d, c, w=7):
    return '<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>' % (d, c, w)


def icon(name, color="#14213D", size=100, bg=None):
    """Icons drawn in a 100x100 box centred on the origin."""
    c = color
    I = {
        "question": _ln("M-18 -18 Q-18 -40 0 -40 Q20 -40 20 -22 Q20 -8 4 -2 Q0 1 0 12", c) + '<circle cx="0" cy="32" r="5.5" fill="%s"/>' % c,
        "exclaim": _ln("M0 -38 L0 8", c, 9) + '<circle cx="0" cy="30" r="6" fill="%s"/>' % c,
        "heart": '<path d="M0 36 C-52 0 -34 -42 0 -16 C34 -42 52 0 0 36 Z" fill="%s"/>' % c,
        "warning": _ln("M0 -38 L42 32 L-42 32 Z", c) + _ln("M0 -10 V8", c, 6) + '<circle cx="0" cy="21" r="3.5" fill="%s"/>' % c,
        "clock": '<circle cx="0" cy="0" r="36" fill="none" stroke="%s" stroke-width="7"/>' % c + _ln("M0 -20 V0 L16 9", c, 6),
        "bulb": '<circle cx="0" cy="-8" r="25" fill="none" stroke="%s" stroke-width="7"/>' % c + _ln("M-12 24 H12 M-9 34 H9", c, 7)
                + _ln("M0 -52 V-46 M-38 -34 L-33 -29 M38 -34 L33 -29", c, 5),
        "eye": _ln("M-44 0 Q0 -40 44 0 Q0 40 -44 0 Z", c, 6) + '<circle cx="0" cy="0" r="13" fill="%s"/>' % c,
        "x": _ln("M-26 -26 L26 26 M26 -26 L-26 26", c, 10),
        "check": _ln("M-28 2 L-8 22 L30 -22", c, 10),
        "people": '<circle cx="-16" cy="-18" r="12" fill="%s"/><circle cx="20" cy="-14" r="10" fill="%s" opacity=".7"/>' % (c, c)
                  + '<path d="M-38 34 Q-38 4 -16 4 Q6 4 6 34 Z" fill="%s"/><path d="M8 34 Q8 10 24 10 Q42 10 42 34 Z" fill="%s" opacity=".7"/>' % (c, c),
        "brain": '<path d="M-30 2 C-42 -26 -12 -42 0 -28 C12 -42 42 -26 30 2 C42 22 12 40 0 28 C-12 40 -42 22 -30 2 Z" fill="none" stroke="%s" stroke-width="6" stroke-linejoin="round"/>' % c
                 + _ln("M0 -26 V28 M-14 -8 Q-4 -4 0 -10 M14 6 Q4 10 0 4", c, 4.5),
        "magnifier": '<circle cx="-8" cy="-8" r="26" fill="none" stroke="%s" stroke-width="8"/>' % c + _ln("M12 12 L40 40", c, 10),
        "star": '<path d="M0 -38 L11 -12 L40 -10 L18 8 L25 36 L0 21 L-25 36 L-18 8 L-40 -10 L-11 -12 Z" fill="%s"/>' % c,
        "phone": '<rect x="-20" y="-38" width="40" height="76" rx="8" fill="none" stroke="%s" stroke-width="7"/>' % c + _ln("M-6 28 H6", c, 5),
        "tshirt": '<path d="M-20 -34 L-44 -18 L-34 0 L-22 -6 L-22 34 L22 34 L22 -6 L34 0 L44 -18 L20 -34 Q0 -22 -20 -34 Z" fill="%s"/>' % c,
        "spark": _ln("M0 -40 L6 -6 L40 0 L6 6 L0 40 L-6 6 L-40 0 L-6 -6 Z", c, 4),
    }
    body = I.get(name, I["question"])
    plate = '<circle cx="0" cy="0" r="58" fill="%s"/>' % bg if bg else ""
    return g(plate + body, S(size / 100.0))
