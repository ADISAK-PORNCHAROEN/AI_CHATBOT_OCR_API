import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient


class DirectChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_service = types.ModuleType("services.chatService")
        fake_service.ChatService = object
        with patch.dict(sys.modules, {"services.chatService": fake_service}):
            from controller.chatController import router, gemini_chat
        cls.gemini_chat = gemini_chat
        app = FastAPI()
        app.include_router(router)
        cls.client = TestClient(app)

    def test_direct_chat_passes_messages_and_returns_answer(self):
        body = {"messages": [{"role": "system", "content": "Be concise"}, {"role": "user", "content": "Hello"}]}
        with patch.object(self.gemini_chat, "generate_response", return_value="Hello back") as generate:
            response = self.client.post("/api/v1/chat/completions", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"answer": "Hello back"})
        self.assertEqual(generate.call_args.kwargs["system_instruction"], "Be concise")
        self.assertEqual(generate.call_args.kwargs["contents"][0].parts[0].text, "Hello")

    def test_invalid_messages_and_provider_error(self):
        self.assertEqual(self.client.post("/api/v1/chat/completions", json={"messages": []}).status_code, 422)
        with patch.object(self.gemini_chat, "generate_response", side_effect=self.gemini_chat.GeminiChatError("Gemini chat completion failed (upstream HTTP 503)")):
            response = self.client.post("/api/v1/chat/completions", json={"messages": [{"role": "user", "content": "Hello"}]})
        self.assertEqual(response.status_code, 503)

    def test_openapi_contains_example_and_response(self):
        self.assertEqual(self.client.get("/docs").status_code, 200)
        schema = self.client.get("/openapi.json").json()
        operation = schema["paths"]["/api/v1/chat/completions"]["post"]
        example = operation["requestBody"]["content"]["application/json"]["examples"]["synthetic_record"]["value"]
        self.assertEqual([message["role"] for message in example["messages"]], ["system", "user"])
        self.assertIn("example", operation["responses"]["200"]["content"]["application/json"])


if __name__ == "__main__":
    unittest.main()
