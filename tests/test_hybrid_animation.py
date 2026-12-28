import unittest

from wiselab_svg.brain import Brain, LLMError, SYSTEM, _enforce_animation_style_mix
from wiselab_svg.scene import PlanError, Project


class HybridAnimationStyleTests(unittest.TestCase):
    def test_project_exposes_per_scene_animation_styles(self):
        project = Project({
            "duration": 4,
            "scenes": [
                {"id": "depth", "start": 0, "end": 2, "background": "office",
                 "animation_style": "parallax_2_5d", "actors": [], "props": []},
                {"id": "comic", "start": 2, "end": 4, "background": "classroom",
                 "animation_style": "comic_panels", "actors": [], "props": []},
            ],
        })
        self.assertEqual(project.animation_styles, {"parallax_2_5d", "comic_panels"})
        self.assertEqual(project.style_spans("comic_panels"), [(2.0, 4.0)])

    def test_unknown_animation_style_is_rejected(self):
        with self.assertRaises(PlanError):
            Project({
                "duration": 2,
                "scenes": [{
                    "start": 0, "end": 2, "background": "office",
                    "animation_style": "unregistered_renderer", "actors": [], "props": [],
                }],
            })

    def test_parallax_scene_exports_three_transparent_planes(self):
        project = Project({
            "duration": 3,
            "scenes": [{
                "id": "clinic", "start": 0, "end": 3, "background": "hospital",
                "animation_style": "parallax_2_5d",
                "actors": [{"id": "anna", "look": "ava", "x": -120, "y": 720,
                            "poses": [[0, "sit+worry"]]}],
                "props": [{"type": "asset", "asset_id": "medicine_bottle",
                           "x": 210, "y": 720, "scale": 1.1, "z": 72}],
            }],
        })
        layers = project.svg_layers_at(1.0)
        self.assertEqual(set(layers), {"back", "mid", "front"})
        for svg in layers.values():
            self.assertTrue(svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
            self.assertIn('viewBox="0 0 1920 1080"', svg)
        self.assertIn("<path", layers["mid"] + layers["front"])

    def test_non_parallax_styles_remain_single_composited_frames(self):
        project = Project({
            "duration": 3,
            "scenes": [{
                "id": "clinic", "start": 0, "end": 3, "background": "hospital",
                "animation_style": "motion_graphics", "actors": [], "props": [],
            }],
        })
        layers = project.svg_layers_at(1.0)
        self.assertIn("<rect width=\"1920\" height=\"1080\"", layers["mid"])
        self.assertEqual(layers["back"].count("<rect"), 0)
        self.assertEqual(layers["front"].count("<rect"), 0)

    def test_transitions_fall_back_to_complete_frame_without_layer_gaps(self):
        project = Project({
            "duration": 4,
            "scenes": [
                {"start": 0, "end": 2, "background": "office", "actors": [], "props": [],
                 "transition": {"type": "fade", "duration": 0.5}},
                {"start": 2, "end": 4, "background": "hospital", "actors": [], "props": []},
            ],
        })
        layers = project.svg_layers_at(1.9)
        self.assertIn("<rect width=\"1920\" height=\"1080\"", layers["mid"])
        self.assertEqual(layers["back"].count("<rect"), 0)
        self.assertEqual(layers["front"].count("<rect"), 0)

    def test_rules_fallback_keeps_hybrid_story_styles(self):
        segments = [
            {"text":"Anna arrives at the clinic in Chicago.","start":0,"end":4},
            {"text":"She opens a small medicine bottle.","start":4,"end":8},
            {"text":"A nurse gives her a tablet and water.","start":8,"end":12},
            {"text":"Before the tablet, her headache feels intense.","start":12,"end":16},
            {"text":"She sits in the quiet treatment room.","start":16,"end":20},
            {"text":"After waiting, Anna reports less pain.","start":20,"end":24},
            {"text":"The brain expectation response can change perception.","start":24,"end":28},
            {"text":"Her symptoms are real, not imaginary.","start":28,"end":32},
            {"text":"The research team explains the inactive tablet.","start":32,"end":36},
            {"text":"The pill contained no active medicine.","start":36,"end":40},
            {"text":"The treatment ritual shaped her expectations.","start":40,"end":44},
            {"text":"Expectation can influence how pain is experienced.","start":44,"end":48},
            {"text":"This effect is not a magic cure.","start":48,"end":52},
            {"text":"It does not treat every illness.","start":52,"end":56},
            {"text":"Placebos must not replace appropriate medical care.","start":56,"end":60},
            {"text":"Anna understands the connection between mind and body.","start":60,"end":64},
        ]

        def unavailable_model(system, prompt):
            raise LLMError("shared free-model provider is temporarily unavailable")

        plan, report = Brain(unavailable_model, fallback=True).plan(segments)
        self.assertEqual(report["source"], "rules-fallback")
        styles = {scene["animation_style"] for scene in plan["scenes"]}
        self.assertGreaterEqual(len(styles), 3)
        self.assertIn("parallax_2_5d", styles)
        self.assertIn("comic_panels", styles)
        self.assertIn("motion_graphics", styles)

    def test_super_prompt_and_style_enforcer_select_multiple_visual_modes(self):
        for style in ("parallax_2_5d", "comic_panels", "motion_graphics",
                      "object_macro", "atmospheric_cinema"):
            self.assertIn(style, SYSTEM)
        plan = {
            "duration": 16,
            "cues": [
                {"start": 0, "end": 4, "text": "Anna opens the medicine bottle."},
                {"start": 4, "end": 8, "text": "Before and after, her symptoms feel different."},
                {"start": 8, "end": 12, "text": "The brain expectation response changes perception."},
                {"start": 12, "end": 16, "text": "The effect is not a cure."},
            ],
            "scenes": [
                {"start": i * 4, "end": (i + 1) * 4, "text": text,
                 "animation_style": "vector_cinematic", "background": "hospital",
                 "actors": [], "props": []}
                for i, text in enumerate((
                    "Anna opens a pill bottle.",
                    "Before and after her symptoms feel different.",
                    "The brain and expectation change perception.",
                    "This effect is not a cure.",
                ))
            ],
        }
        _enforce_animation_style_mix(plan)
        styles = {scene["animation_style"] for scene in plan["scenes"]}
        self.assertGreaterEqual(len(styles), 3)
        self.assertIn("parallax_2_5d", styles)
        self.assertIn("comic_panels", styles)
        self.assertIn("motion_graphics", styles)


if __name__ == "__main__":
    unittest.main()
