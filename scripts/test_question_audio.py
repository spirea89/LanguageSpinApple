import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import generate_question_audio as audio


class AudioGenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.content = root / "content.json"
        self.content.write_text(json.dumps({"categories": [{"questions": [
            {"prompt": "Wie geht es dir?"}, {"prompt": "Was machst du?"},
            {"prompt": "Wie geht es dir?"}]}]}))
        self.args = argparse.Namespace(content=self.content, output=root / "audio",
            voice_id="voice1", limit=0, max_characters=1000, dry_run=False)

    @staticmethod
    def fake_generate(text, voice, key, destination):
        destination.write_bytes(b"mock-audio:" + text.encode())

    @patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test-key"})
    @patch.object(audio.shutil, "which", return_value="ffprobe")
    def test_duplicates_and_reruns_cost_nothing(self, _):
        with patch.object(audio, "generate", side_effect=self.fake_generate) as generate:
            audio.run(self.args)
            self.assertEqual(generate.call_count, 2)
            audio.run(self.args)
            self.assertEqual(generate.call_count, 2)
        self.assertNotEqual(audio.filename("Hallo", "voice1"), audio.filename("Hallo", "voice2"))
        self.assertNotEqual(audio.filename("Hallo", "voice1"), audio.filename("Hallo!", "voice1"))

    def test_budget_fails_before_network(self):
        self.args.max_characters = 1
        with patch.object(audio, "generate") as generate:
            with self.assertRaises(ValueError):
                audio.run(self.args)
            generate.assert_not_called()

    @patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test-key"})
    @patch.object(audio.shutil, "which", return_value="ffprobe")
    def test_partial_run_keeps_completed_recording(self, _):
        def partial(text, voice, key, path):
            if text == "Was machst du?":
                raise RuntimeError("quota exhausted")
            self.fake_generate(text, voice, key, path)
        with patch.object(audio, "generate", side_effect=partial):
            with self.assertRaises(RuntimeError):
                audio.run(self.args)
        saved = json.loads((self.args.output / "manifest.json").read_text())
        self.assertEqual(list(saved["recordings"]), ["Wie geht es dir?"])
        with patch.object(audio, "generate", side_effect=self.fake_generate) as generate:
            audio.run(self.args)
            self.assertEqual(generate.call_count, 1)


if __name__ == "__main__":
    unittest.main()
