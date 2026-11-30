import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestFactsApi(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_list_edit_and_delete_individual_fact(self):
        memory.save_user_name("Alex")
        memory.add_fact("skills", "Python")

        response = self.client.get("/facts")
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            {"category": "skills", "value": "Python"},
            response.get_json()["facts"],
        )

        response = self.client.put(
            "/facts",
            json={"category": "skills", "previous_value": "Python", "value": "Flask"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(memory.get_facts()["skills"], ["Flask"])

        response = self.client.delete(
            "/facts", json={"category": "skills", "value": "Flask"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("skills", memory.get_facts())

    def test_editing_name_changes_name_lookup(self):
        memory.save_user_name("Alex")
        response = self.client.put(
            "/facts",
            json={"category": "user_name", "value": "Sam"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(memory.get_user_name(), "Sam")

    def test_delete_all_memory_resets_facts_messages_and_sessions(self):
        memory.save_user_name("Alex")
        memory.add_fact("skills", "Python")
        session = memory.create_session()["id"]
        memory.save_message("user", "Remember this", session)

        response = self.client.delete("/memory")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(memory.list_memory_facts(), [])
        self.assertEqual(memory.get_session_messages(1), [])
        self.assertEqual(memory.list_sessions(), [{"id": 1, "title": "Default"}])


if __name__ == "__main__":
    unittest.main()
