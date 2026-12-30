import os
import tempfile
import unittest
import wave
from array import array

from wiselab_svg.audio import build_sound_events, write_soundscape
from wiselab_svg.brain import _enforce_money_visuals, SYSTEM
from wiselab_svg.scene import Project


class FinanceVisualTests(unittest.TestCase):
    def test_savings_beat_gets_cash_and_piggy_bank_objects(self):
        plan = {
            "duration": 7,
            "cues": [{"start": 0, "end": 7, "text": "He saved part of his paycheck every week."}],
            "scenes": [{"start": 0, "end": 7, "actors": [{"id": "david", "x": 0}], "props": []}],
        }
        _enforce_money_visuals(plan)
        assets = {p.get("asset_id") for p in plan["scenes"][0]["props"]}
        self.assertIn("cash_stack", assets)
        self.assertIn("piggy_bank", assets)

    def test_spending_beat_uses_a_receipt_or_card_with_cash(self):
        plan = {
            "duration": 5,
            "cues": [{"start": 0, "end": 5, "text": "He paid with a credit card at checkout."}],
            "scenes": [{"start": 0, "end": 5, "actors": [], "props": []}],
        }
        _enforce_money_visuals(plan)
        assets = {p.get("asset_id") for p in plan["scenes"][0]["props"]}
        self.assertIn("cash_stack", assets)
        self.assertIn("credit_card", assets)

    def test_finance_prompt_requires_literal_objects_and_matching_actions(self):
        self.assertIn("FINANCIAL OBJECTS MUST BE LITERAL", SYSTEM)
        self.assertIn("cash moving toward a piggy_bank", SYSTEM)
        self.assertIn("actor.actions", SYSTEM)

    def test_cue_text_produces_financial_and_context_sound_effects(self):
        project = Project({
            "duration": 14,
            "cues": [
                {"start": 0, "end": 4, "text": "He opened his paycheck and counted the cash."},
                {"start": 4, "end": 8, "text": "Then he deposited money into savings."},
                {"start": 8, "end": 11, "text": "He tapped his credit card at checkout."},
                {"start": 11, "end": 14, "text": "His phone rang."},
            ],
            "scenes": [{"start": 0, "end": 14, "background": "office", "actors": [], "props": []}],
        })
        kinds = [event["kind"] for event in build_sound_events(project)]
        self.assertIn("cash", kinds)
        self.assertIn("deposit", kinds)
        self.assertIn("card", kinds)
        self.assertIn("phone", kinds)

    def test_soundscape_is_valid_non_silent_and_matches_project_duration(self):
        project = Project({
            "duration": 3,
            "cues": [{"start": 0, "end": 2, "text": "He counted his cash."}],
            "scenes": [{"start": 0, "end": 3, "background": "office", "actors": [], "props": []}],
        })
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "soundscape.wav")
            write_soundscape(project, path, music=True, sound_effects=True)
            with wave.open(path, "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getframerate(), 22050)
                self.assertAlmostEqual(wav.getnframes() / wav.getframerate(), 3, delta=0.05)
                samples = array("h")
                samples.frombytes(wav.readframes(wav.getnframes()))
                self.assertGreater(max(abs(x) for x in samples), 100)

    def test_platform_story_triggers_distinct_story_specific_effects(self):
        texts = [
            "The train rolled in and the train doors slid shut.",
            "Daniel's footsteps slowed beside the bench.",
            "Two coins rolled across the station floor.",
            "Inside the wallet was folded cash.",
            "A paper receipt showed the name of a nearby cafe.",
            "He took out his phone and called the number.",
            "The station door swung open.",
            "A taxi pulled away from the curb.",
            "Daniel realized the responsibility was his.",
        ]
        cues = [
            {"start": index * 3.0, "end": index * 3.0 + 2.5, "text": value}
            for index, value in enumerate(texts)
        ]
        project = Project({
            "duration": 27,
            "cues": cues,
            "scenes": [{"start": 0, "end": 27, "background": "station", "actors": [], "props": []}],
        })
        kinds = [event["kind"] for event in build_sound_events(project)]
        for expected in ("train", "steps", "coin", "cash", "paper", "phone", "door", "car", "chime"):
            self.assertIn(expected, kinds, "missing sound cue: %s" % expected)

    def test_music_bed_is_audible_without_sound_effects(self):
        project = Project({
            "duration": 4,
            "cues": [],
            "scenes": [{"start": 0, "end": 4, "background": "station", "actors": [], "props": []}],
        })
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "music-only.wav")
            write_soundscape(project, path, music=True, sound_effects=False)
            with wave.open(path, "rb") as wav:
                samples = array("h")
                samples.frombytes(wav.readframes(wav.getnframes()))
            rms = (sum(value * value for value in samples) / max(1, len(samples))) ** 0.5
            self.assertGreater(rms, 900, "music bed is too quiet to be reliably audible")

    def test_music_and_sfx_can_be_disabled_without_breaking_output(self):
        project = Project({
            "duration": 1.5,
            "cues": [{"start": 0, "end": 1.5, "text": "He counted his cash."}],
            "scenes": [{"start": 0, "end": 1.5, "background": "office", "actors": [], "props": []}],
        })
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "silence.wav")
            write_soundscape(project, path, music=False, sound_effects=False)
            with wave.open(path, "rb") as wav:
                samples = array("h")
                samples.frombytes(wav.readframes(wav.getnframes()))
            self.assertEqual(max(abs(x) for x in samples), 0)


