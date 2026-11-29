"""Small, bounded client for the asynchronous OCR service API."""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


REQUEST_TIMEOUT_SECONDS = 15
JOB_TIMEOUT_SECONDS = 300
POLL_INTERVAL_SECONDS = 1
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MEDIA_TYPES_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
TERMINAL_JOB_STATES = {"completed", "partially_completed", "failed"}
logger = logging.getLogger(__name__)


class OCRServiceError(RuntimeError):
    """An OCR request failed with a safe, document-free error message."""


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class OCRClient:
    def __init__(self, base_url: str | None = None):
        configured_url = (
            os.getenv("OCR_SERVICE_BASE_URL", "") if base_url is None else base_url
        ).strip()
        parsed_url = urlsplit(configured_url.strip())
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
            or parsed_url.username
            or parsed_url.password
            or parsed_url.path not in {"", "/"}
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise OCRServiceError("OCR service is not configured: set OCR_SERVICE_BASE_URL")
        self.base_url = configured_url.rstrip("/")
        self._opener = build_opener(_NoRedirectHandler())
        self.last_job_deleted = None

    def extract_text(self, file_path: str, filename: str) -> str:
        """Upload one whole file, collect completed page text, then delete its job."""
        extension = os.path.splitext(filename)[1].lower()
        media_type = MEDIA_TYPES_BY_EXTENSION.get(extension)
        if media_type is None:
            raise OCRServiceError("File type is not supported by the OCR service")

        try:
            file_size = os.path.getsize(file_path)
        except OSError:
            raise OCRServiceError("Uploaded file is unavailable") from None
        if file_size <= 0:
            raise OCRServiceError("Uploaded file is empty")

        capabilities = self._request_json("GET", "/api/v1/ocr/capabilities", expected_status=200)
        supported_media_types = capabilities.get("supported_media_types")
        max_upload_bytes = capabilities.get("max_upload_bytes")
        if not isinstance(supported_media_types, list) or media_type not in supported_media_types:
            raise OCRServiceError("File type is not supported by the OCR service")
        if (
            not isinstance(max_upload_bytes, int)
            or isinstance(max_upload_bytes, bool)
            or max_upload_bytes < 1
        ):
            raise OCRServiceError("OCR service returned invalid upload capabilities")
        if file_size > min(max_upload_bytes, MAX_UPLOAD_BYTES):
            raise OCRServiceError("Uploaded file exceeds the OCR service size limit")

        try:
            with open(file_path, "rb") as uploaded_file:
                file_bytes = uploaded_file.read(MAX_UPLOAD_BYTES + 1)
        except OSError:
            raise OCRServiceError("Uploaded file is unavailable") from None
        if len(file_bytes) != file_size or len(file_bytes) > MAX_UPLOAD_BYTES:
            raise OCRServiceError("Uploaded file changed while being read")

        boundary = f"----ocr-{uuid.uuid4().hex}"
        body = self._multipart_body(boundary, filename, media_type, file_bytes)
        response = self._request_json(
            "POST",
            "/api/v1/ocr/jobs",
            expected_status=202,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )

        job_id = None
        try:
            raw_job_id = response.get("id")
            try:
                job_id = str(uuid.UUID(raw_job_id))
            except (ValueError, TypeError, AttributeError):
                raise OCRServiceError("OCR service returned an invalid job response") from None

            status = response.get("status")
            deadline = time.monotonic() + JOB_TIMEOUT_SECONDS
            while status not in TERMINAL_JOB_STATES:
                if status not in {"queued", "processing"}:
                    raise OCRServiceError("OCR service returned an invalid job status")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise OCRServiceError("OCR job timed out")
                time.sleep(min(POLL_INTERVAL_SECONDS, remaining))
                job = self._request_json(
                    "GET", f"/api/v1/ocr/jobs/{job_id}", expected_status=200
                )
                status = job.get("status")

            if status == "failed":
                raise OCRServiceError("OCR job failed")

            pages_response = self._request_json(
                "GET", f"/api/v1/ocr/jobs/{job_id}/pages", expected_status=200
            )
            return self._collect_page_text(pages_response)
        finally:
            if job_id is not None:
                self.last_job_deleted = self._delete_job(job_id)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        expected_status: int,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict:
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers or {},
            method=method,
        )
        try:
            with self._opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                if response.status != expected_status:
                    raise OCRServiceError(
                        f"OCR service returned HTTP {response.status}"
                    )
                if expected_status == 204:
                    return {}
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise OCRServiceError(f"OCR service returned HTTP {error.code}") from None
        except (URLError, TimeoutError, OSError):
            raise OCRServiceError("OCR service request failed") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise OCRServiceError("OCR service returned an invalid response") from None
        if not isinstance(payload, dict):
            raise OCRServiceError("OCR service returned an invalid response")
        return payload

    def _delete_job(self, job_id: str) -> bool:
        try:
            self._request_json(
                "DELETE", f"/api/v1/ocr/jobs/{job_id}", expected_status=204
            )
            return True
        except OCRServiceError:
            # Retention is bounded by the OCR service; cleanup must not mask the result.
            logger.warning("OCR service job cleanup failed")
            return False

    @staticmethod
    def _multipart_body(
        boundary: str, filename: str, media_type: str, file_bytes: bytes
    ) -> bytes:
        safe_filename = filename.replace("\\", "_").replace('"', "_")
        return b"".join(
            (
                f"--{boundary}\r\n".encode("ascii"),
                (
                    f'Content-Disposition: form-data; name="file"; '
                    f'filename="{safe_filename}"\r\n'
                ).encode("ascii"),
                f"Content-Type: {media_type}\r\n\r\n".encode("ascii"),
                file_bytes,
                f"\r\n--{boundary}--\r\n".encode("ascii"),
            )
        )

    @staticmethod
    def _collect_page_text(response: dict) -> str:
        pages = response.get("pages")
        if not isinstance(pages, list):
            raise OCRServiceError("OCR service returned invalid page results")

        completed_pages = []
        for page in pages:
            if not isinstance(page, dict):
                raise OCRServiceError("OCR service returned invalid page results")
            if page.get("status") != "completed":
                continue
            page_number = page.get("page_number")
            if not isinstance(page_number, int) or isinstance(page_number, bool):
                raise OCRServiceError("OCR service returned invalid page results")
            completed_pages.append((page_number, page))

        text_parts = []
        for _page_number, page in sorted(completed_pages, key=lambda item: item[0]):
            original_text = page.get("original_text")
            if isinstance(original_text, str) and original_text.strip():
                text_parts.append(original_text.strip())
                continue

            lines = page.get("lines")
            if isinstance(lines, list):
                line_text = [
                    line["text"].strip()
                    for line in lines
                    if isinstance(line, dict)
                    and isinstance(line.get("text"), str)
                    and line["text"].strip()
                ]
                if line_text:
                    text_parts.append("\n".join(line_text))

        combined_text = "\n".join(text_parts).strip()
        if not combined_text:
            raise OCRServiceError("OCR service returned no readable text")
        return combined_text
