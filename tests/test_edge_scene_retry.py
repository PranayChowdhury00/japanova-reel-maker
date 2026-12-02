"""Regression tests for retrying an intermittent scene failure without changing voice.
Run: py -3 -m unittest discover -s tests -v
"""
import asyncio
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import voice_engine


class FakeCommunicate:
    calls = []
    def __init__(self, text, voice, rate, **kwargs):
        self.text = text
        self.voice = voice
        self.kwargs = kwargs
        self.scene = 0 if text == "First scene" else 1
        self.attempt = sum(c["scene"] == self.scene for c in self.calls)
        self.calls.append({"scene": self.scene, "voice": voice, **kwargs})

    async def stream(self):
        if self.scene == 1 and self.attempt < 2:
            raise RuntimeError("NoAudioReceived")
        yield {"type": "audio", "data": b"x" * 501}
        yield {"type": "WordBoundary", "text": self.text,
               "offset": 0, "duration": 1000000}


class EdgeSceneRetryTests(unittest.TestCase):
    def test_scene_three_style_intermittent_failure_recovers(self):
        FakeCommunicate.calls = []
        fake_module = types.SimpleNamespace(Communicate=FakeCommunicate)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(sys.modules, {"edge_tts": fake_module}), \
             patch.object(voice_engine.asyncio, "sleep", return_value=None):
            paths, boundaries = asyncio.run(voice_engine.edge_generate(
                ["First scene", "Second scene"], "bn-BD-PradeepNeural", 1.05,
                Path(tmp)))
            self.assertEqual(len(paths), 2)
            self.assertTrue(all(path.stat().st_size > 300 for path in paths))
            self.assertEqual(len(boundaries), 2)
            self.assertEqual(len(FakeCommunicate.calls), 4)
            self.assertTrue(all(c["voice"] == "bn-BD-PradeepNeural"
                                for c in FakeCommunicate.calls))
            self.assertTrue(all(c["max_retries"] == 3 for c in FakeCommunicate.calls))

    def test_failing_scene_identified_without_generic_gender_switch(self):
        class AlwaysFails:
            def __init__(self, text, voice, rate, **kwargs):
                self.voice = voice
            async def stream(self):
                raise RuntimeError("NoAudioReceived")
                yield
        fake_module = types.SimpleNamespace(Communicate=AlwaysFails)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(sys.modules, {"edge_tts": fake_module}), \
             patch.object(voice_engine.asyncio, "sleep", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "scene 1 after 5 attempts"):
                asyncio.run(voice_engine.edge_generate(
                    ["বাংলা ভয়েস পরীক্ষা"], "bn-BD-PradeepNeural", 1.0, Path(tmp)))


if __name__ == "__main__":
    unittest.main()
