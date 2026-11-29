import io
import json
import os
import tempfile
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from helpers import ocr_client
from helpers.helper import allowed_file


JOB_ID = "c6df7757-1bba-4cc5-b5d0-779c0ceebef2"


class FakeResponse:
    def __init__(self, status, payload=b""):
        self.status = status
        self.payload = payload

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def json_response(status, payload):
    return FakeResponse(status, json.dumps(payload).encode("utf-8"))


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class OCRClientTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.file_path = os.path.join(self.temp_dir.name, "synthetic.pdf")
        with open(self.file_path, "wb") as document:
            document.write(b"synthetic pdf bytes")

    def run_with_opener(self, opener, *, patch_sleep=True):
        opener_patch = patch.object(ocr_client, "build_opener", return_value=opener)
        opener_patch.start()
        self.addCleanup(opener_patch.stop)
        sleep_patch = patch.object(ocr_client.time, "sleep")
        if patch_sleep:
            sleep_patch.start()
            self.addCleanup(sleep_patch.stop)
        client = ocr_client.OCRClient("http://ocr.example.test")
        self.client = client
        return client.extract_text(self.file_path, "synthetic.pdf")

    def test_submits_one_pdf_collects_completed_pages_in_order_and_deletes_job(self):
        opener = FakeOpener(
            [
                json_response(
                    200,
                    {
                        "supported_media_types": ["application/pdf"],
                        "max_upload_bytes": 20 * 1024 * 1024,
                    },
                ),
                json_response(202, {"id": JOB_ID, "status": "queued"}),
                json_response(200, {"id": JOB_ID, "status": "processing"}),
                json_response(200, {"id": JOB_ID, "status": "completed"}),
                json_response(
                    200,
                    {
                        "pages": [
                            {"page_number": 2, "status": "completed", "original_text": "Page two"},
                            {
                                "page_number": 1,
                                "status": "completed",
                                "original_text": "  ",
                                "lines": [{"text": "Page one"}],
                            },
                            {"page_number": 3, "status": "failed", "original_text": "ignored"},
                        ]
                    },
                ),
                FakeResponse(204),
            ]
        )

        self.assertEqual(
            self.run_with_opener(opener),
            "Page one\nPage two",
        )
        requests = [request for request, _timeout in opener.requests]
        self.assertEqual([request.get_method() for request in requests], ["GET", "POST", "GET", "GET", "GET", "DELETE"])
        self.assertIn(b'name="file"; filename="synthetic.pdf"', requests[1].data)
        self.assertIn(b"Content-Type: application/pdf", requests[1].data)
        self.assertTrue(requests[-1].full_url.endswith(f"/api/v1/ocr/jobs/{JOB_ID}"))
        self.assertTrue(all(timeout == ocr_client.REQUEST_TIMEOUT_SECONDS for _, timeout in opener.requests))
        self.assertTrue(self.client.last_job_deleted)

    def test_failed_job_is_a_safe_error_and_is_deleted(self):
        opener = FakeOpener(
            [
                json_response(200, {"supported_media_types": ["application/pdf"], "max_upload_bytes": 1024}),
                json_response(202, {"id": JOB_ID, "status": "queued"}),
                json_response(200, {"id": JOB_ID, "status": "failed", "error": "private OCR details"}),
                FakeResponse(204),
            ]
        )
        with self.assertRaises(ocr_client.OCRServiceError) as raised:
            self.run_with_opener(opener)

        self.assertEqual(str(raised.exception), "OCR job failed")
        self.assertEqual(opener.requests[-1][0].get_method(), "DELETE")
        self.assertTrue(self.client.last_job_deleted)
        self.assertNotIn("private OCR details", str(raised.exception))

    def test_provider_http_error_does_not_expose_response_body(self):
        private_body = b"synthetic private response payload"
        opener = FakeOpener(
            [
                json_response(200, {"supported_media_types": ["application/pdf"], "max_upload_bytes": 1024}),
                HTTPError(
                    "http://ocr.example.test/api/v1/ocr/jobs",
                    429,
                    "Too Many Requests",
                    {},
                    io.BytesIO(private_body),
                ),
            ]
        )
        with self.assertRaises(ocr_client.OCRServiceError) as raised:
            self.run_with_opener(opener)

        self.assertEqual(str(raised.exception), "OCR service returned HTTP 429")
        self.assertNotIn(private_body.decode(), str(raised.exception))
        self.assertEqual(len(opener.requests), 2)

    def test_partial_job_with_empty_text_is_rejected_and_deleted(self):
        opener = FakeOpener(
            [
                json_response(200, {"supported_media_types": ["application/pdf"], "max_upload_bytes": 1024}),
                json_response(202, {"id": JOB_ID, "status": "partially_completed"}),
                json_response(200, {"pages": [{"page_number": 1, "status": "completed", "original_text": " "}]}),
                FakeResponse(204),
            ]
        )
        with self.assertRaisesRegex(ocr_client.OCRServiceError, "no readable text"):
            self.run_with_opener(opener)

        self.assertEqual(opener.requests[-1][0].get_method(), "DELETE")

    def test_rejects_text_files_before_contacting_ocr_service(self):
        client = ocr_client.OCRClient("http://ocr.example.test")
        with self.assertRaisesRegex(ocr_client.OCRServiceError, "not supported"):
            client.extract_text(self.file_path, "synthetic.txt")

    def test_upload_allowlist_matches_observed_ocr_media_types(self):
        for filename in ("document.pdf", "image.png", "photo.jpg", "photo.jpeg"):
            with self.subTest(filename=filename):
                self.assertTrue(allowed_file(filename))
        for filename in ("document.txt", "document.docx", "document.exe"):
            with self.subTest(filename=filename):
                self.assertFalse(allowed_file(filename))

    def test_rejects_invalid_service_url_without_credentials_or_paths(self):
        for url in ("", "ftp://ocr.example.test", "http://user:pass@ocr.example.test", "http://ocr.example.test/api"):
            with self.subTest(url=url), self.assertRaises(ocr_client.OCRServiceError):
                ocr_client.OCRClient(url)


if __name__ == "__main__":
    unittest.main()
