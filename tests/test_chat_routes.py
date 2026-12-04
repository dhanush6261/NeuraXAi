import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestChatShortcuts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.memory_file = Path(temp.name) / "memory.json"
        memory_patcher = mock.patch.object(memory, "MEMORY_FILE", str(self.memory_file))
        memory_patcher.start()
        self.addCleanup(memory_patcher.stop)
        llm_patcher = mock.patch.object(
            app_module, "ask_llm_stream", return_value=iter(["A reply."])
        )
        self.llm = llm_patcher.start()
        self.addCleanup(llm_patcher.stop)
        self.client = app_module.app.test_client()

    def chat(self, message, memory_on=True):
        response = self.client.post("/chat", json={"message": message, "memory": memory_on})
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_shortcuts_reply_without_llm(self):
        cases = [
            ("Hi!", "Hello! How can I help you?"),
            ("HELLO", "Hello! How can I help you?"),
            ("good morning", "Hello! How can I help you?"),
            ("thanks", "You're welcome!"),
            ("bye", "Bye! Talk to you soon."),
            ("good night", "Bye! Talk to you soon."),
            ("who are you", "I'm NeuraXAi, a local AI assistant running on your computer."),
        ]
        for message, expected in cases:
            with self.subTest(message=message):
                self.llm.reset_mock()
                self.assertEqual(self.chat(message), expected)
                self.llm.assert_not_called()

    def test_longer_messages_go_to_llm(self):
        for message in ("high school", "hello world program in python"):
            with self.subTest(message=message):
                self.llm.reset_mock()
                self.llm.return_value = iter(["A reply."])
                self.assertEqual(self.chat(message), "A reply.")
                self.llm.assert_called_once()

    def test_memory_on_saves_shortcut_turn(self):
        self.assertEqual(self.chat("thanks"), "You're welcome!")
        self.assertEqual(memory.get_history(), "User: thanks\nAssistant: You're welcome!")

    def test_memory_on_saves_name_capture_turn(self):
        self.assertEqual(self.chat("My name is Alex"), "Got it. Your name is Alex.")
        self.assertEqual(
            memory.get_history(),
            "User: My name is Alex\nAssistant: Got it. Your name is Alex.",
        )
        self.llm.assert_not_called()

    def test_memory_off_name_capture_does_not_create_memory_file(self):
        self.assertEqual(
            self.chat("My name is Alex", memory_on=False),
            "Nice to meet you, Alex. Memory is off, so I won't remember your name.",
        )
        self.assertFalse(Path(memory.db_path()).exists())

    def test_memory_off_does_not_create_memory_file(self):
        self.assertEqual(self.chat("thanks", memory_on=False), "You're welcome!")
        self.assertFalse(Path(memory.db_path()).exists())

    def test_telugu_identity_reply(self):
        self.assertEqual(
            self.chat("నువ్వు ఎవరు"),
            "నేను NeuraXAi, మీ కంప్యూటర్ లో నడిచే లోకల్ AI అసిస్టెంట్.",
        )
        self.llm.assert_not_called()

    def test_roman_telugu_name_lookup_does_not_overwrite_saved_name(self):
        memory.save_user_name("Alex")
        for prompt in ("naa peru", "naa peru enti"):
            with self.subTest(prompt=prompt):
                self.llm.reset_mock()
                self.assertEqual(self.chat(prompt), "Alex")
                self.assertEqual(memory.get_user_name(), "Alex")
                self.llm.assert_not_called()

    def test_identity_does_not_read_saved_name(self):
        memory.save_user_name("Alex")
        with mock.patch.object(app_module, "get_user_name") as get_name:
            for memory_on in (True, False):
                with self.subTest(memory_on=memory_on):
                    self.assertEqual(
                        self.chat("who are you", memory_on=memory_on),
                        "I'm NeuraXAi, a local AI assistant running on your computer.",
                    )
            get_name.assert_not_called()


class TestChatPromptMemory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        memory_file = Path(temp.name) / "memory.json"
        memory_patcher = mock.patch.object(memory, "MEMORY_FILE", str(memory_file))
        memory_patcher.start()
        self.addCleanup(memory_patcher.stop)
        llm_patcher = mock.patch.object(
            app_module, "ask_llm_stream", return_value=iter(["A reply."])
        )
        self.llm = llm_patcher.start()
        self.addCleanup(llm_patcher.stop)
        self.client = app_module.app.test_client()

        memory.save_user_name("Alex")
        memory.save_message("user", "I like Python")
        memory.save_message("assistant", "Python is a programming language.")
        self.history_turn = "User: I like Python\nAssistant: Python is a programming language."

    def test_memory_on_passes_name_and_history_to_llm(self):
        response = self.client.post("/chat", json={"message": "Explain Python", "memory": True})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "A reply.")
        self.llm.assert_called_once()
        messages = self.llm.call_args.args[0]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("- The user's name is Alex.", messages[0]["content"])
        self.assertEqual(messages[1:-1], [
            {"role": "user", "content": "I like Python"},
            {"role": "assistant", "content": "Python is a programming language."},
        ])

    def test_memory_off_excludes_name_and_history_from_llm(self):
        response = self.client.post("/chat", json={"message": "Explain Python", "memory": False})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "A reply.")
        self.llm.assert_called_once()
        messages = self.llm.call_args.args[0]
        self.assertEqual([message["role"] for message in messages], ["system", "user"])
        self.assertNotIn("Alex", messages[0]["content"])
        self.assertNotIn("KNOWN FACTS", messages[0]["content"])


class TestChatInputValidation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_rejects_non_object_and_invalid_json_bodies(self):
        cases = (
            ([], "Request body must be a JSON object"),
            ("not json", "Request body must be a JSON object"),
        )
        for payload, expected in cases:
            with self.subTest(payload=payload):
                if isinstance(payload, str):
                    response = self.client.post(
                        "/chat", data=payload, content_type="application/json"
                    )
                else:
                    response = self.client.post("/chat", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json(), {"error": expected})

    def test_rejects_non_string_messages(self):
        for message in (None, 7, ["Explain Python"]):
            with self.subTest(message=message):
                response = self.client.post("/chat", json={"message": message})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json(), {"error": "message must be a string"})

    def test_rejects_messages_over_the_configured_limit(self):
        with mock.patch.object(app_module.config, "MAX_MESSAGE_CHARS", 4):
            response = self.client.post("/chat", json={"message": "12345"})

        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            response.get_json(), {"error": "message must not exceed 4 characters"}
        )

    def test_rejects_empty_and_whitespace_messages(self):
        with mock.patch.object(app_module, "ask_llm_stream") as llm:
            for body in ({"message": ""}, {"message": "   \t\n"}, {}):
                with self.subTest(body=body):
                    response = self.client.post("/chat", json=body)
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(
                        response.get_json(), {"error": "message must not be empty"}
                    )
        llm.assert_not_called()

    def test_rejects_oversized_body_with_json_error(self):
        limit = app_module.app.config["MAX_CONTENT_LENGTH"]
        self.assertIsNotNone(limit)
        with mock.patch.object(app_module, "ask_llm_stream") as llm:
            response = self.client.post(
                "/chat", data=b"x" * (limit + 1), content_type="application/json"
            )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json(), {"error": "Request body is too large"})
        llm.assert_not_called()

    def test_body_limit_allows_a_full_length_message(self):
        # Worst case for size: every character is an emoji, escaped as
        # "😀" (12 bytes) in the JSON body.
        message = "\U0001F600" * app_module.config.MAX_MESSAGE_CHARS
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temp) / "memory.json")
        ), mock.patch.object(
            app_module, "ask_llm_stream", return_value=iter(["OK."])
        ):
            response = self.client.post("/chat", json={"message": message, "memory": False})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_data(as_text=True), "OK.")
