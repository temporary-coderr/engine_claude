"""Screen-space overlays: animated key terms, split labels and (opt-in) captions."""
from .gfx import text, tw, wrap, FONT
from .palette import BRAND
from .util import f, g, T, S, EASE, clamp, esc

POS_Y = {"top": 0.085, "upper": 0.17, "mid": 0.46, "lower": 0.60}


def term(spec, t, vp):
    """Animated key-term pill. spec: text, at, until, pos, color, sub. t is scene-local."""
    a = float(spec["at"])
    b = float(spec.get("until", a + 3.0))
    if t < a or t > b + 0.3:
        return ""
    age = t - a
    fade = clamp((b + 0.3 - t) / 0.3)
    u = EASE["back"](clamp(age / 0.45))
    size = min(vp.w * 0.058, 72)
    lines = wrap(spec["text"], max(6, int(vp.w * 0.78 / (size * 0.6))))
    w = max(tw(l, size) for l in lines) + size * 1.3
    h = len(lines) * size * 1.18 + size * 0.55
    col = spec.get("color", BRAND["amber"])
    cx, cy = vp.x + vp.w / 2, vp.y + vp.h * POS_Y.get(spec.get("pos", "top"), 0.13)
    ul = EASE["inout"](clamp((age - 0.3) / 0.6))
    body = ('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#000" opacity=".25" transform="translate(0 7)"/>' % (f(-w / 2), f(-h / 2), f(w), f(h), f(size * 0.4)) +
            '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (f(-w / 2), f(-h / 2), f(w), f(h), f(size * 0.4), col) +
            "".join(text(0, -h / 2 + size * 0.28 + size * 0.88 + i * size * 1.18, l, size, BRAND["ink"], 900) for i, l in enumerate(lines)) +
            '<rect x="%s" y="%s" width="%s" height="6" rx="3" fill="%s" opacity=".35"/>' % (f(-w / 2 + size * .45), f(h / 2 - size * .3), f((w - size * .9) * ul), BRAND["ink"]))
    if spec.get("sub"):
        body += text(0, h / 2 + size * 0.62, spec["sub"], size * 0.42, "#FFFFFF", 700, stroke="#14213D", sw=size * 0.12)
    return g(body, T(cx, cy + (1 - u) * -36) + " " + S(max(u, 0.001)), opacity=f(fade))


def label(txt, vp, color="#FFFFFF", where="top"):
    size = min(vp.w * 0.034, 40)
    w = len(txt) * size * 0.6 + size
    x, y = vp.x + vp.w / 2, vp.y + (size * 1.8 if where == "top" else vp.h - size * 1.2)
    return g('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#14213D"/>' % (f(-w / 2), f(-size * 0.95), f(w), f(size * 1.5), f(size * .5)) +
             text(0, size * 0.18, txt, size, color, 800), T(x, y))


def captions(cues, T_abs, vp, accent=BRAND["amber"]):
    """Opt-in preview captions (the production pipeline normally burns its own).
    cue: {start, end, text, words?:[{w,s,e}]}. Max two lines, bottom safe zone."""
    cue = next((c for c in cues if c["start"] <= T_abs < c["end"]), None)
    if not cue:
        return ""
    size = min(vp.w * 0.042, 54) if vp.w < vp.h else 50
    maxc = max(10, int(vp.w * 0.84 / (size * 0.58)))
    words = cue.get("words") or [{"w": w, "s": None, "e": None} for w in cue["text"].split()]
    lines, cur = [], []
    for w in words:
        trial = " ".join(x["w"] for x in cur + [w])
        if len(trial) > maxc and cur:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    pages = [lines[i:i + 2] for i in range(0, len(lines), 2)]
    prog = (T_abs - cue["start"]) / max(1e-6, cue["end"] - cue["start"])
    page = pages[min(len(pages) - 1, int(prog * len(pages)))]
    line_h = size * 1.22
    panel_h = len(page) * line_h + size * 0.72
    panel_w = vp.w * (0.90 if vp.w < vp.h else 0.86)
    cx = vp.x + vp.w / 2
    y0 = vp.y + vp.h * (0.765 if vp.w < vp.h else 0.875) - (len(page) - 1) * line_h * 0.5
    out = ('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#07111F" opacity=".78" '
           'stroke="#FFFFFF" stroke-opacity=".12" stroke-width="2"/>'
           % (f(cx - panel_w / 2), f(y0 - size * 0.82), f(panel_w), f(panel_h), f(size * 0.28)))
    for li, ln in enumerate(page):
        spans = []
        for wi, w in enumerate(ln):
            on = w["s"] is not None and w["s"] <= T_abs < (w["e"] or w["s"] + 0.3)
            prefix = "&#160;" if wi else ""
            spans.append('%s<tspan fill="%s">%s</tspan>' % (prefix, accent if on else "#FFFFFF", esc(w["w"])))
        out += ('<text x="%s" y="%s" font-family="%s" font-size="%s" font-weight="800" text-anchor="middle" '
                'stroke="#0B1020" stroke-width="%s" stroke-linejoin="round" paint-order="stroke">%s</text>'
                % (f(cx), f(y0 + li * line_h), FONT, f(size), f(size * 0.12), "".join(spans)))
    return out
