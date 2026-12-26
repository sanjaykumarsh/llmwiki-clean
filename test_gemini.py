"""Tests for the Gemini features, using a stand-in for Google's service."""
import json
import os
import unittest
from types import SimpleNamespace
from unittest import mock

import agent


class AskGeminiTests(unittest.TestCase):
    def ask(self, text):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                mock.patch.object(agent.genai, "Client") as client:
            generate = client.return_value.models.generate_content
            generate.return_value = SimpleNamespace(text=text)
            answer = agent.ask_gemini("a prompt", "a-model")
        client.assert_called_once_with(api_key="test-key")
        return answer, generate.call_args.kwargs

    def test_prompt_model_and_json_format_are_sent(self):
        answer, sent = self.ask(json.dumps({"answer": "42"}))
        self.assertEqual(answer, {"answer": "42"})
        self.assertEqual((sent["model"], sent["contents"]), ("a-model", "a prompt"))
        self.assertEqual(sent["config"].response_mime_type, "application/json")

    def test_blocked_answer_gives_a_clear_error(self):
        with self.assertRaisesRegex(ValueError, "empty answer"):
            self.ask(None)

    def test_missing_key_gives_a_clear_error(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                agent.ask_gemini("a prompt", "a-model")


if __name__ == "__main__":
    unittest.main()
