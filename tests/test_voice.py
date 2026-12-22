"""Tests for Stage 11 push-to-talk voice assistant backend and UI contract."""

import io
import pathlib
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from core.voice import map_voice_language, validate_audio_upload


class VoiceAssistantTests(unittest.TestCase):
    def setUp(self):
        self.client = neurax_app.app.test_client()

    def test_map_voice_language_supports_telugu_and_english(self):
        self.assertEqual(map_voice_language("telugu"), "te-IN")
        self.assertEqual(map_voice_language("te-IN"), "te-IN")
        self.assertEqual(map_voice_language("english"), "en-US")
        self.assertEqual(map_voice_language(None), "en-US")

    def test_validate_audio_upload_enforces_extension_non_empty_and_size(self):
        name, data = validate_audio_upload("../clip.wav", b"RIFF1234")
        self.assertEqual(name, "clip.wav")
        self.assertEqual(data, b"RIFF1234")

        with self.assertRaises(ValueError):
            validate_audio_upload("bad.exe", b"123")
        with self.assertRaises(ValueError):
            validate_audio_upload("empty.wav", b"")
        with patch.object(config, "MAX_VOICE_BYTES", 4):
            with self.assertRaises(ValueError):
                validate_audio_upload("big.wav", b"12345")

    def test_voice_status_endpoint(self):
        resp = self.client.get("/voice/status")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertTrue(payload["push_to_talk"])
        self.assertIn("te-IN", payload["supported_languages"])
        self.assertIn("en-US", payload["supported_languages"])

    def test_voice_transcribe_validation_and_mocked_success(self):
        missing = self.client.post("/voice/transcribe", data={})
        self.assertEqual(missing.status_code, 400)

        bad_ext = self.client.post(
            "/voice/transcribe",
            data={"audio": (io.BytesIO(b"hello"), "notes.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_ext.status_code, 400)

        with patch.object(config, "VOICE_ENABLED", False):
            disabled = self.client.post(
                "/voice/transcribe",
                data={"audio": (io.BytesIO(b"RIFF"), "sample.wav")},
                content_type="multipart/form-data",
            )
            self.assertEqual(disabled.status_code, 403)

        unconfigured = self.client.post(
            "/voice/transcribe",
            data={"audio": (io.BytesIO(b"RIFF"), "sample.wav"), "language": "telugu"},
            content_type="multipart/form-data",
        )
        self.assertEqual(unconfigured.status_code, 503)

        with patch("app.transcribe_audio", return_value={"text": "namaskaram", "language": "te-IN"}):
            ok = self.client.post(
                "/voice/transcribe",
                data={"audio": (io.BytesIO(b"RIFF"), "sample.wav"), "language": "telugu"},
                content_type="multipart/form-data",
            )
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.get_json()["text"], "namaskaram")

    def test_voice_speak_validation_and_mocked_success(self):
        bad = self.client.post("/voice/speak", json={"text": "   "})
        self.assertEqual(bad.status_code, 400)

        with patch.object(config, "VOICE_ENABLED", False):
            disabled = self.client.post("/voice/speak", json={"text": "hello"})
            self.assertEqual(disabled.status_code, 403)

        unconfigured = self.client.post("/voice/speak", json={"text": "hello"})
        self.assertEqual(unconfigured.status_code, 503)

        with patch("app.synthesize_speech", return_value=b"RIFFWAV"):
            ok = self.client.post("/voice/speak", json={"text": "hello", "language": "english"})
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.mimetype, "audio/wav")
            self.assertEqual(ok.data, b"RIFFWAV")

    def test_frontend_voice_controls_contract(self):
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        self.assertIn('id="voice-mic-btn"', html)
        self.assertIn('id="voice-tts-toggle"', html)
        self.assertNotIn('id="voice-tts-toggle" checked', html)
        self.assertIn("neuraxai.voice_tts", js)
        self.assertIn("SpeechRecognition", js)
        self.assertIn("speechSynthesis", js)


if __name__ == "__main__":
    unittest.main()
