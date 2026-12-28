"""Project / Scene model, camera, layering, transitions and the frame renderer."""
import copy
import json
import math
from dataclasses import dataclass

from . import overlay
from .backgrounds import BACKGROUNDS
from .character import draw_character, pose_dict, blend, apply_actions, ACTION_TYPES, hand_pos, foot_drop
from .gfx import rad
from .palette import LOOKS, mood as get_mood
from .props import PROPS
from .asset_library import sanitize_custom_background
from .util import f, g, T, S, EASE, Track, Params, clamp, is_keyframes, resolve, rng

FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
ANIMATION_STYLES = {
    "vector_cinematic", "parallax_2_5d", "comic_panels",
    "motion_graphics", "object_macro", "atmospheric_cinema",
}
SPREAD_SCALAR_KEYS = ("target_x", "source_x")
SPREAD_POINT_KEYS = ("target", "source", "from", "to")


@dataclass
class Viewport:
    x: float
    y: float
    w: float
    h: float

    @property
    def base(self):
        return self.h / 1000.0

    @property
    def portrait(self):
        return self.w < self.h

    @property
    def spread(self):
        """Horizontal compression of authored x positions: 1.0 landscape, ~0.56 on 9:16."""
        return min(1.0, (self.w / self.base / 2) / 500.0)


class Ctx:
    """Per-frame context: unique ids, collected <defs>, viewport flags."""

    def __init__(self):
        self.defs, self.n, self.portrait = [], 0, False

    def uid(self, p):
        self.n += 1
        return "wl%s%d" % (p, self.n)


class PlanError(ValueError):
    pass


def _sx(v, s):
    if is_keyframes(v):
        return [[k[0], (k[1] * s if isinstance(k[1], (int, float)) else k[1])] + list(k[2:]) for k in v]
    return v * s if isinstance(v, (int, float)) else v


def spread_params(d, s):
    if s == 1.0:
        return d
    d = dict(d)
    for k in ("x",) + SPREAD_SCALAR_KEYS:
        if k in d:
            d[k] = _sx(d[k], s)
    for k in SPREAD_POINT_KEYS:
        if k in d and isinstance(d[k], (list, tuple)) and len(d[k]) == 2 and not is_keyframes(d[k]):
            d[k] = [d[k][0] * s, d[k][1]]
    if "xs" in d:
        d["xs"] = [x * s for x in d["xs"]]
    if "area" in d:
        a = d["area"]
        d["area"] = [a[0] * s, a[1], a[2] * s, a[3]]
    if "focus" in d:
        d["focus"] = d["focus"] * s
    return d


class Actor:
    def __init__(self, d):
        self.d = d
        self.id = d.get("id", "actor")
        self.look = d.get("look", "leo")
        if isinstance(self.look, str) and self.look not in LOOKS:
            raise PlanError("unknown look %r" % self.look)
        self.keys = sorted(([float(k[0]), k[1], float(k[2]) if len(k) > 2 else 0.5] for k in d.get("poses", [[0, "stand"]])), key=lambda k: k[0])
        for k in self.keys:
            pose_dict(k[1], 0.0)  # validates the spec
        self.actions = sorted(d.get("actions", []), key=lambda a: float(a.get("start", a.get("at", 0))))
        for action in self.actions:
            if action.get("type") not in ACTION_TYPES:
                raise PlanError("unknown character action %r" % action.get("type"))
            if float(action.get("duration", 0.45)) <= 0:
                raise PlanError("character action duration must be positive")

    def for_portrait(self, portrait):
        """Actor with the optional "portrait": {...} overrides applied (cached)."""
        if not portrait or "portrait" not in self.d:
            return self
        if not hasattr(self, "_pv"):
            self._pv = Actor({**{k: v for k, v in self.d.items() if k != "portrait"}, **self.d["portrait"]})
        return self._pv

    def _base_pose(self, t):
        ks = self.keys
        cur = None
        for i, k in enumerate(ks):
            if k[0] <= t:
                cur = i
        if cur is None:
            return pose_dict(ks[0][1], t)
        k = ks[cur]
        now = pose_dict(k[1], t)
        if cur == 0:
            return now
        u = (t - k[0]) / max(k[2], 1e-6)
        if u >= 1:
            return now
        return blend(pose_dict(ks[cur - 1][1], t), now, EASE["inout"](clamp(u)))

    def pose(self, t, s=1.0):
        p = self._base_pose(t)
        if not self.actions:
            return p
        scale = resolve(self.d.get("scale", 1.0), t) * (LOOKS[self.look].get("scale", 1.0) if isinstance(self.look, str) else self.look.get("scale", 1.0))
        actions = []
        for action in self.actions:
            item = dict(action)
            if isinstance(item.get("target"), (list, tuple)) and len(item["target"]) == 2:
                item["target"] = [float(item["target"][0]) * s, item["target"][1]]
            actions.append(item)
        seed = self.d.get("seed", int(rng(self.id).random() * 100))
        breath = 0.012 * math.sin(t * 2.1 + seed)
        return apply_actions(p, actions, t, root_x=self.x_at(t, s),
                             root_y=resolve(self.d.get("y", 720), t), flip=self.flip_at(t),
                             scale=scale, breath=breath)

    def hand_world(self, t, s=1.0, hand="right"):
        """World-space hand anchor for a prop attached to this actor."""
        pose = self.pose(t, s)
        scale = resolve(self.d.get("scale", 1.0), t) * (LOOKS[self.look].get("scale", 1.0) if isinstance(self.look, str) else self.look.get("scale", 1.0))
        flip = self.flip_at(t)
        hip_y = -foot_drop(pose) + pose.get("bob", 0.0)
        seed = self.d.get("seed", int(rng(self.id).random() * 100))
        breath = 0.012 * math.sin(t * 2.1 + seed)
        hx, hy = hand_pos(pose, hand=hand, breath=breath)
        return (self.x_at(t, s) + flip * scale * hx,
                resolve(self.d.get("y", 720), t) + scale * (hip_y + hy))

    def x_at(self, t, s):
        return resolve(_sx(self.d.get("x", 0), s), t)

    def flip_at(self, t):
        x = self.d.get("x", 0)
        base = resolve(self.d.get("flip", 1), t)
        if not (is_keyframes(x) and self.d.get("auto_face", True)):
            return base
        direction = base
        for k0, k1 in zip(x, x[1:]):
            if k0[0] <= t and abs(k1[1] - k0[1]) > 1e-6:
                direction = 1 if k1[1] > k0[1] else -1
        return direction


def _fade(show, t, default_dur=0.25):
    if not show:
        return 1.0, t, 1e9
    a = show[0]
    b = show[1] if len(show) > 1 and show[1] is not None else None
    if t < a - 1e-9 or (b is not None and t > b + 1e-9):
        return 0.0, t - a, 0.0
    age = t - a
    rem = (b - t) if b is not None else 1e9
    return clamp(age / default_dur) * clamp(rem / default_dur), age, rem


class Scene:
    def __init__(self, d, index=0):
        self.d = d
        self.id = d.get("id", "scene%d" % index)
        self.animation_style = d.get("animation_style", "vector_cinematic")
        if self.animation_style not in ANIMATION_STYLES:
            raise PlanError("unknown animation_style %r" % self.animation_style)
        self.start = float(d["start"])
        self.end = float(d["end"]) if "end" in d else self.start + float(d["duration"])
        if self.end <= self.start:
            raise PlanError("scene %s has non-positive duration" % self.id)
        self.bg = d.get("background", "abstract")
        if self.bg not in BACKGROUNDS:
            raise PlanError("unknown background %r" % self.bg)
        self.mood = d.get("mood", "day")
        self.custom_background = None
        if d.get("custom_background"):
            try:
                self.custom_background = sanitize_custom_background(d["custom_background"])
            except ValueError as exc:
                raise PlanError("scene %s has invalid custom background: %s" % (self.id, exc)) from exc
        self.actors = [Actor(a) for a in d.get("actors", [])]
        self.props = d.get("props", [])
        for p in self.props:
            if p.get("type") not in PROPS:
                raise PlanError("unknown prop type %r" % p.get("type"))
        self.terms = d.get("terms", [])
        self.transition = d.get("transition", {"type": "fade", "duration": 0.5})
        self.split = d.get("split")
        self.children = [Scene(dict(c, start=self.start, end=self.end, id=self.id + "_" + k), index)
                         for k, c in sorted((self.split or {}).items()) if k in ("a", "b")]

    @property
    def duration(self):
        return self.end - self.start

    def camera(self, t, vp):
        s = vp.spread
        c = self.d.get("camera", {"preset": "push_in"})
        dur = self.duration
        if "keys" in c:
            keys = [[k[0], (k[1][0] * s, k[1][1], k[1][2])] + list(k[2:]) for k in c["keys"]]
            cx, cy, z = Track(keys, "sine").at(t)
        else:
            p = c.get("preset", "push_in")
            u = EASE["sine"](clamp(t / dur))
            cx, cy, z = 0.0, 500.0, 1.0
            if p in ("push_in", "dolly_in"):
                z = 1.0 + (float(c.get("zoom", 1.09)) - 1.0) * u
            elif p in ("pull_out", "dolly_out"):
                z = float(c.get("from_zoom", 1.14)) - (float(c.get("from_zoom", 1.14)) - 1.0) * u
            elif p in ("pan_left", "truck_left"):
                cx = (float(c.get("travel", 110)) - 2 * float(c.get("travel", 110)) * u) * s
            elif p in ("pan_right", "truck_right"):
                cx = (-float(c.get("travel", 110)) + 2 * float(c.get("travel", 110)) * u) * s
            elif p == "crane_up":
                cy = 500 + float(c.get("travel", 90)) * u
            elif p == "crane_down":
                cy = 500 - float(c.get("travel", 90)) * u
            elif p in ("focus", "rack_focus"):
                act = next((a for a in self.actors if a.id == c.get("actor")), None)
                target = c.get("target")
                if isinstance(target, (list, tuple)) and len(target) == 2:
                    ax, ay = float(target[0]) * s, float(target[1])
                else:
                    ax = act.for_portrait(vp.portrait).x_at(t, s) if act else 0
                    ay = 380 if act else 500
                zz = float(c.get("zoom", 1.3))
                k = EASE["sine"](clamp(t / min(float(c.get("ramp", 1.2)), dur)))
                z = 1.0 + (zz - 1.0) * k
                cx, cy = ax * 0.85 * k, 500 + (ay - 500) * k
            elif p == "wide_hold":
                z = float(c.get("zoom", 0.92))
            elif p == "hold":
                z = float(c.get("zoom", 1.0))
            else:
                raise PlanError("unknown camera preset %r" % p)
        # Shake is opt-in and amplitude-controlled. Stable frames are the default.
        shake = c.get("shake", 0)
        shake = 1.0 if shake is True else 0.0 if shake is False else max(0.0, min(1.0, float(shake)))
        if shake:
            cx += math.sin(t * 0.37) * 3 * shake * s
            cy += math.cos(t * 0.29) * 2 * shake
        return cx, cy, z

    def _layer_tf(self, d, cam, vp):
        cx, cy, z = cam
        # Depth-aware zoom: distant layers move/scale less; foreground layers move/scale more.
        # This gives the flat-vector artwork a restrained 2.5D parallax feel without 3D rendering.
        depth_zoom = max(0.65, min(1.65, 1.0 + (z - 1.0) * d))
        return "%s %s %s" % (T(vp.x + vp.w / 2, vp.y + vp.h / 2), S(vp.base * depth_zoom), T(-cx * d, -(500 + (cy - 500) * d)))

    def render(self, ctx, t, vp):
        """Scene-local time t -> svg fragment filling viewport vp."""
        if self.children:
            return self._render_split(ctx, t, vp)
        prev_portrait, ctx.portrait = ctx.portrait, vp.portrait
        m = get_mood(self.mood)
        s = vp.spread
        cam = self.camera(t, vp)
        # A validated AI-authored environment replaces the stock backdrop for this shot.
        # It stays on the distant parallax plane; actors and props remain independently animated.
        layers = ([(0.88, self.custom_background)] if self.custom_background else
                  sorted(BACKGROUNDS[self.bg](ctx, t, m), key=lambda l: l[0]))
        out = "".join(g(svg, self._layer_tf(d, cam, vp)) for d, svg in layers if d < 1.0)
        ents = []
        for i, p in enumerate(self.props):
            fn, defaults = PROPS[p["type"]]
            prop_z = p.get("z", defaults.get("z", 40))
            if p.get("attach_to"):
                prop_z = max(prop_z, 55)  # held items render above the actor's hand
            ents.append((prop_z, i, "prop", p, fn, defaults))
        for i, a in enumerate(self.actors):
            ents.append((a.d.get("z", 50), 100 + i, "actor", a, None, {}))
        ents.sort(key=lambda e: (e[0], e[1]))
        world = "".join(svg for d, svg in layers if d == 1.0)
        for z, _, kind, obj, fn, defaults in ents:
            if kind == "prop":
                if vp.portrait and "portrait" in obj:
                    obj = {**{k: v for k, v in obj.items() if k != "portrait"}, **obj["portrait"]}
                world += self._render_prop(ctx, t, obj, fn, defaults, s, {a.id: a.for_portrait(vp.portrait) for a in self.actors})
            else:
                world += self._render_actor(ctx, t, obj.for_portrait(vp.portrait), s)
        out += g(world, self._layer_tf(1.0, cam, vp))
        out += "".join(g(svg, self._layer_tf(d, cam, vp)) for d, svg in layers if d > 1.0)
        out += self._grade(ctx, m, vp)
        for tm in self.terms:
            out += overlay.term(tm, t, vp)
        ctx.portrait = prev_portrait
        return out

    def render_layers(self, ctx, t, vp):
        """Render a normal scene into transparent background/midground/foreground SVG planes.

        Camera movement remains the existing authored camera movement. The later raster
        compositor adds only restrained differential drift between these depth planes.
        """
        if self.children:
            return {"back": "", "mid": self.render(ctx, t, vp), "front": ""}
        prev_portrait, ctx.portrait = ctx.portrait, vp.portrait
        m = get_mood(self.mood)
        s = vp.spread
        cam = self.camera(t, vp)
        layers = ([(0.88, self.custom_background)] if self.custom_background else
                  sorted(BACKGROUNDS[self.bg](ctx, t, m), key=lambda l: l[0]))
        back = "".join(g(svg, self._layer_tf(d, cam, vp)) for d, svg in layers if d < 1.0)
        mid = "".join(g(svg, self._layer_tf(d, cam, vp)) for d, svg in layers if d == 1.0)
        front = "".join(g(svg, self._layer_tf(d, cam, vp)) for d, svg in layers if d > 1.0)

        ents = []
        for i, p in enumerate(self.props):
            fn, defaults = PROPS[p["type"]]
            prop_z = p.get("z", defaults.get("z", 40))
            if p.get("attach_to"):
                prop_z = max(prop_z, 55)
            ents.append((prop_z, i, "prop", p, fn, defaults))
        for i, a in enumerate(self.actors):
            ents.append((a.d.get("z", 50), 100 + i, "actor", a, None, {}))
        ents.sort(key=lambda e: (e[0], e[1]))
        actors = {a.id: a.for_portrait(vp.portrait) for a in self.actors}
        for z, _, kind, obj, fn, defaults in ents:
            if kind == "prop":
                item = obj
                if vp.portrait and "portrait" in item:
                    item = {**{k: v for k, v in item.items() if k != "portrait"}, **item["portrait"]}
                rendered = self._render_prop(ctx, t, item, fn, defaults, s, actors)
            else:
                rendered = self._render_actor(ctx, t, obj.for_portrait(vp.portrait), s)
            if z >= 70:
                front += rendered
            else:
                mid += rendered

        front += self._grade(ctx, m, vp)
        for tm in self.terms:
            front += overlay.term(tm, t, vp)
        ctx.portrait = prev_portrait
        return {"back": back, "mid": mid, "front": front}

    def _render_prop(self, ctx, t, p, fn, defaults, s, actors=None):
        fade, age, rem = _fade(p.get("show"), t)
        if fade <= 0:
            return ""
        raw = {k: v for k, v in p.items()
               if k not in ("type", "show", "z", "pop", "attach_to", "attach_hand",
                            "attach_window", "attach_offset", "release_to")}
        data = spread_params(raw, s)
        attached = (actors or {}).get(p.get("attach_to"))
        if attached:
            hand = p.get("attach_hand", "right")
            window = p.get("attach_window", [0, None])
            attach_start = float(window[0]) if isinstance(window, (list, tuple)) and window else 0.0
            attach_end = (float(window[1]) if isinstance(window, (list, tuple)) and len(window) > 1
                          and window[1] is not None else None)
            offset = p.get("attach_offset", [0, 0])
            ox = float(offset[0]) * s if isinstance(offset, (list, tuple)) else 0.0
            oy = float(offset[1]) if isinstance(offset, (list, tuple)) else 0.0

            def hand_at(tm):
                hx, hy = attached.hand_world(tm, s, hand)
                return hx + ox, hy + oy

            if t >= attach_start:
                hx, hy = hand_at(min(t, attach_end) if attach_end is not None else t)
                blend_time = max(0.05, float(p.get("attach_blend", 0.22)))
                if t < attach_start + blend_time:
                    base_x = resolve(_sx(p.get("x", 0), s), attach_start)
                    base_y = resolve(p.get("y", 720), attach_start)
                    u = EASE["inout"](clamp((t - attach_start) / blend_time))
                    hx, hy = base_x + (hx - base_x) * u, base_y + (hy - base_y) * u
                if attach_end is not None and t > attach_end:
                    release_to = p.get("release_to")
                    if isinstance(release_to, (list, tuple)) and len(release_to) == 2:
                        rx, ry = float(release_to[0]) * s, float(release_to[1])
                        u = EASE["out"](clamp((t - attach_end) / blend_time))
                        hx, hy = hx + (rx - hx) * u, hy + (ry - hy) * u
                data["x"], data["y"] = hx, hy
        params = Params(data)
        svg = fn(ctx, t, params, age, rem)
        if p.get("pop", defaults.get("pop", False)):
            u = EASE["back"](clamp(age / 0.4))
            x, y = params.get("x", t, 0), params.get("y", t, 720)
            svg = g(svg, T(x, y) + " " + S(max(u, 0.001)) + " " + T(-x, -y))
        return g(svg, opacity=None if fade >= 0.999 else f(fade))

    def _render_actor(self, ctx, t, a, s):
        fade, age, rem = _fade(a.d.get("show"), t)
        if fade <= 0:
            return ""
        seed = a.d.get("seed", int(rng(a.id).random() * 100))
        return draw_character(a.look, a.pose(t, s), t, x=a.x_at(t, s), y=resolve(a.d.get("y", 720), t), flip=a.flip_at(t),
                              scale=resolve(a.d.get("scale", 1.0), t), seed=seed, alpha=fade, hold=a.d.get("hold"),
                              view=resolve(a.d.get("view", "front"), t))

    def _grade(self, ctx, m, vp):
        out = ""
        if m["tint_op"] > 0:
            out += '<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s"/>' % (f(vp.x), f(vp.y), f(vp.w), f(vp.h), m["tint"], f(m["tint_op"]))
        v = rad(ctx, [(0.55, "#000", 0), (1, "#000", 0.38)], 0.5, 0.5, 0.75)
        return out + '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (f(vp.x), f(vp.y), f(vp.w), f(vp.h), v)

    def _render_split(self, ctx, t, vp):
        wide = vp.w >= vp.h
        a_vp = Viewport(vp.x, vp.y, vp.w / 2, vp.h) if wide else Viewport(vp.x, vp.y, vp.w, vp.h / 2)
        b_vp = Viewport(vp.x + vp.w / 2, vp.y, vp.w / 2, vp.h) if wide else Viewport(vp.x, vp.y + vp.h / 2, vp.w, vp.h / 2)
        out = ""
        for ch, sub in zip(self.children, (a_vp, b_vp)):
            cid = ctx.uid("clip")
            ctx.defs.append('<clipPath id="%s"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath>' % (cid, f(sub.x), f(sub.y), f(sub.w), f(sub.h)))
            inner = ch.render(ctx, t, sub)
            if ch.d.get("label"):
                inner += overlay.label(ch.d["label"], sub)
            out += g(inner, clip_path="url(#%s)" % cid)
        if wide:
            out += '<rect x="%s" y="%s" width="8" height="%s" fill="#fff"/>' % (f(vp.x + vp.w / 2 - 4), f(vp.y), f(vp.h))
        else:
            out += '<rect x="%s" y="%s" width="%s" height="8" fill="#fff"/>' % (f(vp.x), f(vp.y + vp.h / 2 - 4), f(vp.w))
        return out


class Project:
    def __init__(self, plan):
        plan = copy.deepcopy(plan)
        self.plan = plan
        fmt = plan.get("format", "16:9")
        if fmt not in FORMATS:
            raise PlanError("format must be one of %s" % list(FORMATS))
        self.format = fmt
        self.w, self.h = FORMATS[fmt]
        self.fps = int(plan.get("fps", 30))
        self.cues = plan.get("cues", [])
        raw = sorted(plan.get("scenes", []), key=lambda s: s["start"])
        if not raw:
            raise PlanError("plan has no scenes")
        # close timing gaps so no frame is ever blank: each scene extends to the next one's start
        for a, b in zip(raw, raw[1:]):
            if "end" not in a or a["end"] < b["start"]:
                a["end"] = b["start"]
            a.pop("duration", None)
        self.scenes = [Scene(s, i) for i, s in enumerate(raw)]
        for a, b in zip(self.scenes, self.scenes[1:]):
            if a.end > b.start + 1e-6:
                raise PlanError("scenes %s and %s overlap" % (a.id, b.id))
        self.duration = float(plan.get("duration", self.scenes[-1].end))
        self.vp = Viewport(0, 0, self.w, self.h)

    @classmethod
    def from_file(cls, path):
        with open(path, "r", encoding="utf-8") as fh:
            return cls(json.load(fh))

    @property
    def safe_zone(self):
        """Rectangle (x, y, w, h) clear of platform UI; captions live below it."""
        if self.format == "9:16":
            return (self.w * 0.06, self.h * 0.08, self.w * 0.78, self.h * 0.60)
        return (self.w * 0.05, self.h * 0.06, self.w * 0.90, self.h * 0.74)

    def frame_count(self, fps=None):
        return int(math.ceil(self.duration * (fps or self.fps)))

    def _scene_at(self, T_):
        for i, s in enumerate(self.scenes):
            if T_ < s.end:
                return i
        return len(self.scenes) - 1

    @property
    def animation_styles(self):
        return {scene.animation_style for scene in self.scenes}

    def style_spans(self, style):
        """Absolute time spans for scenes assigned to a visual treatment."""
        return [(scene.start, scene.end) for scene in self.scenes
                if scene.animation_style == style]


    def svg_at(self, T_, captions=False):
        """Deterministic SVG document for absolute time T_ (seconds)."""
        T_ = max(0.0, T_)
        ctx = Ctx()
        vp = self.vp
        i = self._scene_at(T_)
        a = self.scenes[i]
        nxt = self.scenes[i + 1] if i + 1 < len(self.scenes) else None
        prv = self.scenes[i - 1] if i > 0 else None
        d_n = float(a.transition.get("duration", 0.5)) if nxt else 0.0
        d_p = float(prv.transition.get("duration", 0.5)) if prv else 0.0
        if nxt and d_n > 0 and T_ >= a.end - d_n / 2:
            body = self._transition(ctx, a, nxt, T_, a.end, d_n, a.transition)
        elif prv and d_p > 0 and T_ < a.start + d_p / 2:
            body = self._transition(ctx, prv, a, T_, a.start, d_p, prv.transition)
        else:
            body = a.render(ctx, T_ - a.start, vp)
        if captions and self.cues:
            body += overlay.captions(self.cues, T_, vp)
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">'
                '<defs>%s</defs><rect width="%d" height="%d" fill="#0E1424"/>%s</svg>'
                % (self.w, self.h, self.w, self.h, "".join(ctx.defs), self.w, self.h, body))

    def svg_layers_at(self, T_, captions=False):
        """Return transparent back/mid/front SVG documents for hybrid raster compositing.

        Transitions and split-screen scenes deliberately stay as one complete midplane
        frame; ordinary 2.5D scenes expose their authored depth groups.
        """
        T_ = max(0.0, T_)
        i = self._scene_at(T_)
        scene = self.scenes[i]
        nxt = self.scenes[i + 1] if i + 1 < len(self.scenes) else None
        prv = self.scenes[i - 1] if i > 0 else None
        d_n = float(scene.transition.get("duration", 0.5)) if nxt else 0.0
        d_p = float(prv.transition.get("duration", 0.5)) if prv else 0.0
        in_transition = bool(
            (nxt and d_n > 0 and T_ >= scene.end - d_n / 2) or
            (prv and d_p > 0 and T_ < scene.start + d_p / 2)
        )
        if in_transition or scene.children or scene.animation_style != "parallax_2_5d":
            body = self.svg_at(T_, captions)
            blank = self._svg_layer_document("")
            return {
                "back": blank,
                "mid": self._svg_layer_document(body, full_document=True),
                "front": blank,
            }

        ctx = Ctx()
        fragments = scene.render_layers(ctx, T_ - scene.start, self.vp)
        if captions and self.cues:
            fragments["front"] += overlay.captions(self.cues, T_, self.vp)
        return {
            key: self._svg_layer_document(value, ctx.defs)
            for key, value in fragments.items()
        }

    def _svg_layer_document(self, body, defs=None, full_document=False):
        if full_document:
            return body
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">'
            '<defs>%s</defs>%s</svg>'
            % (self.w, self.h, self.w, self.h, "".join(defs or []), body)
        )

    def svg_for_frame(self, n, fps=None, captions=False):
        return self.svg_at(n / float(fps or self.fps), captions)

    def _transition(self, ctx, A, B, T_, boundary, dur, tr):
        u = EASE["inout"](clamp((T_ - (boundary - dur / 2)) / dur))
        vp = self.vp
        kind = tr.get("type", "fade")
        a = A.render(ctx, T_ - A.start, vp)
        b = B.render(ctx, T_ - B.start, vp)
        if kind == "slide":
            return g(a, T(-u * vp.w, 0)) + g(b, T((1 - u) * vp.w, 0))
        if kind == "zoom":
            return b + g(a, T(vp.w / 2, vp.h / 2) + " " + S(1 + u * 0.5) + " " + T(-vp.w / 2, -vp.h / 2), opacity=f(1 - u))
        if kind in ("iris", "wipe"):
            cid = ctx.uid("tr")
            if kind == "iris":
                cx, cy = tr.get("center", [0.5, 0.55])
                shape = '<circle cx="%s" cy="%s" r="%s"/>' % (f(cx * vp.w), f(cy * vp.h), f(max(u * math.hypot(vp.w, vp.h), 0.01)))
            else:
                shape = '<rect x="0" y="0" width="%s" height="%s"/>' % (f(max(u * vp.w, 0.01)), f(vp.h))
            ctx.defs.append('<clipPath id="%s">%s</clipPath>' % (cid, shape))
            return a + g(b, clip_path="url(#%s)" % cid)
        return a + g(b, opacity=f(u))  # fade
