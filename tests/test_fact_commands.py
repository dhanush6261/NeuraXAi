import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory
from core.facts import parse


class TestFactCommands(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def chat(self, message, memory_on=True):
        return self.client.post(
            "/chat", json={"message": message, "memory": memory_on}
        ).get_data(as_text=True)

    def test_parser_examples(self):
        cases = [
            ("Remember that I know Python and Flask", ("add", "skills", ["Python", "Flask"])),
            ("My goal is to become an AI Engineer", ("add", "goals", ["to become an AI Engineer"])),
            ("What skills do I have?", ("list", "skills", None)),
            ("Remove cricket from my hobbies", ("remove", "hobbies", "cricket")),
            ("Show all my saved memories", ("all", None, None)),
        ]
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(parse(message), expected)

    def test_add_list_remove_duplicate_and_memory_off(self):
        self.assertIn("Saved Python, Flask", self.chat("Remember that I know Python and Flask"))
        self.assertEqual("Python, Flask", self.chat("What skills do I have?"))
        self.assertIn("already saved", self.chat("Remember that I know Python"))
        self.assertIn("not saved", self.chat("Remove cricket from my hobbies"))
        self.assertIn("Saved to become an AI Engineer", self.chat("My goal is to become an AI Engineer"))
        self.assertIn("skills: Python, Flask", self.chat("Show all my saved memories"))
        self.assertIn("Memory is off", self.chat("Remember that I know Django", memory_on=False))
        self.assertNotIn("Django", self.chat("What skills do I have?"))
