import asyncio
import importlib.util
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException, UploadFile

from helpers.ocr_client import OCRServiceError


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ChatUploadFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_embedding = types.ModuleType("helpers.embedding")
        fake_embedding.add_documents = Mock()
        fake_embedding.generate_response = Mock(return_value="Synthetic answer")
        with patch.dict(sys.modules, {"helpers.embedding": fake_embedding}):
            spec = importlib.util.spec_from_file_location(
                "_chat_service_upload_test", PROJECT_ROOT / "services" / "chatService.py"
            )
            cls.service_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.service_module)
        cls.embedding = fake_embedding

    def setUp(self):
        self.embedding.add_documents.reset_mock()
        self.embedding.generate_response.reset_mock()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.uploads = patch.object(self.service_module, "UPLOAD_FOLDER", self.temp_dir.name)
        self.uploads.start()
        self.addCleanup(self.uploads.stop)

    def make_upload(self):
        return UploadFile(
            filename="synthetic.pdf",
            file=io.BytesIO(b"synthetic upload bytes"),
        )

    def test_upload_ocr_text_is_embedded_and_existing_response_shape_is_kept(self):
        with patch.object(
            self.service_module.OCRClient,
            "extract_text",
            return_value="Synthetic verification token: RAGTEST-7F3C",
        ) as extract_text:
            response = asyncio.run(
                self.service_module.ChatService.process_chat(
                    "What is in the document?", self.make_upload()
                )
            )

        self.assertEqual(response["answer"], "Synthetic answer")
        self.assertEqual(response["filename"], "synthetic.pdf")
        self.assertRegex(response["process_time"], r"^\d+\.\d{2}s$")
        self.assertEqual(set(response), {"answer", "process_time", "filename"})
        extract_text.assert_called_once()
        self.embedding.add_documents.assert_called_once_with(
            "Synthetic verification token: RAGTEST-7F3C"
        )
        self.embedding.generate_response.assert_called_once_with("What is in the document?")

    def test_ocr_error_returns_safe_http_error_without_database_insert(self):
        with patch.object(
            self.service_module.OCRClient,
            "extract_text",
            side_effect=OCRServiceError("OCR service returned HTTP 503"),
        ):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(
                    self.service_module.ChatService.process_chat(
                        "Synthetic question", self.make_upload()
                    )
                )

        self.assertEqual(raised.exception.status_code, 500)
        self.assertEqual(raised.exception.detail, "OCR service returned HTTP 503")
        self.embedding.add_documents.assert_not_called()
        self.embedding.generate_response.assert_not_called()


if __name__ == "__main__":
    unittest.main()
