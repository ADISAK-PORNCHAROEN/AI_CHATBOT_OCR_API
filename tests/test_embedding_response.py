import io
import os
import sys
import types
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch


class FakeGeminiClient:
    def __init__(self, chunks=None, error=None):
        self.chunks = chunks or []
        self.error = error
        self.request = None
        self.closed = False
        self.models = SimpleNamespace(generate_content_stream=self.generate_content_stream)

    def generate_content_stream(self, **request):
        self.request = request
        if self.error is not None:
            raise self.error
        return iter(self.chunks)

    def close(self):
        self.closed = True


class GenerateResponseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_db = types.ModuleType("db")
        fake_db.getConnection = lambda: SimpleNamespace(cursor=lambda: object())
        fake_sentence_transformers = types.ModuleType("sentence_transformers")
        fake_sentence_transformers.SentenceTransformer = lambda *args, **kwargs: object()
        with patch.dict(
            sys.modules,
            {
                "db": fake_db,
                "sentence_transformers": fake_sentence_transformers,
            },
        ):
            from helpers import embedding

        cls.embedding = embedding
        cls.gemini_chat = embedding.gemini_chat

    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "test-only-gemini-key",
                "GEMINI_MODEL": "gemma-4-26b-a4b-it",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.gemini_chat.close_client()
        self.addCleanup(self.gemini_chat.close_client)

        self.retrieval_patch = patch.object(
            self.embedding,
            "query_documents",
            return_value=[("Synthetic retrieved context", 0.1, 1)],
        )
        self.retrieval = self.retrieval_patch.start()
        self.addCleanup(self.retrieval_patch.stop)

    def test_joins_stream_chunks_and_uses_bounded_gemini_request(self):
        client = FakeGeminiClient(
            chunks=[
                SimpleNamespace(text="Readable "),
                SimpleNamespace(text=None),
                SimpleNamespace(text="synthetic answer."),
            ]
        )
        stdout = io.StringIO()

        with patch.object(self.gemini_chat.genai, "Client", return_value=client) as factory:
            with redirect_stdout(stdout):
                answer = self.embedding.generate_response("Synthetic question")

        self.assertEqual(answer, "Readable synthetic answer.")
        self.assertEqual(self.retrieval.call_args.args, ("Synthetic question", 5))
        factory.assert_called_once()
        options = factory.call_args.kwargs["http_options"]
        self.assertEqual(options.timeout, 60_000)
        self.assertEqual(options.retry_options.attempts, 1)
        self.assertEqual(client.request["model"], "gemma-4-26b-a4b-it")
        self.assertEqual(client.request["contents"].count("Synthetic question"), 1)
        self.assertIn("Synthetic retrieved context", client.request["contents"])
        self.assertNotIn("PRIVATE DB DOCUMENT", client.request["contents"])
        self.assertEqual(client.request["config"].max_output_tokens, 4096)
        self.assertEqual(client.request["config"].temperature, 0.3)
        self.assertEqual(client.request["config"].top_p, 0.9)
        self.assertIn("Gemini response completed", stdout.getvalue())

    def test_rejects_an_empty_stream(self):
        client = FakeGeminiClient(chunks=[])

        with patch.object(self.gemini_chat.genai, "Client", return_value=client):
            with self.assertRaises(self.gemini_chat.GeminiChatError) as raised:
                self.embedding.generate_response("Synthetic question")

        self.assertEqual(
            str(raised.exception),
            "Gemini chat completion returned an empty answer",
        )

    def test_rejects_whitespace_only_output(self):
        client = FakeGeminiClient(
            chunks=[SimpleNamespace(text="  "), SimpleNamespace(text="\n\t")]
        )

        with patch.object(self.gemini_chat.genai, "Client", return_value=client):
            with self.assertRaises(self.gemini_chat.GeminiChatError) as raised:
                self.embedding.generate_response("Synthetic question")

        self.assertEqual(
            str(raised.exception),
            "Gemini chat completion returned an empty answer",
        )

    def test_missing_key_returns_safe_configuration_error_without_client_init(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "  "}), patch.object(
            self.gemini_chat.genai, "Client"
        ) as factory:
            with self.assertRaises(self.gemini_chat.GeminiChatError) as raised:
                self.embedding.generate_response("Synthetic question")

        factory.assert_not_called()
        self.assertEqual(
            str(raised.exception),
            "Gemini chat is not configured: set GEMINI_API_KEY",
        )

    def test_provider_failure_does_not_expose_provider_data(self):
        api_key = "test-only-gemini-key"
        prompt_fragment = "Synthetic question"
        document_fragment = "PRIVATE DB DOCUMENT"
        original_error = RuntimeError(
            f"private provider response {api_key} {prompt_fragment} {document_fragment}"
        )
        client = FakeGeminiClient(error=original_error)

        with patch.object(self.gemini_chat.genai, "Client", return_value=client):
            with self.assertLogs("helpers.gemini_chat", level="ERROR") as logs:
                with self.assertRaises(self.gemini_chat.GeminiChatError) as raised:
                    self.embedding.generate_response(prompt_fragment)

        self.assertEqual(str(raised.exception), "Gemini chat completion failed")
        self.assertIs(raised.exception.__cause__, original_error)
        logged_output = "\n".join(logs.output)
        for private_value in (str(original_error), api_key, prompt_fragment, document_fragment):
            self.assertNotIn(private_value, str(raised.exception))
            self.assertNotIn(private_value, logged_output)

    def test_preserves_upstream_http_status_safely(self):
        original_error = RuntimeError("private synthetic provider detail")
        original_error.code = 429
        client = FakeGeminiClient(error=original_error)

        with patch.object(self.gemini_chat.genai, "Client", return_value=client):
            with self.assertRaises(self.gemini_chat.GeminiChatError) as raised:
                self.embedding.generate_response("Synthetic question")

        self.assertEqual(
            str(raised.exception),
            "Gemini chat completion failed (upstream HTTP 429)",
        )
        self.assertIs(raised.exception.__cause__, original_error)

    def test_returns_no_document_fallback_without_calling_gemini(self):
        expected = (
            "ขณะนี้ยังไม่มีข้อมูลหรือเอกสารปรากฏในระบบครับ "
            "หากคุณต้องการให้ฉันวิเคราะห์หรือสรุปข้อมูล กรุณาส่งเนื้อหาหรืออัปโหลดเอกสารเข้ามาได้เลยครับ "
            "ฉันพร้อมที่จะดำเนินการตามคำสั่งทันทีที่ได้รับข้อมูลครับ"
        )

        with patch.object(self.embedding, "query_documents", return_value=[]), patch.object(
            self.gemini_chat, "generate_response"
        ) as generate_answer:
            answer = self.embedding.generate_response("Synthetic question")

        self.assertEqual(answer, expected)
        generate_answer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
