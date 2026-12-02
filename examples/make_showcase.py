"""Regenerates examples/showcase_plan.json: every background, transition and key prop in one 41s plan."""
import json, os
leo = lambda x, poses, **k: dict({"id": "leo", "look": "leo", "x": x, "y": 720, "poses": poses}, **k)
sc, t = [], 0.0
def S(d, **k):
    global t
    k.update(start=t, end=t + d, id="sc%d" % (len(sc) + 1)); t += d; sc.append(k)
S(5, background="office", mood="cool", actors=[leo(-56, [[0, "sit+type"], [2, "sit+worry", 0.6]])],
  props=[{"type": "workstation", "x": 250, "y": 720}, {"type": "chair", "x": -56, "y": 720},
         {"type": "thought_bubble", "x": 150, "y": 270, "from": [-100, 110], "w": 230, "h": 150, "icon": "warning", "show": [1.5, None]}],
  terms=[{"text": "Overthinking", "at": 0.8, "until": 4, "pos": "top"}], transition={"type": "slide", "duration": 0.5})
S(5, background="classroom", mood="day",
  actors=[leo([[0, -500], [2.5, -80]], [[0, "walk"], [2.5, "stand"], [2.7, "surprised", 0.5]]),
          {"id": "ava", "look": "ava", "x": 330, "y": 720, "flip": -1, "poses": [[0, "stand"], [1, "point", 0.6]], "seed": 3}],
  props=[{"type": "speech_bubble", "x": 330, "y": 260, "text": "Did you read chapter four?", "tail": [-40, 60], "portrait": {"x": 190, "wrap": 14}, "show": [1.8, None]}],
  transition={"type": "iris", "duration": 0.6})
S(5, background="cafe", mood="warm", actors=[leo(-120, [[0, "stand"], [1, "smile", 0.6]], hold="cup")],
  props=[{"type": "cafe_table", "x": 260, "y": 740, "z": 55}, {"type": "icon_badge", "x": -120, "y": 210, "icon": "heart", "color": "#FF6B6B", "show": [1.2, None]}],
  transition={"type": "wipe", "duration": 0.5})
S(5, background="park", mood="day", actors=[leo([[0, -600], [4, 120]], [[0, "walk"], [4, "walk"]])],
  props=[{"type": "bench", "x": 640, "y": 742}], camera={"preset": "pan_right"}, transition={"type": "zoom", "duration": 0.6})
S(5, background="street", mood="dusk", actors=[leo(-80, [[0, "stand"], [1.5, "phone", 0.6]], hold="phone")],
  props=[{"type": "bus", "x": [[0, 1700], [5, -1700]], "y": 900, "z": 25}], transition={"type": "fade", "duration": 0.5})
S(5, background="bedroom", mood="night", actors=[leo(-150, [[0, "stand+think"], [2, "worry", 0.7]])],
  props=[{"type": "mirror", "x": 300, "y": 720, "w": 240, "h": 410, "pose_a": "stand+smile", "pose_b": "worry", "tint": "#FF6B6B", "portrait": {"x": 215},
          "morph": [[0, 0], [3, 1]], "distort": [[0, [1, 1]], [3, [1.12, 1.06]]]}], transition={"type": "fade", "duration": 0.5})
S(5, background="corridor", mood="warm", actors=[leo([[0, -430], [3, -150]], [[0, "walk:0.8"], [3, "stand"], [4, "surprised", 0.5]])],
  props=[{"type": "door", "x": 120, "y": 720, "open": [[1, 0], [4, 1]], "glow": "#FFE9A8"}], camera={"preset": "push_in"},
  transition={"type": "fade", "duration": 0.5})
S(6, background="abstract", mood="cool", actors=[],
  props=[{"type": "chain", "x": 0, "y": 480, "portrait": {"y": 640, "gap": 165}, "t0": 0.2, "step": 1.0,
          "nodes": [{"label": "Social anxiety", "icon": "eye"}, {"label": "Avoid events", "icon": "x"},
                    {"label": "Feel isolated", "icon": "people"}, {"label": "More anxiety", "icon": "warning"}]}],
  terms=[{"text": "Vicious Cycle", "at": 0.6, "until": 5, "pos": "top", "sub": "cause and effect"}])
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "showcase_plan.json")
json.dump({"format": "16:9", "fps": 30, "scenes": sc}, open(out, "w"), indent=1)
print(out, t)
