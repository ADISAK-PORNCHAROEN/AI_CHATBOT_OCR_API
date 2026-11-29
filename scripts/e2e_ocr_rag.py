"""Synthetic end-to-end check for OCR -> vector storage -> RAG answer."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import psycopg2
from helpers.ocr_client import OCRClient


class E2EError(RuntimeError):
    pass


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def create_synthetic_pdf(token: str) -> bytes:
    text_stream = (
        f"BT /F1 18 Tf 48 700 Td (RAG token: {token}) Tj ET"
    ).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        (
            f"<< /Length {len(text_stream)} >>\nstream\n".encode("ascii")
            + text_stream
            + b"\nendstream"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    document = bytearray(b"%PDF-1.4\n% synthetic test fixture\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(document))
        document.extend(f"{index} 0 obj\n".encode("ascii"))
        document.extend(body)
        document.extend(b"\nendobj\n")

    xref_offset = len(document)
    document.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        document.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    document.extend(
        f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(document)


def request_json(url: str, body: bytes, content_type: str) -> tuple[int, dict]:
    request = Request(
        url,
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    opener = build_opener(_NoRedirectHandler())
    try:
        with opener.open(request, timeout=360) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise E2EError(f"chat endpoint returned HTTP {error.code}") from None
    except (URLError, TimeoutError, OSError):
        raise E2EError("chat endpoint request failed") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise E2EError("chat endpoint returned an invalid JSON response") from None


def create_database_connection():
    required = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    if any(not os.getenv(name) for name in required):
        raise E2EError("database configuration is incomplete")
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        port=os.getenv("DB_PORT", "5432"),
    )


def main() -> int:
    api_base = os.getenv("CHAT_API_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    parsed_base = urlsplit(api_base)
    if parsed_base.scheme not in {"http", "https"} or not parsed_base.netloc:
        raise E2EError("CHAT_API_BASE_URL must be an HTTP(S) URL")

    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    token = None
    filename = None
    upload_path = None
    database = create_database_connection()
    cursor = database.cursor()
    cleaned_rows = 0
    marker_owned = False
    upload_created = False
    upload_status = None
    upload_response_contract = False
    upload_answer_contains_token = False
    answer_contains_token = False
    vector_dimensions = None
    follow_up_status = None
    ocr_recognized_token = False
    ocr_job_cleanup_confirmed = False

    try:
        for _attempt in range(3):
            marker_owned = False
            token = "RAGTEST-" + "".join(secrets.choice(alphabet) for _ in range(8))
            filename = f"synthetic-e2e-{token}.pdf"
            upload_path = Path("uploads") / filename
            cursor.execute(
                "SELECT id FROM chat.documents WHERE POSITION(%s IN content) > 0",
                (token,),
            )
            if cursor.fetchall() or upload_path.exists():
                continue
            marker_owned = True
            upload_path.parent.mkdir(parents=True, exist_ok=True)
            upload_path.write_bytes(create_synthetic_pdf(token))
            upload_created = True
            ocr_client = OCRClient()
            preflight_text = ocr_client.extract_text(str(upload_path), filename)
            ocr_recognized_token = token in preflight_text
            ocr_job_cleanup_confirmed = ocr_client.last_job_deleted is True
            if not ocr_job_cleanup_confirmed:
                raise E2EError("OCR service job cleanup could not be confirmed")
            if ocr_recognized_token:
                break
            upload_path.unlink()
            upload_created = False

        if not ocr_recognized_token:
            raise E2EError("OCR service did not recognize the synthetic verification token")

        boundary = "----codex-e2e-" + secrets.token_hex(16)
        question = f"What is the exact verification token? Reply with the token only."
        multipart = b"".join(
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"message\"\r\n\r\n{question}\r\n".encode(
                    "utf-8"
                ),
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n".encode(
                    "ascii"
                ),
                b"Content-Type: application/pdf\r\n\r\n",
                upload_path.read_bytes(),
                f"\r\n--{boundary}--\r\n".encode("ascii"),
            )
        )
        upload_status, upload_response = request_json(
            f"{api_base}/api/v1/chat",
            multipart,
            f"multipart/form-data; boundary={boundary}",
        )
        if upload_status != 200:
            raise E2EError(f"chat upload returned HTTP {upload_status}")
        if (
            not isinstance(upload_response, dict)
            or not isinstance(upload_response.get("answer"), str)
            or not upload_response["answer"].strip()
            or not isinstance(upload_response.get("process_time"), str)
            or upload_response.get("filename") != filename
        ):
            raise E2EError("chat upload response did not match the existing response contract")
        upload_response_contract = True
        upload_answer_contains_token = token.lower() in upload_response["answer"].lower()

        cursor.execute(
            "SELECT id, vector_dims(embedding) FROM chat.documents "
            "WHERE POSITION(%s IN content) > 0",
            (token,),
        )
        stored_rows = cursor.fetchall()
        if len(stored_rows) != 1:
            raise E2EError("expected exactly one synthetic document row")
        vector_dimensions = stored_rows[0][1]
        if vector_dimensions != 1024:
            raise E2EError("stored vector dimension did not equal 1024")

        follow_up_boundary = "----codex-e2e-" + secrets.token_hex(16)
        follow_up_question = f"What is the exact verification token {token}? Reply with the token only."
        follow_up_body = (
            f"--{follow_up_boundary}\r\n"
            "Content-Disposition: form-data; name=\"message\"\r\n\r\n"
            f"{follow_up_question}\r\n"
            f"--{follow_up_boundary}--\r\n"
        ).encode("utf-8")
        follow_up_status, follow_up_response = request_json(
            f"{api_base}/api/v1/chat",
            follow_up_body,
            f"multipart/form-data; boundary={follow_up_boundary}",
        )
        if follow_up_status != 200:
            raise E2EError(f"question-only chat returned HTTP {follow_up_status}")
        if (
            not isinstance(follow_up_response, dict)
            or not isinstance(follow_up_response.get("answer"), str)
            or not follow_up_response["answer"].strip()
            or not isinstance(follow_up_response.get("process_time"), str)
        ):
            raise E2EError("question-only response did not match the existing response contract")
        answer_contains_token = token.lower() in follow_up_response["answer"].lower()
        if not answer_contains_token:
            raise E2EError("RAG answer did not contain the synthetic verification token")

    finally:
        try:
            if marker_owned and token is not None:
                cursor.execute(
                    "DELETE FROM chat.documents WHERE POSITION(%s IN content) > 0 RETURNING id",
                    (token,),
                )
                cleaned_rows = len(cursor.fetchall())
                database.commit()
        finally:
            cursor.close()
            database.close()
            if upload_created and upload_path.is_file():
                upload_path.unlink()
            print(f"live_ocr_recognized_synthetic_token={str(ocr_recognized_token).lower()}")
            print(f"live_ocr_job_cleanup_confirmed={str(ocr_job_cleanup_confirmed).lower()}")
            print(f"upload_http_status={upload_status}")
            print(f"upload_response_contract={str(upload_response_contract).lower()}")
            print(f"stored_vector_dimensions={vector_dimensions}")
            print(f"upload_answer_contains_synthetic_token={str(upload_answer_contains_token).lower()}")
            print(f"follow_up_http_status={follow_up_status}")
            print(f"follow_up_answer_contains_synthetic_token={str(answer_contains_token).lower()}")
            print(f"synthetic_database_rows_removed={cleaned_rows}")
            print(f"synthetic_upload_file_removed={str(not upload_path.exists()).lower()}")

    print(f"rag_answer_contains_synthetic_token={str(answer_contains_token).lower()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except E2EError as error:
        raise SystemExit(str(error)) from None
