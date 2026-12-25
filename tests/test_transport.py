"""Model transport against a real local HTTP server: streaming, Stop, retries, Gemini."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.agents import AgentOrchestrator, BlockedError, OutputTruncatedError, TransportError
from data.config import ConfigManager


def event(text="", finish=None, **delta) -> bytes:
    choice = {"delta": {"content": text, **delta}, "finish_reason": finish}
    return b"data: " + json.dumps({"choices": [choice]}).encode() + b"\n\n"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers["Content-Length"])
        self.server.requests.append((self.path, json.loads(self.rfile.read(size))))
        self.server.reply(self)

    def stream(self, *parts):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part in parts:
            if callable(part):
                part()
            else:
                self.wfile.write(part)
                self.wfile.flush()

    def answer(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class TestTransport(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.requests = []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.temp = tempfile.TemporaryDirectory()
        self.config = ConfigManager(os.path.join(self.temp.name, "config.json"))
        self.config.config["local_settings"].update(base_url=self.url + "/v1", max_retries=1)
        self.stop = threading.Event()
        self.agent = AgentOrchestrator(self.config, self.stop)
        self.waits = []
        self.agent._wait = self.waits.append

    def tearDown(self):
        self.agent.close()
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def _reply(self, function):
        self.server.reply = function

    def test_streamed_answer_is_joined(self):
        self._reply(lambda h: h.stream(b": ping\n\n", event("مرح"), event("با"), event(finish="stop"),
                                       b"data: [DONE]\n\n"))
        self.assertEqual(self.agent._call_llm("s", "u"), "مرحبا")
        self.assertTrue(self.server.requests[0][1]["stream"])

    def test_server_without_streaming_still_works(self):
        self._reply(lambda h: h.answer({"choices": [{"message": {"content": "plain"}}]}))
        self.assertEqual(self.agent._call_llm("s", "u"), "plain")

    def test_cut_off_answer_is_reported(self):
        self._reply(lambda h: h.stream(event("half"), event(finish="length"), b"data: [DONE]\n\n"))
        with self.assertRaises(OutputTruncatedError) as context:
            self.agent._call_llm("s", "u")
        self.assertIn("half", context.exception.partial)

    def test_broken_stream_is_retried_and_never_accepted(self):
        self._reply(lambda h: h.stream(event("half")))
        with self.assertRaises(TransportError):
            self.agent._call_llm("s", "u")
        self.assertEqual(len(self.server.requests), 2)
        self.assertEqual(self.waits, [3])   # it waits before trying again

    def test_error_inside_the_stream(self):
        self._reply(lambda h: h.stream(b'data: {"error": "context too long"}\n\n'))
        with self.assertRaisesRegex(TransportError, "context too long"):
            self.agent._call_llm("s", "u")

    def test_stop_interrupts_a_silent_model(self):
        release = threading.Event()
        self._reply(lambda h: release.wait(20))
        threading.Timer(0.3, self.stop.set).start()
        started = time.monotonic()
        with self.assertRaisesRegex(TransportError, "stopped"):
            self.agent._call_llm("s", "u")
        self.assertLess(time.monotonic() - started, 3)
        release.set()

    def test_stop_disconnects_so_the_server_stops_generating(self):
        disconnected = threading.Event()

        def endless(handler):
            try:
                handler.stream()
                for _ in range(400):
                    handler.wfile.write(event("word " * 200))
                    handler.wfile.flush()
                    time.sleep(0.02)
            except OSError:
                disconnected.set()

        self._reply(endless)
        threading.Timer(0.3, self.stop.set).start()
        with self.assertRaises(TransportError):
            self.agent._call_llm("s", "u")
        self.assertTrue(disconnected.wait(5))


class TestGemini(TestTransport):
    """Uses the real SDK against the local server."""

    def setUp(self):
        super().setUp()
        try:
            import google.genai  # noqa: F401
        except ImportError:
            self.skipTest("google-genai is not installed")
        self.config.config["engine_mode"] = "cloud"
        self.config.config["cloud_settings"].update(provider="gemini", api_key="k", max_retries=0)
        patch = mock.patch.dict(os.environ, {"GOOGLE_GEMINI_BASE_URL": self.url})
        patch.start()
        self.addCleanup(patch.stop)

    def _answer(self, text, reason="STOP"):
        parts = [{"text": text}] if text else []
        self._reply(lambda h: h.answer({"candidates": [
            {"content": {"role": "model", "parts": parts}, "finishReason": reason}]}))

    def test_request_shape(self):
        self._answer("مرحبا")
        self.assertEqual(self.agent._call_llm("system", "user"), "مرحبا")
        path, body = self.server.requests[0]
        self.assertIn("gemini-3.8-flash:generateContent", path)
        self.assertEqual(body["systemInstruction"]["parts"][0]["text"], "system")
        self.assertNotIn("temperature", body.get("generationConfig", {}))
        self.config.config["cloud_settings"]["model_name"] = "gemini-2.5-flash"
        self.agent._call_llm("system", "user", temperature=0.2)
        self.assertEqual(self.server.requests[1][1]["generationConfig"]["temperature"], 0.2)

    def test_blocked_and_cut_off_answers(self):
        self._answer("", "SAFETY")
        with self.assertRaises(BlockedError):
            self.agent._call_llm("s", "u")
        self._answer("half", "MAX_TOKENS")
        with self.assertRaises(OutputTruncatedError):
            self.agent._call_llm("s", "u")

    def test_retired_model_is_explained(self):
        self._reply(lambda h: h.answer({"error": {"code": 404, "message": "gone", "status": "NOT_FOUND"}}, 404))
        with self.assertRaisesRegex(TransportError, "choose another model"):
            self.agent._call_llm("s", "u")

    # Covered by the parent class for chat-completions servers.
    test_streamed_answer_is_joined = test_server_without_streaming_still_works = None
    test_cut_off_answer_is_reported = test_broken_stream_is_retried_and_never_accepted = None
    test_error_inside_the_stream = test_stop_disconnects_so_the_server_stops_generating = None


if __name__ == "__main__":
    unittest.main()
