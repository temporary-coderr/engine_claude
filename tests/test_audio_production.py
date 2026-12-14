import os
import tempfile
import unittest
import wave
from types import SimpleNamespace

from wiselab_svg.audio import _sound_events, build_audio_bed


class AudioProductionTests(unittest.TestCase):
    def test_sound_effects_follow_scene_actions_not_every_scene(self):
        project = SimpleNamespace(scenes=[
            SimpleNamespace(start=0.0, duration=4.0,
                            d={"text": "David quietly listened to the team."}),
            SimpleNamespace(start=4.0, duration=4.0,
                            d={"text": "He opened his notebook and wrote one idea on paper."}),
            SimpleNamespace(start=8.0, duration=4.0,
                            d={"text": "He typed the final report on his laptop."}),
        ])
        events = _sound_events(project)
        self.assertEqual([kind for _, kind in events], ["paper", "typing"])
        self.assertEqual([round(t, 2) for t, _ in events], [4.55, 8.55])

    def test_audio_bed_is_valid_wav_and_matches_project_duration(self):
        project = SimpleNamespace(duration=1.25, scenes=[
            SimpleNamespace(start=0.0, duration=1.25, d={"text": "She turned a page in her notebook."})
        ])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "bed.wav")
            events = build_audio_bed(project, path)
            self.assertEqual(len(events), 1)
            with wave.open(path, "rb") as wav:
                self.assertEqual(wav.getframerate(), 16000)
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getnframes(), 20000)


if __name__ == "__main__":
    unittest.main()
