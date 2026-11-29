"""Live OCR/PostgreSQL/RAG E2E with only Gemini generation mocked."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from unittest.mock import patch

import psycopg2
from fastapi.testclient import TestClient

from helpers import embedding
from helpers.ocr_client import OCRClient
from main import app
from scripts.e2e_ocr_rag import create_synthetic_pdf


class E2EError(RuntimeError):
    pass


def database_connection():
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
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    token = "RAGTEST-" + "".join(secrets.choice(alphabet) for _ in range(20))
    filename = f"synthetic-e2e-{token}.pdf"
    upload_path = Path("uploads") / filename
    file_created_by_request = False
    database = database_connection()
    cursor = database.cursor()
    marker_owned = False
    removed_rows = 0
    upload_status = None
    follow_up_status = None
    vector_dimensions = None
    prompts_contained_token = []
    ocr_recognized_token = False
    ocr_job_cleanup_confirmed = False
    upload_answer_contains_token = False
    follow_up_answer_contains_token = False

    try:
        cursor.execute(
            "SELECT id FROM chat.documents WHERE POSITION(%s IN content) > 0",
            (token,),
        )
        if cursor.fetchall():
            raise E2EError("synthetic marker already exists; refusing to write test data")
        marker_owned = True
        if upload_path.exists():
            raise E2EError("unique synthetic upload path already exists; refusing to overwrite it")

        document = create_synthetic_pdf(token)
        upload_path.parent.mkdir(parents=True, exist_ok=True)
        upload_path.write_bytes(document)
        file_created_by_request = True
        ocr_client = OCRClient()
        preflight_text = ocr_client.extract_text(str(upload_path), filename)
        ocr_recognized_token = token in preflight_text
        ocr_job_cleanup_confirmed = ocr_client.last_job_deleted is True
        if not ocr_job_cleanup_confirmed:
            raise E2EError("OCR service job cleanup could not be confirmed")
        if not ocr_recognized_token:
            raise E2EError("OCR service did not recognize the synthetic verification token")

        def mock_gemini(prompt: str) -> str:
            has_marker = token in prompt
            prompts_contained_token.append(has_marker)
            return f"Verified token: {token}" if has_marker else "Synthetic document token not retrieved"

        with patch.object(
            embedding.gemini_chat, "generate_response", side_effect=mock_gemini
        ):
            with TestClient(app) as client:
                upload_response = client.post(
                    "/api/v1/chat",
                    data={"message": "What is the exact verification token?"},
                    files={"file": (filename, document, "application/pdf")},
                )
                upload_status = upload_response.status_code
                if upload_status != 200:
                    raise E2EError(f"chat upload returned HTTP {upload_status}")
                upload_json = upload_response.json()
                if (
                    not isinstance(upload_json, dict)
                    or not isinstance(upload_json.get("answer"), str)
                    or not isinstance(upload_json.get("process_time"), str)
                    or upload_json.get("filename") != filename
                ):
                    raise E2EError("chat upload response did not match the existing contract")
                upload_answer_contains_token = token in upload_json["answer"]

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

                follow_up_response = client.post(
                    "/api/v1/chat",
                    files={
                        "message": (
                            None,
                            f"What is the exact verification token {token}?",
                        )
                    },
                )
                follow_up_status = follow_up_response.status_code
                if follow_up_status != 200:
                    raise E2EError(f"question-only chat returned HTTP {follow_up_status}")
                follow_up_json = follow_up_response.json()
                if (
                    not isinstance(follow_up_json, dict)
                    or not isinstance(follow_up_json.get("answer"), str)
                    or not isinstance(follow_up_json.get("process_time"), str)
                ):
                    raise E2EError("question-only response did not match the existing contract")
                follow_up_answer_contains_token = token in follow_up_json["answer"]
                if not upload_answer_contains_token or not follow_up_answer_contains_token:
                    raise E2EError("retrieved context did not produce the synthetic answer")

        if prompts_contained_token != [True, True]:
            raise E2EError("the RAG prompt did not contain the synthetic marker on both turns")
    finally:
        try:
            if marker_owned:
                cursor.execute(
                    "DELETE FROM chat.documents WHERE POSITION(%s IN content) > 0 RETURNING id",
                    (token,),
                )
                removed_rows = len(cursor.fetchall())
                database.commit()
        finally:
            cursor.close()
            database.close()
            if file_created_by_request and upload_path.is_file():
                upload_path.unlink()
            print(f"live_ocr_recognized_synthetic_token={str(ocr_recognized_token).lower()}")
            print(f"live_ocr_job_cleanup_confirmed={str(ocr_job_cleanup_confirmed).lower()}")
            print(f"synthetic_database_rows_removed={removed_rows}")
            print(f"synthetic_upload_file_removed={str(not upload_path.exists()).lower()}")

    print(f"upload_http_status={upload_status}")
    print("upload_response_contract=true")
    print(f"stored_vector_dimensions={vector_dimensions}")
    print(f"follow_up_http_status={follow_up_status}")
    print(f"rag_prompts_contained_synthetic_token={str(prompts_contained_token == [True, True]).lower()}")
    print(f"mocked_rag_answers_contained_synthetic_token={str(upload_answer_contains_token and follow_up_answer_contains_token).lower()}")
    print("gemini_provider=mocked")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except E2EError as error:
        raise SystemExit(str(error)) from None
