"""Static regression checks for the browser's chat-session handling."""

from pathlib import Path
import re
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8")

    def test_chat_request_omits_session_id_until_sessions_load(self):
        # Sending session_id: null gets a 400; omitting it uses the default chat.
        self.assertRegex(
            self.script,
            r"\.\.\.\(\s*activeSessionId\s*===\s*null\s*\?\s*\{\}\s*:\s*\{\s*session_id\s*:\s*activeSessionId\s*\}\s*\)",
        )
        self.assertNotRegex(self.script, r"(?<!\{ )session_id\s*:\s*activeSessionId\s*\n\s*\}\)")

    def test_default_session_has_no_delete_button(self):
        self.assertRegex(self.script, r"const DEFAULT_SESSION_ID\s*=\s*1\b")
        self.assertRegex(
            self.script,
            r"if\s*\(\s*session\.id\s*!==\s*DEFAULT_SESSION_ID\s*\)\s*\{[\s\S]*?session-delete",
        )

    def test_generation_continues_when_the_user_switches_sessions(self):
        self.assertIn("const generatingSessions = new Map();", self.script)
        self.assertIn("generatingSessions.set(requestSessionId, generation);", self.script)
        self.assertIn("const generation = generatingSessions.get(sessionId);", self.script)
        self.assertIn('addMessage(generation.message, "user");', self.script)
        self.assertIn("generation.container = inFlightReply;", self.script)
        self.assertIn("generatingSessions.delete(requestSessionId);", self.script)
        self.assertNotIn("function setSessionNavigationEnabled", self.script)


if __name__ == "__main__":
    unittest.main()
