import copy, json, math, os, shutil, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import wiselab_svg as w
from wiselab_svg import brain as brainmod
from wiselab_svg import produce as producemod
from wiselab_svg.backgrounds import BACKGROUNDS
from wiselab_svg.catalog import PROP_DOCS, PROP_EXAMPLES, capabilities
from wiselab_svg.character import POSES, pose_dict, foot_drop
from wiselab_svg.palette import LOOKS, MOODS
from wiselab_svg.props import PROPS
from wiselab_svg.asset_library import ASSET_CATALOG, ASSET_DOCS, ASSET_EXAMPLES
from wiselab_svg.util import Track, f

HERE = os.path.dirname(__file__)
SEGS = [{"text": "Ever walked into a room and felt like everyone was staring at you?", "start": 0, "end": 4.2},
        {"text": "That feeling has a name: the spotlight effect.", "start": 4.2, "end": 8.0},
        {"text": "We think strangers notice every tiny flaw, but in reality most people are busy.", "start": 8.0, "end": 14.5},
        {"text": "Because we overestimate our mistakes, we overthink and worry.", "start": 14.5, "end": 20.0}]


def one_scene(bg="abstract", fmt="16:9", mood="day", actors=None, props=None, dur=4, **kw):
    sc = dict(id="t", start=0, end=dur, background=bg, mood=mood, actors=actors or [], props=props or [], **kw)
    return w.Project({"format": fmt, "scenes": [sc]})


class Util(unittest.TestCase):
    def test_track_clamps_and_eases(self):
        t = Track([[0, 0], [2, 10]], "linear")
        self.assertEqual(t.at(-1), 0); self.assertEqual(t.at(5), 10); self.assertAlmostEqual(t.at(1), 5)
        self.assertEqual(Track([[0, [0, 0]], [1, [2, 4]]], "linear").at(0.5), (1.0, 2.0))

    def test_number_format_rejects_nan(self):
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                f(bad)


class Character(unittest.TestCase):
    def test_every_pose_valid_and_grounded(self):
        for name in list(POSES) + ["walk", "wave", "gesture", "talk", "sit+type", "sit+worry", "stand+think"]:
            p = pose_dict(name, 0.7)
            self.assertTrue(all(math.isfinite(v) for v in p.values()), name)
            self.assertGreater(foot_drop(p), 60, name)

    def test_unknown_pose_rejected(self):
        with self.assertRaises(ValueError):
            pose_dict("moonwalk", 0)

    def test_walk_is_periodic_and_moves_limbs(self):
        a, b = pose_dict("walk", 0.0), pose_dict("walk", 0.26)
        self.assertNotAlmostEqual(a["r_hip"], b["r_hip"], places=1)
        self.assertAlmostEqual(pose_dict("walk", 0.0)["r_hip"], pose_dict("walk", 1 / 0.95)["r_hip"], places=4)


class Rendering(unittest.TestCase):
    def test_all_backgrounds_moods_formats_valid(self):
        for fmt in ("16:9", "9:16"):
            for bg in BACKGROUNDS:
                for mood in MOODS:
                    pr = one_scene(bg, fmt, mood, actors=[{"id": "leo", "x": 0, "poses": [[0, "stand"]]}])
                    for t in (0.0, 1.7, 3.9):
                        w.validate_svg(pr.svg_at(t))

    def test_every_prop_has_docs_example_and_renders(self):
        self.assertEqual(set(PROPS), set(PROP_DOCS), "docs out of sync with registry")
        self.assertEqual(set(PROPS), set(PROP_EXAMPLES), "examples out of sync with registry")
        for fmt in ("16:9", "9:16"):
            for name, ex in PROP_EXAMPLES.items():
                pr = one_scene("office", fmt, props=[dict(type=name, **ex)])
                for t in (0.0, 0.5, 2.0):
                    w.validate_svg(pr.svg_at(t))

    def test_character_views_render_distinct_front_side_and_back(self):
        frames = {}
        for view in ("front", "three_quarter", "side", "back"):
            pr = one_scene("office", actors=[{"id": "leo", "view": view, "poses": [[0, "stand"]]}])
            frames[view] = pr.svg_at(1.0)
            w.validate_svg(frames[view])
        self.assertEqual(len(set(frames.values())), 4)
        self.assertIn("translate(0 -130)", frames["back"])
        self.assertNotEqual(frames["front"], frames["side"])

    def test_deterministic_frames(self):
        pl = json.load(open(os.path.join(HERE, "..", "examples", "showcase_plan.json")))
        a, b = w.Project(copy.deepcopy(pl)), w.Project(copy.deepcopy(pl))
        for t in (0.0, 7.3, 21.77, 38.0):
            self.assertEqual(a.svg_at(t), b.svg_at(t))
            self.assertEqual(a.svg_at(t), a.svg_at(t))

    def test_animation_actually_changes_over_time(self):
        pr = one_scene("park", actors=[{"id": "leo", "x": [[0, -400], [3, 0]], "poses": [[0, "walk"]]}])
        self.assertNotEqual(pr.svg_at(0.5), pr.svg_at(0.6))

    def test_actor_faces_travel_direction(self):
        pr = one_scene("park", actors=[{"id": "leo", "x": [[0, 400], [3, -400]], "poses": [[0, "walk"]]}])
        self.assertIn("scale(-1", pr.svg_at(1.0).replace(" 1)", " 1)"))

    def test_transitions_never_blank_or_duplicate_ids(self):
        for kind in ("fade", "slide", "iris", "wipe", "zoom"):
            sc = [dict(id="a", start=0, end=2, background="office", transition={"type": kind, "duration": 0.8}, actors=[{"id": "leo", "poses": [[0, "stand"]]}]),
                  dict(id="b", start=2, end=4, background="park", actors=[{"id": "leo", "poses": [[0, "smile"]]}])]
            pr = w.Project({"format": "16:9", "scenes": sc})
            for t in [x / 20 for x in range(0, 80)]:
                w.validate_svg(pr.svg_at(t))

    def test_split_screen_both_formats(self):
        child = lambda bg: dict(background=bg, label="x", actors=[{"id": "leo", "poses": [[0, "stand"]]}])
        for fmt in ("16:9", "9:16"):
            pr = w.Project({"format": fmt, "scenes": [dict(id="s", start=0, end=3, split={"a": child("office"), "b": child("park")})]})
            w.validate_svg(pr.svg_at(1.0))

    def test_portrait_override_applies(self):
        pr = lambda fmt: one_scene("abstract", fmt, props=[{"type": "icon_badge", "x": 100, "y": 300, "icon": "star", "portrait": {"y": 500}}])
        self.assertNotEqual(pr("16:9").svg_at(1.0), pr("9:16").svg_at(1.0))

    def test_timing_gap_never_blank(self):
        pr = w.Project({"scenes": [dict(id="a", start=0, end=2, background="park"), dict(id="b", start=3, end=5, background="cafe")]})
        for t in (2.4, 2.9, 5.5, 99):
            w.validate_svg(pr.svg_at(t))

    def test_bad_plans_raise(self):
        with self.assertRaises(w.PlanError):
            one_scene("narnia")
        with self.assertRaises(w.PlanError):
            w.Project({"scenes": [dict(id="a", start=0, end=2, background="park", props=[{"type": "nope"}])]})
        with self.assertRaises(w.PlanError):
            w.Project({"scenes": [dict(id="a", start=0, end=3, background="park"), dict(id="b", start=2, end=4, background="park")]})

    def test_caption_layer_is_opt_in(self):
        pl = json.load(open(os.path.join(HERE, "..", "examples", "sample_plan.json")))
        pr = w.Project(pl)
        self.assertNotIn("stroke-linejoin=\"round\" paint-order", pr.svg_at(1.0).split("</defs>")[0])
        self.assertGreater(len(pr.svg_at(1.0, captions=True)), len(pr.svg_at(1.0)))


class Validator(unittest.TestCase):
    OK = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">%s</svg>'
    FILL = '<rect width="100" height="100" fill="#fff"/>' + "".join('<circle cx="%d" cy="5" r="2"/>' % i for i in range(30))

    def bad(self, body, msg):
        with self.assertRaises(w.SVGValidationError) as c:
            w.validate_svg(self.OK % (self.FILL + body))
        self.assertIn(msg, str(c.exception))

    def test_good(self):
        self.assertGreater(w.validate_svg(self.OK % self.FILL)["elements"], 25)

    def test_sparse_but_full_frame_custom_art_is_valid(self):
        # 24 drawing elements plus the root SVG element; a full-frame background is not nearly empty.
        body = '<rect width="100" height="100" fill="#fff"/>' + "".join(
            '<circle cx="%d" cy="%d" r="2" fill="#123456"/>' % (i * 3, i * 3)
            for i in range(23)
        )
        self.assertEqual(w.validate_svg(self.OK % body)["elements"], 25)

    def test_problems(self):
        self.bad('<circle id="a" r="1"/><circle id="a" r="1"/>', "duplicate id")
        self.bad('<rect fill="url(#nope)" width="1" height="1"/>', "unresolved")
        self.bad('<image href="http://x/y.png"/>', "not allowed")
        self.bad('<circle r="nan"/>', "NaN")
        self.bad('<script>1</script>', "not allowed")
        with self.assertRaises(w.SVGValidationError):
            w.validate_svg("<svg")
        with self.assertRaises(w.SVGValidationError):
            w.validate_svg(self.OK % '<rect width="100" height="100" fill="#0E1424"/>')


class Director(unittest.TestCase):
    def test_rules_plan_valid_covers_and_keeps_timing(self):
        for fmt in ("16:9", "9:16"):
            plan = w.plan_from_narration(SEGS, fmt=fmt)
            self.assertEqual(w.check_plan(plan), [])
            self.assertEqual(plan["cues"], SEGS)
            self.assertAlmostEqual(plan["scenes"][-1]["end"], 20.0)
            bgs = [s.get("background") for s in plan["scenes"]]
            self.assertTrue(any(s.get("split") for s in plan["scenes"]) or len(set(bgs)) > 1)

    def test_plain_text_uses_estimated_timing(self):
        plan = w.plan_from_narration("One short idea. Another short idea here.", total=10)
        self.assertAlmostEqual(plan["duration"], 10, places=3)


class BrainTests(unittest.TestCase):
    def good_plan(self):
        return {"scenes": [
            {"start": 0, "background": "social", "mood": "dusk", "actors": [{"id": "leo", "look": "leo", "x": 0, "poses": [[0, "stand"], [1, "worry", 0.5]]}],
             "props": [{"type": "spotlight", "target": [0, 720]}, {"type": "spotlight_dim", "target": [0, 720], "dim": 0.5}],
             "terms": [{"text": "Spotlight Effect", "at": 1, "until": 3}], "camera": {"preset": "push_in"}},
            {"start": 8.0, "background": "park", "actors": [{"id": "leo", "x": 0, "poses": [[0, "smile"]]}]}]}

    def test_good_llm_plan_is_used(self):
        plan, rep = w.Brain(lambda s, u: json.dumps(self.good_plan())).plan(SEGS)
        self.assertEqual(rep["source"], "llm"); self.assertEqual(rep["tries"], 1)
        self.assertEqual(plan["cues"], SEGS)

    def test_prompt_prioritizes_original_art_and_cinematic_storytelling(self):
        seen = {}
        def llm(s, u):
            seen["s"], seen["u"] = s, u
            return json.dumps(self.good_plan())
        w.Brain(llm).plan(SEGS, fmt="9:16", hint="open on the room")
        self.assertIn('"background":"custom"', seen["s"])
        self.assertIn('"type":"custom_svg"', seen["s"])
        self.assertIn("CINEMATIC ILLUSTRATED STORY FRAMES", seen["s"])
        self.assertIn("narration-matched motion beat", seen["s"])
        self.assertIn("8-10 shots for 40 seconds", seen["s"])
        self.assertIn("Do not repeat the previous shot's composition with only a changed expression or caption", " ".join(seen["s"].split()))
        self.assertNotIn("Hold each carefully composed frame for about 2-3 seconds", seen["s"])
        self.assertIn("over-the-shoulder", seen["s"])
        self.assertIn("foreground, midground and background", seen["s"])
        self.assertIn("Never use registered library backgrounds or props", seen["s"])
        self.assertNotIn("Use only catalog prop/background names", seen["s"])
        self.assertNotIn("CATALOG", seen["s"])
        self.assertIn("0.00-4.20", seen["u"]); self.assertIn("9:16", seen["u"]); self.assertIn("open on the room", seen["u"])
        self.assertIn("OPENING SHOT — STORY-SPECIFIC, NOT A TEMPLATE", seen["u"])
        self.assertIn("first 2-3", seen["s"])
        self.assertIn("generic centered standing host", seen["u"])

    def test_junk_then_good_retries_with_error_feedback(self):
        outs = ["not json at all", json.dumps(self.good_plan())]; users = []
        def llm(s, u):
            users.append(u); return outs[len(users) - 1]
        plan, rep = w.Brain(llm).plan(SEGS)
        self.assertEqual((rep["source"], rep["tries"]), ("llm", 2))
        self.assertIn("PREVIOUS PLAN FAILED", users[1])

    def test_hallucinations_are_repaired_not_fatal(self):
        bad = {"scenes": [{"start": 0.3, "background": "narnia", "mood": "spooky",
                           "actors": [{"id": "leo", "look": "bob", "poses": [[0, "flying"], [1, "worry+talk"]]}],
                           "props": [{"type": "unicorn"}], "terms": [{"text": "x" * 80, "at": 99}] * 5}]}
        plan, rep = w.Brain(lambda s, u: "```json\n" + json.dumps(bad) + "\n```").plan(SEGS)
        self.assertIn(rep["source"], ("llm", "rules-fallback"))
        sc = plan["scenes"][0]
        # A rejected hallucinated plan may fall back to the deterministic director,
        # whose first scene is aligned to the first narration beat (not the whole film).
        self.assertEqual(sc["start"], 0.0)
        self.assertEqual(sc["end"], SEGS[0]["end"])
        self.assertIn(sc["background"], BACKGROUNDS)
        self.assertIn(sc["mood"], MOODS)
        self.assertTrue(sc["actors"])
        self.assertTrue(all(a.get("look") in LOOKS for a in sc["actors"]))
        self.assertNotIn("talk", json.dumps(sc["actors"]))
        self.assertLessEqual(len(sc["props"]), 4)
        self.assertTrue(all(p.get("type") in PROPS for p in sc["props"]))
        self.assertLessEqual(len(sc["terms"]), 2)
        if sc["terms"]:
            self.assertLessEqual(len(sc["terms"][0]["text"]), 40)
        self.assertEqual(rep["source"], "rules-fallback")
        self.assertTrue(rep["errors"])
        self.assertEqual(w.check_plan(plan), [])

    def test_timings_snap_to_narration_boundaries(self):
        p = self.good_plan(); p["scenes"][1]["start"] = 8.4
        plan, _ = w.Brain(lambda s, u: json.dumps(p)).plan(SEGS)
        self.assertEqual(plan["scenes"][1]["start"], 8.0)

    def test_never_alters_narration(self):
        p = self.good_plan(); p["cues"] = [{"text": "HACKED", "start": 0, "end": 1}]
        plan, _ = w.Brain(lambda s, u: json.dumps(p)).plan(SEGS)
        self.assertEqual(plan["cues"], SEGS)

    def test_long_scripts_are_planned_in_bounded_batches_and_reassembled(self):
        calls = []
        long_segs = [{"text": "Story beat %d: the character makes a meaningful choice." % i,
                      "start": i * 4.0, "end": (i + 1) * 4.0} for i in range(12)]
        def llm(system, user):
            calls.append(user)
            self.assertIn("TOTAL:", user)
            self.assertIn("0.00-", user)
            return json.dumps({"scenes": [{
                "start": 0, "background": "social" if len(calls) % 2 else "park",
                "actors": [{"id": "lead", "look": "leo", "x": 0,
                            "poses": [[0, "think"], [2, "gesture"]]}],
                "props": []}]})
        plan, report = w.Brain(llm, max_tries=2, fallback=False).plan(long_segs)
        self.assertGreater(len(calls), 1)
        self.assertEqual(report["source"], "llm")
        self.assertEqual(plan["cues"], long_segs)
        self.assertAlmostEqual(plan["scenes"][0]["start"], 0.0)
        self.assertAlmostEqual(plan["scenes"][-1]["end"], 48.0)
        self.assertEqual(len(plan["scenes"]), len(calls))
        self.assertTrue(any("MID-STORY CONTINUATION" in prompt for prompt in calls[1:]))
        self.assertEqual(w.check_plan(plan), [])

    def test_truncated_long_batch_is_split_and_retried_smaller(self):
        calls = []
        segs = [{"text": "Beat %d happens." % i, "start": i * 4.0, "end": (i + 1) * 4.0}
                for i in range(8)]
        def llm(system, user):
            calls.append(user)
            if len(calls) == 1:
                raise brainmod.LLMError("OpenRouter output was truncated at max_tokens=32768 (finish_reason=length)")
            return json.dumps({"scenes": [{"start": 0, "background": "park",
                "actors": [{"id": "lead", "look": "leo", "poses": [[0, "stand"], [2, "think"]]}],
                "props": []}]})
        plan, report = w.Brain(llm, fallback=False).plan(segs)
        self.assertGreater(len(calls), 2)
        self.assertEqual(report["source"], "llm")
        self.assertAlmostEqual(plan["scenes"][-1]["end"], 32.0)

    def test_sleep_scene_uses_a_bed_not_a_chair(self):
        plan = w.plan_from_narration([
            {"text": "He got into bed and fell asleep.", "start": 0, "end": 4}
        ], group=False)
        scene = plan["scenes"][0]
        self.assertEqual(scene["background"], "bedroom")
        self.assertTrue(any(p.get("type") == "custom_svg" and "674B43" in p.get("svg", "")
                            for p in scene.get("props", [])))
        self.assertFalse(any(p.get("type") == "chair" for p in scene.get("props", [])))
        sleeper = next(a for a in scene.get("actors", []) if any(
            "sleep" in str(k[1]) for k in a.get("poses", [])))
        self.assertEqual(sleeper.get("rotation"), 90)
        self.assertEqual(sleeper.get("view"), "side")

    def test_female_story_protagonist_replaces_legacy_male_host(self):
        narration = [
            {"text": "This is a story about a woman named Emma.", "start": 0, "end": 3},
            {"text": "She checked her phone and worried about the reply.", "start": 3, "end": 7},
            {"text": "Later, she spoke to her therapist.", "start": 7, "end": 11},
        ]
        plan = w.plan_from_narration(narration, group=False)
        brainmod._enforce_protagonist_identity(plan, narration)
        actors = [a for scene in plan["scenes"] for a in scene.get("actors", [])]
        self.assertTrue(actors)
        self.assertTrue(all(a["look"] == "ava" for a in actors))
        self.assertTrue(all(a["id"] == "protagonist" for a in actors))

    def test_male_protagonist_keeps_male_rig(self):
        narration = [{"text": "This is a story about a man named Ryan. He felt anxious.", "start": 0, "end": 5}]
        plan = w.plan_from_narration(narration, group=False)
        brainmod._enforce_protagonist_identity(plan, narration)
        actor = plan["scenes"][0]["actors"][0]
        self.assertEqual(actor["look"], "leo")
        self.assertEqual(actor["id"], "protagonist")

    def test_always_failing_llm_falls_back_to_rules(self):
        plan, rep = w.Brain(lambda s, u: "nope", max_tries=2).plan(SEGS)
        self.assertEqual(rep["source"], "rules-fallback"); self.assertEqual(w.check_plan(plan), [])

    def test_llm_error_falls_back_immediately(self):
        def llm(s, u):
            raise w.LLMError("no network")
        plan, rep = w.Brain(llm).plan(SEGS)
        self.assertEqual((rep["source"], rep["tries"]), ("rules-fallback", 1))

    def test_no_fallback_raises(self):
        with self.assertRaises(RuntimeError):
            w.Brain(lambda s, u: "nope", max_tries=1, fallback=False).plan(SEGS)

    def test_openrouter_requires_api_key_and_uses_ernie_default(self):
        old = os.environ.pop("OPENROUTER_API_KEY", None)
        try:
            with self.assertRaises(w.LLMError):
                brainmod.OpenRouterLLM()
            client = brainmod.OpenRouterLLM(api_key="test-key")
            self.assertEqual(client.model, "google/gemma-4-31b-it:free")
            self.assertEqual(client.fallback_models, ["openrouter/free"])
        finally:
            if old:
                os.environ["OPENROUTER_API_KEY"] = old

    def test_missing_api_key(self):
        old = {k: os.environ.pop(k, None) for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
        try:
            with self.assertRaises(w.LLMError):
                w.GeminiLLM()
        finally:
            for k, v in old.items():
                if v: os.environ[k] = v

    def test_malformed_model_colors_use_renderer_defaults(self):
        bad = {"scenes": [{"start": 0, "background": "office", "mood": "day",
                           "actors": [{"id": "leo", "x": 0, "poses": [[0, "stand"]]}],
                           "props": [{"type": "chair", "x": 0, "y": 720, "color": ""},
                                     {"type": "door", "x": 160, "y": 720, "glow": ""}],
                           "terms": [{"text": "A key idea", "at": 1, "until": 3, "color": ""}]}]}
        plan, rep = w.Brain(lambda s, u: json.dumps(bad)).plan(SEGS)
        self.assertEqual(rep["source"], "llm")
        self.assertEqual(w.check_plan(plan), [])
        self.assertNotIn('"color": ""', json.dumps(plan))
        self.assertNotIn('"glow": ""', json.dumps(plan))
        self.assertTrue(any("invalid color" in warning for warning in rep["warnings"]))

    def test_story_props_accept_animated_numeric_params(self):
        pr = one_scene("street", props=[
            {"type": "wallet", "x": -120, "y": 650, "opened": [[0, 0], [3, 1]]},
            {"type": "photo", "x": 180, "y": 350, "people": [[0, 1], [3, 2]]},
            {"type": "rain", "x": 0, "y": 400, "count": [[0, 20], [3, 60]]},
        ])
        for t in (0.2, 1.5, 2.8):
            w.validate_svg(pr.svg_at(t))

    def test_layout_guard_separates_stickers_from_actor_and_title_band(self):
        raw = {"scenes": [{"start": 0, "end": 4, "background": "bedroom",
                           "actors": [{"id": "leo", "x": -70, "poses": [[0, "stand+phone"]]}],
                           "props": [{"type": "asset", "asset_id": "smartphone", "x": 110, "y": 230, "scale": 1.2}],
                           "terms": [{"text": "Screen Black", "at": 0, "until": 3, "pos": "top"}]}]}
        plan, warnings = brainmod.repair_plan(raw, [{"text": "He checked his phone.", "start": 0, "end": 4}])
        scene = plan["scenes"][0]
        phone = scene["props"][0]
        self.assertGreaterEqual(phone["y"], 360)
        self.assertGreater(phone["x"], 200)
        self.assertTrue(any("title safe band" in w for w in warnings))
        self.assertTrue(any("actor silhouette" in w for w in warnings))
        w.validate_svg(w.Project(plan).svg_at(1.0))

    def test_non_movement_narration_cannot_use_generic_walk_cycle(self):
        segs = [{"text": "David sat quietly and worried about his future.", "start": 0, "end": 4}]
        raw = {"scenes": [{"start": 0, "end": 4, "background": "office",
                           "actors": [{"id": "leo", "x": 0, "poses": [[0, "walk"], [2, "walk"]]}]}]}
        plan, warnings = brainmod.repair_plan(raw, segs)
        poses = plan["scenes"][0]["actors"][0]["poses"]
        self.assertTrue(all(p[1] != "walk" for p in poses))
        self.assertTrue(any("removed generic walking" in x for x in warnings))

    def test_car_is_rendered_at_prominent_default_scale(self):
        pr = one_scene("street", props=[{"type": "car", "x": 260, "y": 850}])
        svg = pr.svg_at(1.0)
        self.assertIn("scale(1.8 1.8)", svg)

    def test_key_term_overlay_uses_upper_safe_band(self):
        pr = one_scene("social", actors=[{"id": "leo", "x": 0, "poses": [[0, "stand"]]}],
                       terms=[{"text": "Self Awareness", "at": 0, "until": 3, "pos": "top"}])
        svg = pr.svg_at(1.0)
        self.assertIn("translate(960 91.8)", svg)

    def test_elderly_male_character_rig_is_available_and_distinct(self):
        self.assertIn("elder_man", LOOKS)
        look = LOOKS["elder_man"]
        self.assertEqual(look.get("age"), "elderly")
        self.assertEqual(look.get("facial_hair"), "moustache")
        pr = one_scene("street", actors=[{"id": "arthur", "look": "elder_man", "x": 0,
                                          "poses": [[0, "sit"]]}])
        svg = pr.svg_at(1.0)
        self.assertIn("#C7C9CC", svg)

    def test_story_stickers_are_grounded_and_change_between_scenes(self):
        from wiselab_svg.brain import _enforce_story_stickers
        plan = {"cues": [
            {"start": 0, "end": 4, "text": "Noah worked on software code all morning."},
            {"start": 4, "end": 8, "text": "He was exhausted and could not sleep."},
            {"start": 8, "end": 12, "text": "His sister sent him a message."}],
            "scenes": [
                {"id": "work", "start": 0, "end": 4, "actors": [{"x": 0}], "props": []},
                {"id": "rest", "start": 4, "end": 8, "actors": [{"x": 0}], "props": []},
                {"id": "family", "start": 8, "end": 12, "actors": [{"x": 0}], "props": []}]}
        out = _enforce_story_stickers(plan)
        ids = [[p["asset_id"] for p in s["props"] if p.get("type") == "asset"] for s in out["scenes"]]
        self.assertIn("laptop", ids[0])
        self.assertTrue(any(x in ids[1] for x in ("sleep_cycle", "alarm_clock", "sleep_mask")))
        self.assertTrue(any(x in ids[2] for x in ("chat_bubbles", "message_notification", "photo")))
        self.assertNotEqual(ids[0], ids[1])
        for scene in out["scenes"]:
            self.assertLessEqual(len([p for p in scene["props"] if p.get("type") == "asset"]), 2)
            self.assertTrue(all(min(abs(k[1]) for k in p["x"]) >= 300 for p in scene["props"] if p.get("type") == "asset"))
        self.assertGreater(out["scenes"][0]["props"][0]["x"][0][1], 0)
        self.assertLess(out["scenes"][1]["props"][0]["x"][0][1], 0)

    def test_story_action_enforcement_adds_doctor_and_phone_charger(self):
        from wiselab_svg.brain import _enforce_story_actions
        plan = {"cues": [
            {"start": 0, "end": 4, "text": "Sara went to a doctor."},
            {"start": 4, "end": 8, "text": "Her phone charges in the kitchen."}],
            "scenes": [
                {"id": "doctor_scene", "start": 0, "end": 4, "text": "Sara discussed sleep.", "actors": [], "props": []},
                {"id": "charging_scene", "start": 4, "end": 8, "text": "A new bedtime rule.", "actors": [], "props": []}]}
        _enforce_story_actions(plan)
        doctor, charging = plan["scenes"]
        self.assertIn("doctor", [a["id"] for a in doctor["actors"]])
        self.assertIn("sara", [a["id"] for a in doctor["actors"]])
        self.assertEqual(doctor["background"], "office")
        self.assertEqual({a["id"] for a in doctor["actors"]}, {"sara", "doctor"})
        by_id = {a["id"]: a for a in doctor["actors"]}
        self.assertEqual((by_id["sara"]["x"], by_id["doctor"]["x"]), (-235, 235))
        self.assertTrue(all("sit" in a["poses"][0][1] for a in doctor["actors"]))
        self.assertEqual(len([p for p in doctor["props"] if p["type"] == "chair"]), 2)
        self.assertIn("phone_charger", [p["type"] for p in charging["props"]])
        self.assertEqual(charging["background"], "kitchen")

    def test_doctor_scene_canonicalizes_overlapping_ernie_actors(self):
        from wiselab_svg.brain import _enforce_story_actions
        plan = {"cues":[{"start":0,"end":5,"text":"Sara speaks to her doctor."}],
                "scenes":[{"id":"visit","start":0,"end":5,"text":"Doctor appointment",
                           "actors":[
                               {"id":"sara","look":"ava","x":240,"poses":[[0,"stand"]]},
                               {"id":"doctor","look":"doctor","x":245,"poses":[[0,"stand"]]},
                               {"id":"extra","look":"ben","x":245,"poses":[[0,"stand"]]}],
                           "props":[{"type":"chair","x":245,"y":720}]}]}
        _enforce_story_actions(plan)
        scene=plan["scenes"][0]
        self.assertEqual([a["id"] for a in scene["actors"]],["sara","doctor"])
        self.assertEqual([a["x"] for a in scene["actors"]],[-235,235])
        self.assertTrue(all(a["scale"] == 0.88 for a in scene["actors"]))
        self.assertEqual([p["x"] for p in scene["props"] if p["type"]=="chair"],[-235,235])

    def test_catalog_lists_everything(self):
        c = capabilities()
        self.assertEqual(set(c["props"]), set(PROPS)); self.assertEqual(set(c["backgrounds"]), set(BACKGROUNDS))


    def test_creator_story_opening_uses_story_hook_not_city_road(self):
        plan = {"cues": [
            {"text": "This is a story about a boy in New York. His name was Alex.", "start": 0, "end": 2},
            {"text": "Alex was 22. He had one dream. To be famous.", "start": 2, "end": 4},
            {"text": "Every day, he posted videos and checked likes and followers.", "start": 4, "end": 7}],
            "scenes": [{"id": "s1", "start": 0, "end": 5, "background": "street",
                        "camera": {"preset": "pull_out"},
                        "actors": [{"id": "leo", "look": "leo", "x": 0, "view": "back",
                                    "poses": [[0, "stand"]]}],
                        "props": [{"type": "car", "x": 250, "y": 800, "scale": 2.0}]}]}
        warnings = brainmod._enforce_opening_hook(plan)
        scene = plan["scenes"][0]
        self.assertEqual(scene["background"], "bedroom")
        self.assertFalse(any(p["type"] == "car" for p in scene["props"]))
        self.assertEqual(scene["actors"][0]["view"], "side")
        self.assertEqual(scene["actors"][0]["poses"][0][1], "sit+phone")
        self.assertTrue(any(p["type"] == "workstation" for p in scene["props"]))
        self.assertTrue(any("creator-at-work" in warning for warning in warnings))
        self.assertEqual(w.check_plan(plan), [])

    def test_city_name_alone_does_not_keep_unsupported_vehicle(self):
        plan = {"cues": [{"text": "A young man lived in New York.", "start": 0, "end": 3}],
                "scenes": [{"id": "s1", "start": 0, "end": 3, "background": "street",
                            "actors": [{"id": "leo", "look": "leo", "poses": [[0, "stand"]]}],
                            "props": [{"type": "car", "x": 0, "y": 800}]}]}
        brainmod._enforce_opening_hook(plan)
        self.assertFalse(any(p["type"] == "car" for p in plan["scenes"][0]["props"]))

    def test_visual_diversity_changes_repeated_shot_language(self):
        plan = {"scenes": [
            {"id": "s1", "background": "bedroom", "camera": {"preset": "hold"},
             "actors": [{"id": "leo", "look": "leo", "view": "front", "poses": [[0, "stand"]]}],
             "props": [{"type": "chair", "x": 0, "y": 720}]},
            {"id": "s2", "background": "bedroom", "camera": {"preset": "hold"},
             "actors": [{"id": "leo", "look": "leo", "view": "front", "poses": [[0, "stand"]]}],
             "props": [{"type": "chair", "x": 0, "y": 720}]}]}
        warnings = brainmod._enforce_visual_diversity(plan)
        self.assertNotEqual(brainmod._visual_signature(plan["scenes"][0]),
                            brainmod._visual_signature(plan["scenes"][1]))
        self.assertTrue(warnings)


class Output(unittest.TestCase):
    def test_render_frames_and_preview(self):
        pr = w.Project.from_file(os.path.join(HERE, "..", "examples", "showcase_plan.json"))
        d = tempfile.mkdtemp()
        try:
            paths = w.render_frames(pr, d, fps=5, end=2, validate=True)
            self.assertEqual(len(paths), 10)
            self.assertEqual(open(paths[3], encoding="utf-8").read(), pr.svg_for_frame(3, 5))
            html = w.write_preview_html(pr, os.path.join(d, "p.html"), fps=4, end=1)
            self.assertIn("application/json", open(html, encoding="utf-8").read())
            self.assertEqual(len(w.render_frames(pr, d + "/par", fps=5, end=2, workers=2)), 10)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(shutil.which("ffmpeg") and w.rasterize_available(), "ffmpeg/rasterizer unavailable")
    def test_make_video(self):
        pr = w.Project(w.plan_from_narration(SEGS[:1]))
        d = tempfile.mkdtemp()
        try:
            out = w.make_video(pr, os.path.join(d, "o.mp4"), fps=6)
            self.assertGreater(os.path.getsize(out), 5000)
        finally:
            shutil.rmtree(d, ignore_errors=True)



class AssetLibraryTests(unittest.TestCase):
    def test_library_has_100_plus_registered_assets(self):
        self.assertGreaterEqual(len(ASSET_CATALOG), 100)
        self.assertEqual(set(ASSET_CATALOG), set(ASSET_DOCS))
        self.assertEqual(set(ASSET_CATALOG), set(ASSET_EXAMPLES))

    def test_ernie_prompt_can_discover_assets(self):
        from wiselab_svg.catalog import prompt_catalog, capabilities
        prompt = prompt_catalog()
        self.assertIn("smartphone", prompt)
        self.assertIn("habit_loop", prompt)
        self.assertIn("asset", PROPS)
        self.assertIn("assets", capabilities())

    def test_assets_render_valid_svg(self):
        pr = one_scene("bedroom", props=[
            {"type":"asset","asset_id":"smartphone","x":160,"y":690},
            {"type":"asset","asset_id":"bedside_table","x":-180,"y":720,"motion":"still"},
            {"type":"asset","asset_id":"dopamine_spark","x":0,"y":300,"motion":"float"},
        ])
        for tm in (0.2, 1.0, 2.5):
            w.validate_svg(pr.svg_at(tm))

    def test_custom_svg_missing_library_visual_is_rendered(self):
        raw = {"scenes":[{"start":0,"end":4,"background":"office","props":[
            {"type":"custom_svg","svg":"<g><rect x='-70' y='-120' width='140' height='120' rx='8' fill='#F4E7C1'/><path d='M-45 -85 H45 M-45 -55 H30' stroke='#26364A' stroke-width='5'/></g>","x":120,"y":680}]}]}
        fixed, warns = brainmod.repair_plan(raw, [{"text":"He received a rare certificate.","start":0,"end":4}])
        self.assertEqual(len(fixed["scenes"][0]["props"]), 1)
        self.assertEqual(fixed["scenes"][0]["props"][0]["type"], "custom_svg")
        svg = w.Project(fixed).svg_at(1.0)
        self.assertIn("#F4E7C1", svg)
        w.validate_svg(svg)

    def test_ai_authored_custom_background_renders_without_background_library(self):
        raw = {"scenes":[{"start":0,"end":4,"background":"custom",
            "background_svg":"<rect x='-1000' y='0' width='2000' height='1050' fill='#26364A'/><path d='M-1000 600 L-300 250 L250 600 Z' fill='#526B7A'/><rect x='-1000' y='760' width='2000' height='290' fill='#182536'/><rect x='-760' y='180' width='260' height='220' fill='#9BB7C8'/><rect x='-730' y='205' width='200' height='170' fill='#D9E7E8'/><path d='M-630 205 V375 M-730 290 H-530' stroke='#526B7A' stroke-width='10'/><rect x='430' y='170' width='280' height='390' fill='#35495B'/><rect x='460' y='200' width='220' height='330' fill='#78909C'/><circle cx='640' cy='370' r='12' fill='#F4E7C1'/><path d='M-120 100 H120 L70 40 H-70 Z' fill='#F4E7C1'/><path d='M-80 100 V160 M80 100 V160' stroke='#F4E7C1' stroke-width='8'/>",
            "props":[{"type":"custom_svg","svg":"<g><rect x='-70' y='-120' width='140' height='120' fill='#F4E7C1'/><circle cx='0' cy='-80' r='24' fill='#26364A'/></g>","x":120,"y":680}]}]}
        fixed, warns = brainmod.repair_plan(raw, [{"text":"A person enters a new room.","start":0,"end":4}])
        self.assertEqual(fixed["scenes"][0]["background"], "custom")
        self.assertTrue(fixed["scenes"][0]["background_svg"])
        svg = w.Project(fixed).svg_at(1.0)
        self.assertIn("#26364A", svg)
        self.assertIn("#526B7A", svg)
        self.assertIn("#F4E7C1", svg)
        w.validate_svg(svg)

    def test_custom_svg_allows_long_but_safe_path_data(self):
        # Detailed paths can exceed 220 chars; the path allowlist still
        # constrains them to numeric coordinates and supported path commands.
        path = "M0 0 " + "L1 1 " * 70 + "Z"
        raw = {"scenes":[{"start":0,"end":4,"background":"custom",
            "background_svg":"<rect x='0' y='0' width='10' height='10' fill='#26364A'/><path d='%s' fill='none' stroke='#FFFFFF'/>" % path}]}
        fixed, warns = brainmod.repair_plan(raw, [{"text":"A detailed scene.","start":0,"end":4}])
        self.assertTrue(fixed["scenes"][0]["background_svg"])
        self.assertEqual(fixed["scenes"][0]["background"], "custom")

    def test_invalid_ai_background_uses_safe_story_matched_environment(self):
        raw = {"scenes":[{"start":0,"end":4,"background":"custom",
                          "background_svg":"<script>alert(1)</script>"}]}
        fixed, warnings = brainmod.repair_plan(
            raw, [{"text":"Anna rests in her bedroom.","start":0,"end":4}]
        )
        scene = fixed["scenes"][0]
        self.assertEqual(scene["background"], "bedroom")
        self.assertNotIn("background_svg", scene)
        self.assertTrue(any("invalid AI background" in warning and "bedroom" in warning
                            for warning in warnings))
        w.validate_svg(w.Project(fixed).svg_at(1.0))

    def test_ai_video_providers_disable_legacy_rules_fallback(self):
        with patch.object(producemod, "OpenRouterLLM", return_value=lambda s, u: "{}"):
            brain = producemod.get_brain("openrouter", api_key="test-key")
        self.assertFalse(brain.fallback)

    def test_custom_svg_rejects_unsafe_markup(self):
        raw = {"scenes":[{"start":0,"end":4,"background":"office","props":[
            {"type":"custom_svg","svg":"<script>alert(1)</script>"}]}]}
        fixed, warns = brainmod.repair_plan(raw, [{"text":"A story object.","start":0,"end":4}])
        self.assertEqual(fixed["scenes"][0]["props"], [])
        self.assertTrue(any("invalid custom SVG" in x for x in warns))

    def test_unknown_asset_is_removed_by_brain_repair(self):
        raw = {"scenes":[{"start":0,"end":4,"background":"abstract","props":[
            {"type":"asset","asset_id":"not_real","x":0,"y":500}]}]}
        plan, warnings = brainmod.repair_plan(raw, [{"text":"A concept.","start":0,"end":4}])
        self.assertEqual(plan["scenes"][0]["props"], [])
        self.assertTrue(any("unknown asset_id" in x for x in warnings))



    def test_animal_vector_assets_are_registered_and_render(self):
        animals = ("dog", "cat", "bird", "horse", "rabbit", "butterfly")
        for name in animals:
            self.assertEqual(ASSET_CATALOG[name]["category"], "nature" if name == "butterfly" else "animals")
            pr = one_scene("park", props=[{"type": "asset", "asset_id": name,
                                           "x": 500, "y": 720, "scale": 0.7, "motion": "still"}])
            w.validate_svg(pr.svg_at(1.0))

    def test_rules_director_adds_only_narrated_animals(self):
        dog = w.plan_from_narration([{"text":"A small dog waited beside the old man.","start":0,"end":4}], group=False)
        self.assertIn("dog", [p.get("asset_id") for p in dog["scenes"][0]["props"]])
        idiom = w.plan_from_narration([{"text":"He wanted to become the top dog in business.","start":0,"end":4}], group=False)
        self.assertNotIn("dog", [p.get("asset_id") for p in idiom["scenes"][0]["props"]])

    def test_coffee_and_city_mentions_do_not_force_cafe_or_road_openings(self):
        coffee = w.plan_from_narration([{"text":"He spent too much money on coffee every morning.","start":0,"end":4}], group=False)
        self.assertNotEqual(coffee["scenes"][0]["background"], "cafe")
        city = w.plan_from_narration([{"text":"A young man lived in New York and worried about his future.","start":0,"end":4}], group=False)
        self.assertNotEqual(city["scenes"][0]["background"], "street")

    def test_car_loan_is_a_finance_visual_not_a_road_walking_template(self):
        plan = w.plan_from_narration([{"text":"He worried about the monthly payment on his car loan.","start":0,"end":4}], group=False)
        scene = plan["scenes"][0]
        self.assertEqual(scene["background"], "abstract")
        self.assertNotEqual(scene["actors"][0]["poses"][0][1], "walk")
        car = next(p for p in scene["props"] if p.get("type") == "car")
        self.assertGreaterEqual(car.get("scale", 1.0), 1.8)


    def test_llm_scene_semantics_separate_car_finance_from_road(self):
        plan = {"cues":[{"text":"He worried about the monthly payment on his car loan.","start":0,"end":4}],
                "scenes":[{"start":0,"end":4,"background":"street","text":"He worried about the monthly payment on his car loan.",
                           "actors":[{"id":"leo","poses":[[0,"walk"]]}],
                           "props":[{"type":"car","x":100,"y":850,"scale":0.5}]}]}
        brainmod._enforce_story_actions(plan)
        scene=plan["scenes"][0]
        self.assertEqual(scene["background"],"abstract")
        self.assertEqual(scene["actors"][0]["poses"][0][1],"stand+think")
        self.assertGreaterEqual(scene["props"][0]["scale"],1.8)

    def test_llm_coffee_expense_uses_mug_not_repeated_cafe_set(self):
        plan = {"cues":[{"text":"He spent too much money on coffee.","start":0,"end":4}],
                "scenes":[{"start":0,"end":4,"background":"cafe","text":"He spent too much money on coffee.",
                           "actors":[],"props":[{"type":"cafe_table","x":300,"y":740}]}]}
        brainmod._enforce_story_actions(plan)
        scene=plan["scenes"][0]
        self.assertEqual(scene["background"],"abstract")
        self.assertFalse(any(p["type"]=="cafe_table" for p in scene["props"]))
        self.assertIn("coffee_mug",[p.get("asset_id") for p in scene["props"]])

if __name__ == "__main__":
    unittest.main()


class SmartphoneDetailTests(unittest.TestCase):
    def test_detailed_phone_is_registered_documented_and_animated(self):
        self.assertIn("smartphone_detail", PROPS)
        self.assertIn("smartphone_detail", PROP_DOCS)
        self.assertIn("smartphone_detail", PROP_EXAMPLES)
        pr = one_scene("bedroom", props=[{"type": "smartphone_detail", "x": 280, "y": 720,
                                          "scale": 1.0, "screen": "social", "notification": 1}])
        a, b = pr.svg_at(0.4), pr.svg_at(0.9)
        w.validate_svg(a)
        w.validate_svg(b)
        self.assertIn("9:41", a)
        self.assertIn("F05D67", a)
        self.assertNotEqual(a, b)

    def test_message_screen_variant_renders(self):
        pr = one_scene("bedroom", props=[{"type": "smartphone_detail", "x": 250, "y": 720,
                                          "screen": "message", "notification": 0}])
        svg = pr.svg_at(1.0)
        w.validate_svg(svg)
        self.assertIn("E6F0F8", svg)
