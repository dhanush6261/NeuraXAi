import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestConversationSearch(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_search_returns_old_session_title_and_highlighted_snippet(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "Discuss Flask blueprints today", session_id)

        response = self.client.get("/search?q=Flask")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()["results"][0]
        self.assertEqual(result["session_id"], session_id)
        self.assertEqual(result["title"], "Discuss Flask blueprints today")
        self.assertIn("<mark>Flask</mark>", result["snippet"])
        self.assertIn("created_at", result)

    def test_deleted_session_messages_and_invalid_syntax_return_no_results(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "A removable search phrase", session_id)
        self.assertTrue(memory.delete_session(session_id))

        self.assertEqual(self.client.get("/search?q=removable").get_json(), {"results": []})
        self.assertEqual(self.client.get('/search?q="unterminated').get_json(), {"results": []})


if __name__ == "__main__":
    unittest.main()
