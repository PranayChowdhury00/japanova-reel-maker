"""Regression checks for gender-preserving TTS fallback policy.

Run: python -m unittest discover -s tests -v
No network or audio tools needed.
"""
import unittest
from unittest.mock import patch

import voice_engine


class VoiceGenderFallbackTests(unittest.TestCase):
    def test_male_voice_never_silently_uses_generic_backup(self):
        async def fail_edge(*args, **kwargs):
            raise RuntimeError("NoAudioReceived")

        with patch.object(voice_engine, "edge_generate", side_effect=fail_edge), \
             patch.object(voice_engine, "google_generate") as google, \
             patch.object(voice_engine.shutil, "which", return_value="ffmpeg"):
            with self.assertRaisesRegex(RuntimeError, "Generic backup is disabled"):
                voice_engine.make_voice(["বাংলা ভয়েস পরীক্ষা।"], "bn-BD-PradeepNeural", 1.0)
            google.assert_not_called()

    def test_default_is_off_for_female_voice_too(self):
        async def fail_edge(*args, **kwargs):
            raise RuntimeError("NoAudioReceived")

        with patch.object(voice_engine, "edge_generate", side_effect=fail_edge), \
             patch.object(voice_engine, "google_generate") as google, \
             patch.object(voice_engine.shutil, "which", return_value="ffmpeg"):
            with self.assertRaisesRegex(RuntimeError, "Generic backup is disabled"):
                voice_engine.make_voice(["বাংলা ভয়েস পরীক্ষা।"], "bn-BD-NabanitaNeural", 1.0)
            google.assert_not_called()

    def test_explicit_opt_in_allows_backup(self):
        async def fail_edge(*args, **kwargs):
            raise RuntimeError("NoAudioReceived")

        class FakeOutput:
            def read_bytes(self):
                return b"fake-mp3-data"

        with patch.object(voice_engine, "edge_generate", side_effect=fail_edge), \
             patch.object(voice_engine, "google_generate", return_value=["fake-path"]) as google, \
             patch.object(voice_engine, "probe_seconds", return_value=3.0), \
             patch.object(voice_engine, "_sync_audio", return_value=FakeOutput()), \
             patch.object(voice_engine.shutil, "which", return_value="ffmpeg"):
            result=voice_engine.make_voice(
                ["বাংলা ভয়েস পরীক্ষা।"], "bn-BD-PradeepNeural", 1.0,
                allow_generic_backup=True)
            google.assert_called_once()
            self.assertTrue(result["generic_backup_used"])
            self.assertIn("Google", result["provider"])

    def test_invalid_opt_in_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid generic backup"):
            voice_engine.make_voice(["test"], "bn-BD-PradeepNeural", 1.0,
                                    allow_generic_backup="false")


if __name__ == "__main__":
    unittest.main()
