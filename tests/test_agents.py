"""Tests for the LLM transport dispatch (no real network)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.agents import AgentOrchestrator
from data.config import ConfigManager


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = "error text"

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, json=None, timeout=None, headers=None, stream=False):
        self.calls.append({"url": url, "json": json, "timeout": timeout, "headers": headers})
        return self.response

    def close(self):
        pass


class TestCloudOpenAI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config = ConfigManager(os.path.join(self.temp_dir.name, "config.json"))
        settings = self.config.get_config()
        settings["engine_mode"] = "cloud"
        settings["cloud_settings"].update(
            {
                "provider": "openai",
                "base_url": "https://api.example.com/v1",
                "model_name": "custom-model",
                "api_key": "secret-key",
                "max_retries": 0,
            }
        )
        self.config.save(settings)
        self.orchestrator = AgentOrchestrator(self.config)

    def tearDown(self):
        self.orchestrator.close()
        self.temp_dir.cleanup()

    def test_manual_api_url_and_key_are_used(self):
        response = FakeResponse(200, {"choices": [{"message": {"content": "bonjour"}}]})
        session = FakeSession(response)
        self.orchestrator.session = session

        result = self.orchestrator._call_llm("system prompt", "user prompt")
        self.assertEqual(result, "bonjour")

        call = session.calls[0]
        self.assertEqual(call["url"], "https://api.example.com/v1/chat/completions")
        self.assertEqual(call["headers"]["Authorization"], "Bearer secret-key")
        self.assertEqual(call["json"]["model"], "custom-model")
        self.assertEqual(call["json"]["messages"][0]["content"], "system prompt")

    def test_full_chat_completions_url_is_not_doubled(self):
        settings = self.config.get_config()
        settings["cloud_settings"]["base_url"] = "https://api.example.com/v1/chat/completions"
        self.config.save(settings)
        session = FakeSession(FakeResponse(200, {"choices": [{"message": {"content": "ok"}}]}))
        self.orchestrator.session = session

        self.orchestrator._call_llm("s", "u")
        self.assertEqual(session.calls[0]["url"], "https://api.example.com/v1/chat/completions")

    def test_missing_url_raises_actionable_error(self):
        settings = self.config.get_config()
        settings["cloud_settings"]["base_url"] = ""
        self.config.save(settings)
        with self.assertRaises(RuntimeError) as context:
            self.orchestrator._call_llm("s", "u")
        self.assertIn("API URL", str(context.exception))

    def test_auth_error_is_explained(self):
        session = FakeSession(FakeResponse(401, {"error": "invalid key"}))
        self.orchestrator.session = session
        with self.assertRaises(RuntimeError) as context:
            self.orchestrator._call_llm("s", "u")
        self.assertIn("rejected the key", str(context.exception))

    def test_gemini_provider_still_dispatches_to_gemini(self):
        settings = self.config.get_config()
        settings["cloud_settings"]["provider"] = "gemini"
        self.config.save(settings)
        called = {}

        def fake_gemini(system_prompt, user_prompt, temperature=0.3):
            called["gemini"] = True
            return "hello"

        self.orchestrator._call_cloud_gemini = fake_gemini
        self.assertEqual(self.orchestrator._call_llm("s", "u"), "hello")
        self.assertTrue(called.get("gemini"))


class TestRateLimitAndPrompts(TestCloudOpenAI):
    def _reply(self, content):
        return FakeResponse(200, {"choices": [{"message": {"content": content}}]})

    def test_rate_limit_waits_and_retries(self):
        replies = [FakeResponse(429, {"error": "slow down"}), FakeResponse(429, {}), self._reply("ok")]
        session = FakeSession(None)
        session.post = lambda *args, **kwargs: replies.pop(0)
        waits = []
        self.orchestrator.session = session
        self.orchestrator._wait = waits.append
        self.assertEqual(self.orchestrator._call_llm("s", "u"), "ok")
        self.assertEqual(waits, [5.0, 10.0])

    def test_stage_model_override(self):
        self.config.update(stage_models={"draft": "strong-model"})
        session = FakeSession(self._reply("<translation>[[1]] x</translation>"))
        self.orchestrator.session = session
        self.orchestrator.run_drafting_agent("[[1]] a", persona="PERSONA")
        self.orchestrator.run_literary_edit_agent("[[1]] a", persona="PERSONA")
        self.assertEqual([c["json"]["model"] for c in session.calls], ["strong-model", "custom-model"])
        self.assertTrue(all("PERSONA" in c["json"]["messages"][0]["content"] for c in session.calls))

    def test_brief_survives_a_misspelled_closing_tag(self):
        self.orchestrator.session = FakeSession(self._reply("<synopsis>S.</synified>\n\n<style>- plain</style>"))
        self.assertEqual(self.orchestrator.run_brief_agent("x", "y"), ("S.", "- plain"))

    def test_review_returns_new_terms(self):
        self.orchestrator.session = FakeSession(self._reply(
            "<translation>[[1]] سلمى</translation><new_terms>\n- Salma => سلمى\n</new_terms>"))
        text, terms = self.orchestrator.run_review_agent("[[1]] Salma", "[[1]] x", persona="PERSONA")
        self.assertEqual((text, terms), ("[[1]] سلمى", [("Salma", "سلمى")]))

    def test_analysis_and_check_read_json(self):
        self.orchestrator.session = FakeSession(self._reply(
            'Sure!\n```json\n{"summary": "S", "characters": [{"source": "A", "target": "B"}, 3],}\n```'))
        self.assertEqual(self.orchestrator.run_analysis_agent("text")["characters"], [{"source": "A", "target": "B"}])
        self.orchestrator.session = FakeSession(self._reply('{"issues": [{"p": 1, "note": "n"}]}'))
        self.assertEqual(len(self.orchestrator.run_check_agent("a", "b")), 1)
        self.orchestrator.session = FakeSession(self._reply("no json"))
        with self.assertRaises(ValueError):
            self.orchestrator.run_analysis_agent("text")


if __name__ == "__main__":
    unittest.main()
