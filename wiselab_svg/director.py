"""Narration -> scene plan. Rule-based and deterministic: every visual is chosen because the sentence
names the concept (no random decoration). Hand-edit the resulting JSON freely; the engine only needs the plan."""
import re

WPS = 2.6  # words/second, used only when no timings are supplied

TERMS = ["spotlight effect", "illusion of transparency", "self-consciousness", "cognitive bias", "confirmation bias",
         "imposter syndrome", "impostor syndrome", "dunning-kruger effect", "halo effect", "anchoring bias", "social comparison",
         "fear of judgment", "overthinking", "rumination", "self-esteem", "self-perception", "social anxiety", "anxiety",
         "procrastination", "motivation", "empathy", "perception", "attention", "memory", "habit", "stress"]

LOCATIONS = [
    ("hospital", r"\b(hospital|clinic|doctor|physician|nurse|patient|medical appointment|recovery room)\b"),
    ("gym", r"\b(gym|workout|workouts|exercise|training|weights|treadmill|fitness)\b"),
    ("library", r"\b(library|bookshelf|reading room|study hall|research archive)\b"),
    ("store", r"\b(store|shop|supermarket|grocery|checkout|cashier|shopping aisle)\b"),
    ("living_room", r"\b(living room|family room|sofa|couch|fireplace|family at home)\b"),
    ("bus_interior", r"\b(inside the bus|on the bus|bus ride|bus interior|bus seats)\b"),
    ("office", r"\b(office|work|boss|meeting|colleague|coworker|presentation|desk|job)\b"),
    ("classroom", r"\b(class|classroom|school|teacher|student|lecture|exam)\b"),
    ("cafe", r"\b(caf[eé]|restaurant|dinner|lunch|waiter)\b"),
    ("park", r"\b(park|outside|nature|jog|run|garden|fresh air)\b"),
    ("street", r"\b(street|road|commute|bus|train|subway|traffic|crosswalk|highway)\b"),
    ("social", r"\b(party|gathering|crowd|audience|friends|strangers|room full|social)\b"),
    ("bedroom", r"\b(bed|bedroom|sleep|night|morning|home|alone)\b"),
]
EMOTIONS = [
    ("embarrassed", r"embarrass|awkward|shy|blush|cringe|humiliat"),
    ("worry", r"anxi|nervous|worr|afraid|fear|stress|panic|dread|overwhelm"),
    ("surprised", r"surpris|shock|suddenly|unexpected|realiz|discover"),
    ("sad", r"\bsad|lonely|depress|down\b|hurt|grief|upset"),
    ("smile", r"happy|joy|glad|laugh|smile|relie|calm"),
    ("confident", r"confiden|proud|strong|brave|empower|self-assur"),
    ("think", r"think|wonder|curious|question|consider"),
]
CONCEPTS = [
    ("spotlight", r"spotlight|everyone (is |was |were )?(looking|watching|noticing|staring)|people (are |were )?(watching|noticing|looking|staring)|notice (us|me|you|it)|star(e|es|ed|ing)\b|center of attention|self-conscious|walked into a room"),
    ("mirror", r"mirror|reflection|self-image|self image|how (we|i|you) look|appearance|see (ourselves|myself|yourself)"),
    ("memory", r"memor(y|ies)|remember|recall|childhood|the past|flashback|nostalg"),
    ("compare", r"compar|versus|\bvs\b|whereas|in reality|but actually|the truth is|on the other hand|in fact"),
    ("scale", r"overestimat|exaggerat|magnif|tiny|\bsmall\b|huge|bigger|out of proportion|underestimat"),
    ("cause", r"because|leads? to|causes?|results? in|therefore|\bthen\b"),
    ("thinking", r"\bthink|thought|overthink|wonder|imagine|assum|believ|\bmind\b|ruminat"),
]
CAMERAS = ["wide_hold", "push_in", "pull_out", "truck_left", "rack_focus", "crane_up", "truck_right", "hold"]
TRANSITIONS = ["fade", "slide", "iris", "wipe", "fade", "zoom"]
LEO_X = [-140, 120, -60, 160, 0, -180]
ICONS = ["bulb", "brain", "heart", "warning", "people", "eye"]


def _first(rules, text, default=None):
    low = text.lower()
    for name, rx in rules:
        if re.search(rx, low):
            return name
    return default


def _segments(narration, total=None):
    if isinstance(narration, str):
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", narration.strip()) if s.strip()]
        t, segs = 0.0, []
        for s in sents:
            d = len(s.split()) / WPS + 0.25
            segs.append({"text": s, "start": t, "end": t + d})
            t += d
        if total and segs:
            k = total / segs[-1]["end"]
            for s in segs:
                s["start"] *= k
                s["end"] *= k
        return segs
    return [dict(s) for s in narration]


def _group(segs, lo=3.0, hi=7.5):
    out, cur = [], None
    for s in segs:
        if cur is None:
            cur = dict(s)
        elif (cur["end"] - cur["start"]) < lo and (s["end"] - cur["start"]) <= hi:
            cur["text"] += " " + s["text"]
            cur["end"] = s["end"]
        else:
            out.append(cur)
            cur = dict(s)
    if cur:
        out.append(cur)
    return out


def _terms(text, d):
    low = text.lower()
    callouts = [
        (r"\$\s*900|nine hundred", "$900 SAVED"),
        (r"\$\s*3,?600|three thousand six hundred", "$3,600/YEAR"),
        (r"\$\s*6,?000|six thousand", "$6,000/YEAR"),
        (r"\$\s*210\s*k|210,?000|two hundred ten thousand", "$210K BY 35"),
        (r"five years|5 years", "5 YEARS LATER"),
        (r"30\s*%", "30% SAVED"),
        (r"\$\s*45,?000|45k", "$45K SALARY"),
        (r"\$\s*70,?000|70k", "$70K SALARY"),
    ]
    for rx, label in callouts:
        m = re.search(rx, low)
        if m:
            at = max(0.2, min(max(0.2, d - 0.5), m.start() / max(1, len(low)) * d))
            return [{"text": label, "at": round(at, 2), "until": round(min(d, at + 2.6), 2),
                     "color": "#FFB703", "pos": "top"}]
    out = []
    for term in TERMS:
        i = low.find(term)
        if i >= 0 and not any(term in o["text"].lower() or o["text"].lower() in term for o in out):
            at = max(0.3, i / max(1, len(low)) * d - 0.2)
            out.append({"text": "-".join(w.capitalize() for w in term.split("-")) if "-" in term else term.title(),
                        "at": round(at, 2), "until": round(min(d, at + 2.8), 2),
                        "color": "#FFB703" if len(out) % 2 == 0 else "#7BDFB5", "pos": "top"})
    return out[:2]


def _leo(x, poses, **kw):
    return dict({"id": "leo", "look": "leo", "x": x, "y": 720, "poses": poses}, **kw)


def build_scene(text, start, end, idx, prev_bg):
    d = end - start
    concept = _first(CONCEPTS, text)
    emo = _first(EMOTIONS, text, "stand")
    loc = _first(LOCATIONS, text)
    lx = LEO_X[idx % len(LEO_X)]
    mood = {"worry": "anxious", "sad": "anxious", "embarrassed": "anxious", "smile": "warm"}.get(emo, "day")
    s = {"id": "s%d" % (idx + 1), "start": round(start, 3), "end": round(end, 3), "text": text,
         "camera": {"preset": CAMERAS[idx % len(CAMERAS)]}, "terms": _terms(text, d),
         "transition": {"type": TRANSITIONS[idx % len(TRANSITIONS)], "duration": 0.45 if d > 1.5 else 0.25}}
    emo_pose = emo if emo != "stand" else "think" if concept in ("thinking", "mirror") else "stand"

    # Story-specific finance direction: deliberate actions, props and supporting visuals.
    low = text.lower()
    activity = "cook" if re.search(r"\b(cook|cooking|kitchen|prepare food|meal prep|make dinner|make lunch)\b", low) else "sleep" if re.search(r"\b(sleep|sleeping|asleep|bedtime|woke up|wake up|went to bed|fell asleep|lying in bed)\b", low) else None
    finance = None
    if re.search(r"\b(sav(e|es|ed|ing)|money|rich|wealth|salary|paycheck|spend|spending|budget|cash|dollar|loan|payment|insurance)\b|\$", low):
        if re.search(r"phone|mobile|upgrade|device", low):
            finance = "phone"
        elif re.search(r"car|loan|payment|vehicle", low):
            finance = "car"
        elif re.search(r"lunch|food|cook|restaurant|\$15|fifteen dollars", low):
            finance = "food"
        elif re.search(r"promot|boss|lay.?off|meeting|work|cowork|colleague|\$45|\$70", low):
            finance = "work"
        elif re.search(r"year|month|age|paid off|house|retire|35|45|\$210", low):
            finance = "time"
        else:
            finance = "saving"

    if activity == "cook":
        s.update(background="kitchen", mood="warm")
        s["actors"] = [_leo(-80, [[0, "stand"], [d * .18, "cook", .35], [d * .62, "cook", .35], [d * .88, "confident", .4]])]
        s["props"] = [{"type": "cafe_table", "x": 300, "y": 740, "z": 55}, {"type": "icon_badge", "x": 250, "y": 260, "icon": "heart", "color": "#7BDFB5", "show": [.25, None]}, {"type": "icon_badge", "x": -300, "y": 350, "icon": "clock", "color": "#FFB703", "show": [.8, None]}, {"type": "particles", "x": 260, "y": 430, "count": 16, "color": "#FFB703", "w": 300, "h": 260}]
    elif activity == "sleep":
        s.update(background="bedroom", mood="warm")
        s["actors"] = [_leo(390, [[0, "sit+think"], [d * .25, "sit+sleep", .6], [d * .78, "sit+sleep", .6]])]
        s["props"] = [{"type": "clock", "x": -280, "y": 240, "speed": .35}, {"type": "icon_badge", "x": 130, "y": 260, "icon": "clock", "color": "#8ECAE6", "show": [.25, None]}, {"type": "thought_bubble", "x": 560, "y": 250, "icon": "spark", "text": "Zzz", "show": [.7, None]}, {"type": "particles", "x": 480, "y": 390, "count": 12, "color": "#8ECAE6", "w": 280, "h": 260}]
    elif finance:
        bg = {"phone": "bedroom", "car": "abstract", "food": "abstract", "work": "office",
              "time": "abstract", "saving": "bedroom"}[finance]
        s.update(background=bg, mood="warm" if finance in ("saving", "time") else "day")
        if finance == "work":
            s["actors"] = [_leo(-250, [[0, "sit+type"], [d * .36, "sit+think", .45], [d * .70, "confident", .5]]),
                           {"id": "coworkers", "look": "sam", "x": 280, "y": 720, "scale": .82,
                            "poses": [[0, "stand"], [d * .55, "shrug", .4]]}]
            s["props"] = [{"type": "workstation", "x": -80, "y": 720, "z": 30},
                          {"type": "chair", "x": -250, "y": 720, "z": 28},
                          {"type": "board", "x": 440, "y": 390, "title": "PAYDAY", "progress": [[0, .12], [d * .8, .9]]},
                          {"type": "icon_badge", "x": 300, "y": 245, "icon": "people", "color": "#FFB703", "show": [.35, None]}]
        elif finance == "phone":
            s["actors"] = [_leo(-120, [[0, "stand+think"], [d * .22, "phone", .45], [d * .70, "confident", .5]], hold="phone")]
            s["props"] = [{"type": "icon_badge", "x": 230, "y": 300, "icon": "phone", "color": "#8ECAE6", "show": [.25, None]},
                          {"type": "clock", "x": 340, "y": 160, "speed": 1.5}]
        elif finance == "car":
            s["actors"] = [_leo(-260, [[0, "stand+think"], [d * .30, "point", .4], [d * .72, "confident", .5]])]
            s["props"] = [{"type": "car", "x": 300, "y": 850, "scale": 2.0, "color": "#16A3A0"},
                          {"type": "icon_badge", "x": 230, "y": 250, "icon": "warning", "color": "#FF6B6B", "show": [.3, None]},
                          {"type": "arrow", "from": [100, 400], "to": [300, 560], "color": "#FFB703", "t0": .4, "dur": .8}]
        elif finance == "food":
            s["actors"] = [_leo(-160, [[0, "stand"], [d * .30, "think", .4], [d * .72, "confident", .5]], hold="cup")]
            s["props"] = [{"type": "cafe_table", "x": 280, "y": 740, "z": 55},
                          {"type": "icon_badge", "x": 300, "y": 270, "icon": "star", "color": "#FFB703", "show": [.3, None]}]
        elif finance == "time":
            s["actors"] = [_leo(-260, [[0, "walk"], [d * .28, "think", .45], [d * .68, "confident", .5]])]
            s["props"] = [{"type": "clock", "x": 300, "y": 230, "speed": 3},
                          {"type": "board", "x": 180, "y": 520, "title": "TIME", "progress": [[0, 0], [d * .8, 1]]},
                          {"type": "icon_badge", "x": -20, "y": 270, "icon": "check", "color": "#7BDFB5", "show": [.5, None]}]
        else:
            s["actors"] = [_leo(-220, [[0, "sit+think"], [d * .32, "point", .45], [d * .68, "confident", .5]])]
            s["props"] = [{"type": "workstation", "x": 220, "y": 720, "z": 30},
                          {"type": "chair", "x": -220, "y": 720, "z": 28},
                          {"type": "icon_badge", "x": 250, "y": 250, "icon": "star", "color": "#FFB703", "show": [.3, None]},
                          {"type": "particles", "x": 0, "y": 400, "count": 10, "color": "#FFB703"}]
    elif concept == "spotlight":
        s.update(background=loc if loc in ("social", "office", "classroom", "street") else "social", mood="dusk")
        s["actors"] = [_leo(0, [[0, "stand"], [min(0.8, d / 3), "worry", 0.6]])]
        s["props"] = [{"type": "spotlight", "target": [0, 720], "source": [0, -60], "radius": 170,
                       "intensity": [[0, 0], [min(1.0, d / 3), 1]]},
                      {"type": "spotlight_dim", "target": [0, 720], "radius": 170,
                       "dim": [[0, 0], [min(1.6, d / 2), 0.55]], "hole": [210, 330]},
                      {"type": "eyes_watching", "target": [0, 520], "area": [-780, 90, 780, 400], "count": 14,
                       "show": [min(0.9, d / 3), None]}]
    elif concept == "mirror":
        s.update(background="bedroom", mood="warm" if emo != "worry" else "dusk")
        s["actors"] = [_leo(-150, [[0, "stand+think"], [d * 0.45, "worry", 0.7]])]
        s["props"] = [{"type": "mirror", "x": 300, "y": 720, "w": 240, "h": 410, "pose_a": "stand+smile", "pose_b": "worry",
                       "tint": "#FF6B6B", "portrait": {"x": 215}, "morph": [[0, 0], [d * 0.7, 1]], "distort": [[0, [1, 1]], [d * 0.7, [1.12, 1.06]]]}]
    elif concept == "memory":
        s.update(background="corridor", mood="warm", camera={"preset": "push_in"})
        s["actors"] = [_leo([[0, -430], [d * 0.65, -150]], [[0, "walk:0.8"], [d * 0.65, "stand"], [d * 0.78, "surprised", 0.5]])]
        s["props"] = [{"type": "door", "x": 120, "y": 720, "open": [[d * 0.3, 0], [d * 0.85, 1]], "glow": "#FFE9A8"}]
    elif concept == "scale":
        s.update(background="abstract", mood="anxious")
        s["actors"] = []
        s["props"] = [{"type": "compare_orbs", "x": 0, "y": 470, "a": {"label": "How big it feels", "color": "#FF6B6B"},
                       "b": {"label": "How big it is", "color": "#16A3A0"}, "a_r": [[0, 40], [d * 0.5, 150]], "b_r": 54,
                       "portrait": {"y": 620}}]
    elif concept == "cause":
        parts = [p.strip() for p in re.split(r"\b(?:because|leads? to|causes?|results? in|therefore|then|so)\b|[,;:]", text, flags=re.I) if p and p.strip()]
        parts = [" ".join(p.split()[:3]) for p in parts][:4]
        if len(parts) >= 2:
            s.update(background="abstract", mood="cool")
            s["actors"] = []
            s["props"] = [{"type": "chain", "x": 0, "y": 480, "portrait": {"y": 640, "gap": 150}, "t0": 0.2,
                           "step": max(0.5, d / (len(parts) + 1)),
                           "nodes": [{"label": p, "icon": ICONS[i % len(ICONS)]} for i, p in enumerate(parts)]}]
        else:
            concept = "thinking"
    if concept == "compare":
        s.update(background="social", mood="day")
        s["split"] = {
            "a": {"background": "social", "mood": "anxious", "label": "What we imagine",
                  "actors": [_leo(0, [[0, "stand"], [0.6, "worry", 0.6]])],
                  "props": [{"type": "eyes_watching", "target": [0, 520], "area": [-700, 100, 700, 420], "count": 10, "show": [0.8, None]}],
                  "camera": {"preset": "hold"}},
            "b": {"background": "social", "mood": "warm", "label": "What's real",
                  "actors": [_leo(0, [[0, "stand"], [0.6, "smile", 0.6]])],
                  "props": [{"type": "watchers", "xs": [-420, 420], "focus": 0, "phone": True, "scale": 0.9}],
                  "camera": {"preset": "hold"}}}
        s.pop("camera", None)
    elif concept == "thinking" or (concept is None and emo == "think"):
        s.update(background=loc or "park", mood=mood)
        icon = "warning" if re.search(r"worr|anxi|fear|panic", text.lower()) else "bulb" if re.search(r"idea|realiz|insight", text.lower()) else "question"
        s["actors"] = [_leo(lx, [[0, "stand"], [0.5, "think", 0.7]])]
        s["props"] = [{"type": "thought_bubble", "x": lx + 190, "y": 270, "from": [-100, 110], "icon": icon, "w": 230, "h": 150, "show": [0.9, None]}]
    elif "background" not in s:
        # Use neutral fallback settings only; specialized new environments are selected
        # when the narration actually names or implies that place.
        fallback_backgrounds = ("park", "cafe", "street", "office", "bedroom", "classroom", "social", "abstract")
        fallback_choices = [b for b in fallback_backgrounds if b != prev_bg]
        bg = loc or fallback_choices[idx % len(fallback_choices)]
        s.update(background=bg, mood=mood)
        if bg == "office":
            s["actors"] = [_leo(-56, [[0, "sit+type"], [0.9, "sit+" + (emo_pose if emo_pose != "stand" else "think"), 0.6]])]
            s["props"] = [{"type": "workstation", "x": 250, "y": 720, "z": 30}, {"type": "chair", "x": -56, "y": 720, "z": 28}]
        elif bg in ("park", "street"):
            tw_ = min(d * 0.7, 4.0)
            s["actors"] = [_leo([[0, lx - 420], [tw_, lx]], [[0, "walk"], [tw_, "stand"], [tw_ + 0.1, emo_pose, 0.6]])]
            s["props"] = [{"type": "bench", "x": 560, "y": 740}] if bg == "park" else []
        elif bg == "cafe":
            s["actors"] = [_leo(lx, [[0, "stand"], [0.7, emo_pose, 0.6]], hold="cup")]
            s["props"] = [{"type": "cafe_table", "x": 330, "y": 740, "z": 55}]
        elif bg == "living_room":
            s["actors"] = [_leo(-220, [[0, "sit+think"], [d * .5, "sit+" + (emo_pose if emo_pose != "stand" else "smile"), .55]])]
            s["props"] = [{"type": "bookshelf", "x": 560, "y": 720},
                          {"type": "lamp", "x": 420, "y": 620, "on": .75}]
        elif bg == "library":
            s["actors"] = [_leo(-180, [[0, "stand"], [d * .45, "think", .5]], hold="book")]
            s["props"] = [{"type": "bookshelf", "x": 560, "y": 720},
                          {"type": "asset", "asset_id": "open_book", "x": 250, "y": 690, "scale": .9, "motion": "still"}]
        elif bg == "store":
            s["actors"] = [_leo(-210, [[0, "stand+think"], [d * .5, "confident", .5]])]
            s["props"] = [{"type": "wallet", "x": 260, "y": 670, "cash": True, "opened": .5},
                          {"type": "asset", "asset_id": "credit_card", "x": 520, "y": 660, "scale": .8, "motion": "still"}]
        elif bg == "hospital":
            s["actors"] = [_leo(-235, [[0, "sit+think"], [d * .5, "worry", .5]]),
                           {"id": "doctor", "look": "doctor", "x": 235, "y": 720,
                            "poses": [[0, "stand"], [d * .5, "listen", .4]]}]
            s["props"] = [{"type": "chair", "x": -235, "y": 720},
                          {"type": "chair", "x": 235, "y": 720}]
        elif bg == "gym":
            s["actors"] = [_leo(-120, [[0, "stand"], [d * .5, "confident", .5]])]
            s["props"] = [{"type": "bench", "x": 520, "y": 740},
                          {"type": "asset", "asset_id": "running_shoe", "x": 360, "y": 690, "scale": .85, "motion": "still"}]
        elif bg == "bus_interior":
            s["actors"] = [_leo(-180, [[0, "sit+think"], [d * .5, emo_pose, .5]]),
                           {"id": "passenger", "look": "kai", "x": 380, "y": 720,
                            "poses": [[0, "sit"], [d * .6, "think", .4]]}]
            s["props"] = []
        else:
            s["actors"] = [_leo(lx, [[0, "stand"], [0.7, emo_pose, 0.6]])]
            s["props"] = []
    # Add a small animal illustration only when the narration literally calls for one.
    # Avoid idioms such as "bird's-eye view" and "top dog".
    animal = re.search(r"\b(dog|cat|bird|horse|rabbit|butterfly)\b", low)
    if animal and not re.search(r"bird['’]s[- ]eye|top dog", low):
        animal_id = animal.group(1)
        if not any(p.get("type") == "asset" and p.get("asset_id") == animal_id for p in s.get("props", [])):
            s.setdefault("props", []).append({"type": "asset", "asset_id": animal_id,
                                              "x": 560, "y": 720, "scale": 0.68, "motion": "still"})
    return s


def plan_from_narration(narration, fmt="16:9", fps=30, total=None, group=True):
    """narration: str, or list of {text,start,end} (use the TTS/alignment timings to keep sync)."""
    segs = _segments(narration, total)
    scenes_in = _group(segs) if group else segs
    scenes, prev = [], None
    for i, sg in enumerate(scenes_in):
        sc = build_scene(sg["text"], sg["start"], sg["end"], i, prev)
        prev = sc.get("background")
        scenes.append(sc)
    return {"format": fmt, "fps": fps, "duration": scenes_in[-1]["end"], "cues": segs, "scenes": scenes}
