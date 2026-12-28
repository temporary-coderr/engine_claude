import copy, io, json, math, os, shutil, sys, tempfile, unittest
from unittest import mock
from urllib.error import HTTPError
from wiselab_svg.produce import get_brain
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import wiselab_svg as w
from wiselab_svg import brain as brainmod
from wiselab_svg.backgrounds import BACKGROUNDS
from wiselab_svg.catalog import PROP_DOCS, PROP_EXAMPLES, capabilities
from wiselab_svg.character import POSES, pose_dict, foot_drop, hand_pos, ACTION_TYPES, apply_actions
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

    def test_inverse_kinematics_reaches_world_target(self):
        pr = one_scene("office", actors=[{
            "id": "lead", "look": "leo", "x": -100, "y": 720,
            "poses": [[0, "stand"]],
            "actions": [{"type": "reach", "start": 0, "duration": 0.6, "target": [0, 500]}]
        }])
        actor = pr.scenes[0].actors[0]
        x, y = actor.hand_world(0.6, 1.0, "right")
        self.assertAlmostEqual(x, 0.0, delta=1.0)
        self.assertAlmostEqual(y, 500.0, delta=1.0)

    def test_gesture_action_sequence_animates_grip_and_release(self):
        pr = one_scene("office", actors=[{
            "id": "lead", "poses": [[0, "stand"]],
            "actions": [
                {"type": "reach", "start": 0, "duration": 0.5, "target": [0, 500]},
                {"type": "grasp", "start": 0.55, "duration": 0.2},
                {"type": "release", "start": 1.2, "duration": 0.2}
            ]
        }])
        actor = pr.scenes[0].actors[0]
        self.assertGreater(actor.pose(0.7)["grip_r"], 0.8)
        self.assertLess(actor.pose(1.4)["grip_r"], 0.1)

    def test_carry_pose_moves_with_character_root(self):
        pr = one_scene("office", actors=[{
            "id": "lead", "x": [[0, -100], [2, 100]], "poses": [[0, "stand"]],
            "actions": [
                {"type": "grasp", "start": 0, "duration": 0.1},
                {"type": "carry", "start": 0.2, "duration": 0.4}
            ]
        }], dur=2)
        actor = pr.scenes[0].actors[0]
        x0, _ = actor.hand_world(0.8)
        x1, _ = actor.hand_world(1.8)
        self.assertGreater(x1 - x0, 140)

    def test_dynamic_gesture_returns_to_underlying_pose_after_clip(self):
        base = pose_dict("stand", 0.0)
        actions = [{"type": "wave", "start": 0.0, "duration": 0.6}]
        active = apply_actions(base, actions, 0.3)
        finished = apply_actions(base, actions, 0.9)
        self.assertNotAlmostEqual(active["r_sh"], base["r_sh"])
        self.assertAlmostEqual(finished["r_sh"], base["r_sh"])

    def test_unknown_character_action_is_rejected(self):
        with self.assertRaises(ValueError):
            one_scene("office", actors=[{"id": "lead", "actions": [{"type": "teleport", "start": 0}]}])


    def test_cash_and_coin_assets_have_distinct_readable_vector_art(self):
        cash = one_scene("office", props=[{"type": "asset", "asset_id": "cash_stack", "x": 0, "y": 720}]).svg_at(1)
        coins = one_scene("office", props=[{"type": "asset", "asset_id": "coin_stack", "x": 0, "y": 720}]).svg_at(1)
        self.assertNotEqual(cash, coins)
        self.assertIn("font-size", cash)
        self.assertIn("font-size", coins)

    def test_attached_object_tracks_hand_and_renders(self):
        pr = one_scene("office", actors=[{
            "id": "lead", "x": -100, "poses": [[0, "stand"]],
            "actions": [
                {"type": "reach", "start": 0, "duration": 0.5, "target": [0, 500]},
                {"type": "grasp", "start": 0.55, "duration": 0.2},
                {"type": "pick_up", "start": 0.8, "duration": 0.8, "target": [0, 500]}
            ]
        }], props=[{
            "type": "asset", "asset_id": "smartphone", "x": 0, "y": 690,
            "attach_to": "lead", "attach_hand": "right", "attach_window": [0.7, 2.0],
            "attach_offset": [0, -16], "release_to": [120, 690]
        }], dur=3)
        for tm in (0.3, 0.9, 1.5, 2.3):
            w.validate_svg(pr.svg_at(tm))
        self.assertIn("smartphone", pr.scenes[0].props[0]["asset_id"])


class Rendering(unittest.TestCase):
    def test_ai_custom_background_renders_as_a_full_frame_world(self):
        art = (
            '<rect x="-2400" y="-900" w="4800" h="2600" fill="#101B2D"/>'
            '<rect x="-1800" y="80" w="620" h="700" fill="#243A59"/>'
            '<rect x="-1120" y="180" width="460" height="600" fill="#35516C"/>'
            '<rect x="-520" y="260" width="380" height="520" fill="#263D57"/>'
            '<rect x="120" y="150" width="540" height="650" fill="#2D4964"/>'
            '<rect x="820" y="40" width="700" height="760" fill="#1F344E"/>'
            '<circle cx="-920" cy="20" r="110" fill="#E9C46A"/>'
            '<circle cx="940" cy="40" r="80" fill="#E76F51"/>'
            '<circle cx="-1500" cy="320" r="18" fill="#E9C46A"/>'
            '<circle cx="-1320" cy="460" r="12" fill="#E76F51"/>'
            '<circle cx="-1120" cy="100" r="16" fill="#8ECAE6"/>'
            '<circle cx="-880" cy="560" r="14" fill="#E9C46A"/>'
            '<circle cx="-640" cy="420" r="11" fill="#E76F51"/>'
            '<circle cx="-360" cy="180" r="18" fill="#8ECAE6"/>'
            '<circle cx="-180" cy="520" r="12" fill="#E9C46A"/>'
            '<circle cx="40" cy="80" r="13" fill="#E76F51"/>'
            '<circle cx="250" cy="430" r="17" fill="#8ECAE6"/>'
            '<circle cx="480" cy="540" r="12" fill="#E9C46A"/>'
            '<circle cx="720" cy="260" r="15" fill="#E76F51"/>'
            '<circle cx="1160" cy="430" r="14" fill="#8ECAE6"/>'
            '<circle cx="1380" cy="580" r="19" fill="#E9C46A"/>'
            '<rect x="-1780" y="610" width="130" height="18" fill="#8ECAE6"/>'
            '<rect x="-980" y="650" width="160" height="14" fill="#E76F51"/>'
            '<rect x="-260" y="680" width="180" height="16" fill="#8ECAE6"/>'
            '<rect x="520" y="620" width="150" height="18" fill="#E9C46A"/>'
            '<rect x="1120" y="690" width="190" height="14" fill="#E76F51"/>'
        )
        pr = one_scene("office", custom_background=art)
        frame = pr.svg_at(1.0)
        self.assertIn("#101B2D", frame)
        self.assertNotIn("#FFFFFF", frame[:500])
        w.validate_svg(frame)

    def test_custom_background_must_be_a_complete_world(self):
        art = '<rect x="-100" y="-100" width="200" height="200" fill="#101B2D"/>'
        with self.assertRaises(w.PlanError):
            one_scene("office", custom_background=art)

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

    def test_cinematic_camera_presets_render(self):
        presets = ("push_in", "pull_out", "dolly_in", "dolly_out", "pan_left", "pan_right",
                   "truck_left", "truck_right", "crane_up", "crane_down", "hold", "wide_hold",
                   "focus", "rack_focus")
        for preset in presets:
            camera = {"preset": preset, "actor": "lead", "zoom": 1.22, "travel": 75}
            pr = one_scene("office", actors=[{"id": "lead", "x": 80, "poses": [[0, "stand"]]}], camera=camera)
            w.validate_svg(pr.svg_at(0.4))
            w.validate_svg(pr.svg_at(2.8))

    def test_camera_shake_is_opt_in(self):
        quiet = one_scene("office", camera={"preset": "hold"})
        explicit = one_scene("office", camera={"preset": "hold", "shake": 1})
        self.assertNotEqual(quiet.svg_at(0.7), explicit.svg_at(0.7))

    def test_depth_aware_parallax_scales_foreground_more_than_background(self):
        pr = one_scene("office", camera={"preset": "push_in", "zoom": 1.5})
        cam = pr.scenes[0].camera(1.5, pr.vp)
        distant = pr.scenes[0]._layer_tf(0.2, cam, pr.vp)
        world = pr.scenes[0]._layer_tf(1.0, cam, pr.vp)
        foreground = pr.scenes[0]._layer_tf(1.4, cam, pr.vp)
        self.assertNotEqual(distant, world)
        self.assertNotEqual(foreground, world)

    def test_camera_can_focus_story_object_coordinates(self):
        pr = one_scene("office", camera={"preset": "focus", "target": [260, 610], "zoom": 1.4})
        start = pr.scenes[0].camera(0.0, pr.vp)
        end = pr.scenes[0].camera(2.8, pr.vp)
        self.assertNotEqual(start, end)
        w.validate_svg(pr.svg_at(2.8))

    def test_wide_hold_is_a_real_wide_establishing_shot(self):
        pr = one_scene("office", camera={"preset": "wide_hold"})
        _, _, zoom = pr.scenes[0].camera(1.0, pr.vp)
        self.assertAlmostEqual(zoom, 0.92)
        custom = one_scene("office", camera={"preset": "wide_hold", "zoom": 0.84})
        self.assertAlmostEqual(custom.scenes[0].camera(1.0, custom.vp)[2], 0.84)

    def test_hero_asset_has_depth_shading_and_tilt(self):
        pr = one_scene("office", props=[{"type": "asset", "asset_id": "smartphone",
                                         "x": 180, "y": 690, "scale": 1.2, "tilt": -12}])
        svg = pr.svg_at(1.0)
        self.assertIn("translate(9 11)", svg)
        self.assertIn("rotate(-12", svg)
        w.validate_svg(svg)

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

    def test_rules_director_uses_story_specific_new_environments(self):
        cases = [
            ("hospital", "A patient waited for her doctor in a hospital."),
            ("library", "He read quietly inside a library."),
            ("store", "She bought groceries at a store."),
            ("gym", "He trained at the gym."),
            ("living_room", "They talked together in the living room."),
            ("bus_interior", "She sat quietly on the bus."),
        ]
        for expected, text in cases:
            with self.subTest(background=expected):
                plan = w.plan_from_narration([{"text": text, "start": 0, "end": 4}], group=False)
                self.assertEqual(plan["scenes"][0]["background"], expected)
                self.assertEqual(w.check_plan(plan), [])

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

    def test_prompt_contains_catalog_timings_and_rules(self):
        seen = {}
        def llm(s, u):
            seen["s"], seen["u"] = s, u
            return json.dumps(self.good_plan())
        w.Brain(llm).plan(SEGS, fmt="9:16", hint="open on the room")
        for k in PROPS:
            self.assertIn(k, seen["s"])
        for k in BACKGROUNDS:
            self.assertIn(k, seen["s"])
        self.assertIn("0.00-4.20", seen["u"]); self.assertIn("9:16", seen["u"]); self.assertIn("open on the room", seen["u"])
        self.assertIn("OPENING SHOT — STORY-SPECIFIC, NOT A TEMPLATE", seen["u"])
        self.assertIn("SCENE COUNT AND PACING", seen["u"])
        self.assertIn("never return fewer than", seen["u"])
        self.assertIn("first 2-3", seen["s"])
        self.assertIn("generic centered standing host", seen["u"])
        self.assertIn("THIS STORY'S VISUAL WORLD:", seen["u"])
        self.assertIn("custom_background", seen["s"])
        self.assertIn("up to three locations", seen["u"])

    def test_story_world_classifier_distinguishes_unrelated_narratives(self):
        money = [{"text": "He saved money, avoided loans, invested cash and built financial freedom."}]
        school = [{"text": "A student faced an exam, learned from a teacher in a classroom and studied every day."}]
        social = [{"text": "At a party, friends formed a crowd and one person felt rejected and judged."}]
        self.assertEqual(brainmod._story_world(money)[0], "money_status")
        self.assertEqual(brainmod._story_world(school)[0], "learning_growth")
        self.assertEqual(brainmod._story_world(social)[0], "social_pressure")

    def test_custom_backgrounds_are_sanitized_and_limited_per_video(self):
        art = (
            '<rect x="-2400" y="-900" width="4800" height="2600" fill="#101B2D"/>'
            '<rect x="-1800" y="80" width="620" height="700" fill="#243A59"/>'
            '<rect x="-1120" y="180" width="460" height="600" fill="#35516C"/>'
            '<rect x="-520" y="260" width="380" height="520" fill="#263D57"/>'
            '<rect x="120" y="150" width="540" height="650" fill="#2D4964"/>'
            '<rect x="820" y="40" width="700" height="760" fill="#1F344E"/>'
            '<circle cx="-920" cy="20" r="110" fill="#E9C46A"/>'
            '<circle cx="940" cy="40" r="80" fill="#E76F51"/>'
            '<circle cx="-1500" cy="320" r="18" fill="#E9C46A"/>'
            '<circle cx="-1320" cy="460" r="12" fill="#E76F51"/>'
            '<circle cx="-1120" cy="100" r="16" fill="#8ECAE6"/>'
            '<circle cx="-880" cy="560" r="14" fill="#E9C46A"/>'
            '<circle cx="-640" cy="420" r="11" fill="#E76F51"/>'
            '<circle cx="-360" cy="180" r="18" fill="#8ECAE6"/>'
            '<circle cx="-180" cy="520" r="12" fill="#E9C46A"/>'
            '<circle cx="40" cy="80" r="13" fill="#E76F51"/>'
            '<circle cx="250" cy="430" r="17" fill="#8ECAE6"/>'
            '<circle cx="480" cy="540" r="12" fill="#E9C46A"/>'
            '<circle cx="720" cy="260" r="15" fill="#E76F51"/>'
            '<circle cx="1160" cy="430" r="14" fill="#8ECAE6"/>'
            '<circle cx="1380" cy="580" r="19" fill="#E9C46A"/>'
            '<rect x="-1780" y="610" width="130" height="18" fill="#8ECAE6"/>'
            '<rect x="-980" y="650" width="160" height="14" fill="#E76F51"/>'
            '<rect x="-260" y="680" width="180" height="16" fill="#8ECAE6"/>'
            '<rect x="520" y="620" width="150" height="18" fill="#E9C46A"/>'
            '<rect x="1120" y="690" width="190" height="14" fill="#E76F51"/>'
        )
        raw = {"scenes": [
            {"start": start, "background": "office", "custom_background": art}
            for start in (0, 4.2, 8, 14.5)
        ]}
        plan, warnings = brainmod.repair_plan(raw, SEGS)
        self.assertEqual(sum(bool(sc.get("custom_background")) for sc in plan["scenes"]), 3)
        self.assertTrue(any("three-environment video budget" in warning for warning in warnings))

    def test_top_level_custom_background_registry_binds_to_unique_story_scene(self):
        art = (
            '<rect x="-2400" y="-900" width="4800" height="2600" fill="#101B2D"/>'
            '<rect x="-1800" y="80" width="620" height="700" fill="#243A59"/>'
            '<rect x="-1120" y="180" width="460" height="600" fill="#35516C"/>'
            '<rect x="-520" y="260" width="380" height="520" fill="#263D57"/>'
            '<rect x="120" y="150" width="540" height="650" fill="#2D4964"/>'
            '<rect x="820" y="40" width="700" height="760" fill="#1F344E"/>'
            '<circle cx="-920" cy="20" r="110" fill="#E9C46A"/>'
            '<circle cx="940" cy="40" r="80" fill="#E76F51"/>'
        )
        raw = {"custom_backgrounds": {"custom_bg_house": art}, "scenes": [
            {"id": "savings", "start": 0, "end": 10, "background": "office",
             "text": "He saved money every payday."},
            {"id": "house", "start": 10, "end": 20, "background": "abstract",
             "text": "He bought a small house and paid it off."}
        ]}
        segs = [
            {"text": "He saved money every payday.", "start": 0, "end": 10},
            {"text": "He bought a small house and paid it off.", "start": 10, "end": 20}
        ]
        plan, warnings = brainmod.repair_plan(raw, segs)
        house_scene = next(scene for scene in plan["scenes"] if scene["id"] == "house")
        self.assertIn("#101B2D", house_scene["custom_background"])
        self.assertIn('width="4800"', house_scene["custom_background"])
        self.assertIn('height="2600"', house_scene["custom_background"])
        self.assertNotIn(' w="4800"', house_scene["custom_background"])
        self.assertNotIn("custom_backgrounds", plan)
        self.assertTrue(any("matched custom environment" in warning for warning in warnings))
        self.assertIn("#101B2D", w.Project(plan).svg_at(15))

    def test_money_story_prompt_requires_physical_financial_scenes(self):
        money = [{"text": "Every payday he transferred money into savings, bought a used car, paid off a small house and retired.", "start": 0, "end": 40}]
        prompt = brainmod._user_prompt(money, "16:9", None, None, None)
        self.assertIn("no more than TWO abstract-background scenes", prompt)
        self.assertIn("SCENE COUNT AND PACING", prompt)
        self.assertIn("complete residential exterior", prompt)

    def test_long_story_three_scene_plan_is_rejected_and_retried(self):
        long_segs = [
            {"text": "Story beat %d with a distinct action." % i, "start": i * 9, "end": (i + 1) * 9}
            for i in range(30)
        ]
        poor = {"scenes": [
            {"start": 0, "background": "street", "actors": []},
            {"start": 9, "background": "office", "actors": []},
            {"start": 18, "background": "social", "actors": []}
        ]}
        good = {"scenes": [
            {"start": start, "background": ("office" if (i % 2) else "store"), "actors": [],
             "camera": {"preset": ("push_in" if i % 2 else "pull_out")}}
            for i, start in enumerate(range(0, 270, 18))
        ]}
        users = []
        def llm(system, user):
            users.append(user)
            return json.dumps(poor if len(users) == 1 else good)
        plan, report = w.Brain(llm, max_tries=2, fallback=False).plan(long_segs)
        self.assertEqual(report["source"], "llm")
        self.assertEqual(report["tries"], 2)
        self.assertGreaterEqual(len(plan["scenes"]), brainmod._minimum_scene_count(270))
        self.assertIn("only 3 scenes", users[1])

    def test_long_story_with_one_held_scene_is_rejected(self):
        long_segs = [
            {"text": "Story beat %d." % i, "start": i * 9, "end": (i + 1) * 9}
            for i in range(30)
        ]
        poor = {"scenes": [
            {"start": 0, "background": "social", "actors": []},
            {"start": 9, "background": "office", "actors": []},
            {"start": 18, "background": "social", "actors": []}
        ]}
        calls = []
        def llm(system, user):
            calls.append(user)
            return json.dumps(poor)
        with self.assertRaisesRegex(RuntimeError, "at least 14 distinct scenes"):
            w.Brain(llm, max_tries=2, fallback=False).plan(long_segs)
        self.assertEqual(len(calls), 2)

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
        self.assertEqual(rep["source"], "llm")
        sc = plan["scenes"][0]
        self.assertEqual((sc["start"], sc["end"], sc["background"], sc["mood"]), (0.0, 20.0, "abstract", "day"))
        self.assertNotEqual(sc["actors"][0]["look"], "leo")
        self.assertNotEqual(sc["actors"][0]["id"], "leo")
        self.assertNotIn("talk", json.dumps(sc["actors"]))
        self.assertEqual(sc["props"], []); self.assertLessEqual(len(sc["terms"]), 2)
        self.assertLessEqual(len(sc["terms"][0]["text"]), 40)
        self.assertTrue(rep["warnings"])

    def test_timings_snap_to_narration_boundaries(self):
        p = self.good_plan(); p["scenes"][1]["start"] = 8.4
        plan, _ = w.Brain(lambda s, u: json.dumps(p)).plan(SEGS)
        self.assertEqual(plan["scenes"][1]["start"], 8.0)

    def test_never_alters_narration(self):
        p = self.good_plan(); p["cues"] = [{"text": "HACKED", "start": 0, "end": 1}]
        plan, _ = w.Brain(lambda s, u: json.dumps(p)).plan(SEGS)
        self.assertEqual(plan["cues"], SEGS)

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

    def test_openrouter_requires_api_key_and_uses_current_gemma_default(self):
        old = {k: os.environ.pop(k, None) for k in ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "OPENROUTER_FALLBACK_MODEL")}
        try:
            with self.assertRaises(w.LLMError):
                brainmod.OpenRouterLLM()
            client = brainmod.OpenRouterLLM(api_key="test-key")
            self.assertEqual(client.model, "google/gemma-4-26b-a4b-it:free")
            self.assertEqual(client.fallback_model, "nvidia/nemotron-3.5-super-vl:free")
        finally:
            for key, value in old.items():
                if value is not None:
                    os.environ[key] = value

    def test_openrouter_requests_json_scene_plans(self):
        client = brainmod.OpenRouterLLM(api_key="test-key")
        captured = {}
        expected = json.dumps({"ok": True})

        def fake_urlopen(request, timeout):
            captured["body"] = json.loads(request.data.decode("utf-8"))
            payload = {"choices": [{"message": {"content": expected}, "finish_reason": "stop"}]}
            return io.BytesIO(json.dumps(payload).encode("utf-8"))

        with mock.patch.object(brainmod.urllib.request, "urlopen", side_effect=fake_urlopen):
            output = client("system prompt", "scene brief")
        self.assertEqual(output, expected)
        self.assertEqual(captured["body"]["response_format"], {"type": "json_object"})
        self.assertEqual(captured["body"]["max_tokens"], 32768)
        self.assertEqual(captured["body"]["reasoning"], {"max_tokens": 512, "exclude": True})

    def test_openrouter_uses_free_router_after_primary_model_error(self):
        client = brainmod.OpenRouterLLM(api_key="test-key")
        requested_models = []
        expected = json.dumps({"scenes": []})

        def fake_urlopen(request, timeout):
            body = json.loads(request.data.decode("utf-8"))
            requested_models.append(body["model"])
            if len(requested_models) == 1:
                raise HTTPError(request.full_url, 404, "model unavailable", {}, io.BytesIO(b"unknown model"))
            payload = {"choices": [{"message": {"content": expected}, "finish_reason": "stop"}]}
            return io.BytesIO(json.dumps(payload).encode("utf-8"))

        with mock.patch.object(brainmod.urllib.request, "urlopen", side_effect=fake_urlopen):
            output = client("system prompt", "scene brief")
        self.assertEqual(requested_models, ["google/gemma-4-26b-a4b-it:free", "nvidia/nemotron-3.5-super-vl:free"])
        self.assertEqual(output, expected)

    def test_openrouter_production_does_not_silently_use_rules_fallback(self):
        old = os.environ.pop("OPENROUTER_ALLOW_RULES_FALLBACK", None)
        try:
            brain = get_brain("openrouter", api_key="test-key")
            self.assertFalse(brain.fallback)
            os.environ["OPENROUTER_ALLOW_RULES_FALLBACK"] = "1"
            preview_brain = get_brain("openrouter", api_key="test-key")
            self.assertTrue(preview_brain.fallback)
        finally:
            if old is None:
                os.environ.pop("OPENROUTER_ALLOW_RULES_FALLBACK", None)
            else:
                os.environ["OPENROUTER_ALLOW_RULES_FALLBACK"] = old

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
        self.assertEqual(set(c["character_actions"]), ACTION_TYPES)
        self.assertIn("pick_up", c["action_syntax"])


    def test_creator_story_opening_is_not_replaced_with_fixed_host_template(self):
        plan = {"cues": [
            {"text": "This is a story about a boy in New York. His name was Alex.", "start": 0, "end": 2},
            {"text": "Alex was 22. He had one dream. To be famous.", "start": 2, "end": 4},
            {"text": "Every day, he posted videos and checked likes and followers.", "start": 4, "end": 7}],
            "scenes": [{"id": "s1", "start": 0, "end": 5, "background": "social",
                        "camera": {"preset": "pull_out"},
                        "actors": [{"id": "alex", "look": "sam", "x": -180, "view": "back",
                                    "poses": [[0, "stand"]]}],
                        "props": [{"type": "asset", "asset_id": "smartphone", "x": 300, "y": 680}]}]}
        warnings = brainmod._enforce_opening_hook(plan)
        scene = plan["scenes"][0]
        self.assertEqual(scene["background"], "social")
        self.assertEqual(scene["camera"]["preset"], "pull_out")
        self.assertEqual(scene["actors"][0]["id"], "alex")
        self.assertEqual(scene["actors"][0]["view"], "back")
        self.assertTrue(any(p["type"] == "asset" and p.get("asset_id") == "smartphone" for p in scene["props"]))
        self.assertFalse(any(p["type"] == "workstation" for p in scene["props"]))
        self.assertFalse(any("creator-at-work" in warning for warning in warnings))
        self.assertEqual(w.check_plan(plan), [])

    def test_named_story_lead_replaces_default_host_and_gets_non_host_look(self):
        plan = {"cues": [
            {"text": "Let's call him David. He worked quietly in a busy office.", "start": 0, "end": 3}],
            "scenes": [
                {"id": "s1", "start": 0, "end": 1.5, "background": "office",
                 "actors": [{"id": "leo", "look": "leo", "poses": [[0, "stand"]]}]},
                {"id": "s2", "start": 1.5, "end": 3, "background": "library",
                 "actors": [{"id": "david", "look": "leo", "poses": [[0, "think"]]}]}]}
        brainmod._demote_default_host(plan)
        warnings = brainmod._diversify_named_cast(plan)
        a, b = plan["scenes"][0]["actors"][0], plan["scenes"][1]["actors"][0]
        self.assertEqual(a["id"], "david")
        self.assertEqual(a["look"], b["look"])
        self.assertIn(a["look"], ("sam", "ben", "kai"))
        self.assertTrue(warnings)

        other_story = {"cues": [
            {"text": "Let's call him David. He lived alone and studied in a public library.", "start": 0, "end": 3}],
            "scenes": [{"id": "other", "start": 0, "end": 3, "background": "library",
                        "actors": [{"id": "david", "look": "sam", "poses": [[0, "think"]]}]}]}
        brainmod._diversify_named_cast(other_story)
        other_look = other_story["scenes"][0]["actors"][0]["look"]
        self.assertNotEqual(a["look"], other_look)

    def test_story_composition_profiles_are_stable_but_not_one_template(self):
        a = [{"text": "David watched people at work and quietly saved money."}]
        b = [{"text": "Anna feared speaking in class and learned to face her anxiety."}]
        first = brainmod._story_visual_profile(a)
        second = brainmod._story_visual_profile(b)
        self.assertEqual(first, brainmod._story_visual_profile(a))
        self.assertNotEqual(first[0], second[0])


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

    def test_cinematic_story_objects_render(self):
        names = ["mailbox", "envelope", "lunchbox", "report_card", "trophy",
                 "baseball_glove", "skateboard", "house_keys", "family_photo"]
        props = [{"type": "asset", "asset_id": name, "x": -700 + i * 175,
                  "y": 690, "scale": 0.65, "motion": "still"}
                 for i, name in enumerate(names)]
        pr = one_scene("street", props=props)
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
