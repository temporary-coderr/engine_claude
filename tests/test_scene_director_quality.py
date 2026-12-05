import json
import unittest

from wiselab_svg.brain import Brain, _enforce_visual_diversity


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


if __name__ == "__main__":
    unittest.main()
