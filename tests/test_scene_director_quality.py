import json
import unittest

from wiselab_svg.brain import Brain, _enforce_visual_diversity, _enforce_story_stickers, _enforce_story_aware_blocking
from wiselab_svg.asset_library import ASSET_CATALOG


class SceneDirectorQualityTests(unittest.TestCase):
    def repeated_plan(self):
        scenes = []
        for index in range(3):
            scenes.append({
                "id": "s%d" % (index + 1),
                "start": index * 4,
                "end": (index + 1) * 4,
                "text": "He sat at his desk and thought about the problem.",
                "background": "office",
                "camera": {"preset": "hold"},
                "actors": [{
                    "id": "leo", "look": "leo", "x": 0, "y": 720,
                    "view": "front", "poses": [[0, "sit+think"]]
                }],
                "props": [{"type": "workstation", "x": 200, "y": 720}]
            })
        return {"scenes": scenes}

    def test_repeated_location_gets_distinct_camera_and_blocking(self):
        plan = self.repeated_plan()
        warnings = _enforce_visual_diversity(plan)
        scenes = plan["scenes"]
        cameras = [scene["camera"]["preset"] for scene in scenes]
        views = [scene["actors"][0]["view"] for scene in scenes]
        self.assertGreaterEqual(len(set(cameras)), 2)
        self.assertGreaterEqual(len(set(views)), 2)
        self.assertTrue(warnings)

    def test_llm_plan_also_passes_through_whole_film_director(self):
        raw = self.repeated_plan()

        class FakeLLM:
            def __call__(self, system, prompt):
                return json.dumps(raw)

        narration = [
            {"text": "He sat at his desk and thought about the problem.", "start": 0, "end": 4},
            {"text": "He kept working and considered his choices.", "start": 4, "end": 8},
            {"text": "He stayed late and wondered what to do.", "start": 8, "end": 12},
        ]
        plan, report = Brain(llm=FakeLLM(), fallback=False).plan(narration)
        cameras = [scene["camera"]["preset"] for scene in plan["scenes"]]
        views = [scene["actors"][0]["view"] for scene in plan["scenes"]]
        self.assertGreaterEqual(len(set(cameras)), 2)
        self.assertGreaterEqual(len(set(views)), 2)
        self.assertEqual(report["source"], "llm")
        self.assertTrue(any("diversified" in warning for warning in report["warnings"]))


    def test_story_aware_stickers_add_relevant_objects_without_random_decoration(self):
        plan = {
            "cues": [{"text": "She checked her phone after three unanswered messages and began overthinking.",
                      "start": 0, "end": 5}],
            "scenes": [{
                "id": "s1", "start": 0, "end": 5,
                "text": "She checked her phone after three unanswered messages and began overthinking.",
                "actors": [{"id": "leo", "x": -100, "poses": [[0, "think"]]}],
                "props": [{"type": "custom_svg", "svg": "<rect x='-20' y='-20' width='40' height='40' fill='#ffffff'/><circle cx='0' cy='0' r='8' fill='#26364A'/>",
                           "x": 420, "y": 700}]
            }]
        }
        _enforce_story_stickers(plan)
        props = plan["scenes"][0]["props"]
        stickers = [p for p in props if p.get("type") == "asset"]
        self.assertEqual(len(stickers), 2)
        self.assertTrue(all(p["asset_id"] in ASSET_CATALOG for p in stickers))
        self.assertTrue(all(p.get("show") == [0, None] for p in stickers))
        self.assertTrue(all(isinstance(p.get("x"), list) and min(k[1] for k in p["x"]) >= 300 for p in stickers))
        self.assertTrue(all(isinstance(p.get("scale"), list) and p["scale"][0][1] < p["scale"][-1][1] for p in stickers))
        self.assertTrue(all(p.get("y")[0][1] > p.get("y")[-1][1] for p in stickers))

    def test_story_stickers_do_not_repeat_in_adjacent_scenes(self):
        text = "He checked his phone and worried about the unanswered messages."
        plan = {
            "cues": [{"text": text, "start": 0, "end": 8}],
            "scenes": [
                {"id": "s1", "start": 0, "end": 4, "text": text,
                 "actors": [{"id": "leo", "x": -100}], "props": []},
                {"id": "s2", "start": 4, "end": 8, "text": text,
                 "actors": [{"id": "leo", "x": -100}], "props": []}
            ]
        }
        _enforce_story_stickers(plan)
        first = {p["asset_id"] for p in plan["scenes"][0]["props"] if p.get("type") == "asset"}
        second = {p["asset_id"] for p in plan["scenes"][1]["props"] if p.get("type") == "asset"}
        self.assertTrue(first)
        self.assertTrue(second)
        self.assertFalse(first & second)


    def test_unrelated_scene_does_not_get_decorative_stickers(self):
        plan = {
            "cues": [{"text": "He waited quietly beside the window.", "start": 0, "end": 4}],
            "scenes": [{
                "id": "quiet", "start": 0, "end": 4,
                "text": "He waited quietly beside the window.",
                "actors": [{"id": "leo", "x": 0}],
                "props": []
            }]
        }
        _enforce_story_stickers(plan)
        self.assertEqual(plan["scenes"][0]["props"], [])


    def test_meeting_story_stages_two_people_facing_across_table(self):
        plan = {
            "cues": [{"text": "Everyone was shouting ideas. David was quiet. His boss asked why he had no ideas.",
                      "start": 0, "end": 5}],
            "scenes": [{
                "id": "meeting", "start": 0, "end": 5,
                "text": "At work, there was a meeting. David listened while his boss spoke.",
                "background": "bedroom",
                "actors": [{"id": "leo", "look": "leo", "x": 0, "poses": [[0, "stand"]]}],
                "props": []
            }]
        }
        warnings = _enforce_story_aware_blocking(plan)
        scene = plan["scenes"][0]
        self.assertEqual(scene["background"], "office")
        self.assertEqual(len(scene["actors"]), 2)
        david, boss = scene["actors"]
        self.assertLess(david["x"], 0)
        self.assertGreater(boss["x"], 0)
        self.assertEqual(david["flip"], 1)
        self.assertEqual(boss["flip"], -1)
        self.assertEqual(david["view"], "three_quarter")
        self.assertEqual(boss["view"], "three_quarter")
        self.assertTrue(any(p.get("type") == "custom_svg" and "M-300 -160" in p.get("svg", "")
                            for p in scene["props"]))
        self.assertTrue(warnings)


if __name__ == "__main__":
    unittest.main()
