from fastapi import APIRouter, UploadFile, File, Form, Body, HTTPException, status
from controller.openapi_models import (
    ChatResponse,
    ChatUploadResponse,
    ErrorResponse,
    HealthcheckResponse,
)
from services.chatService import ChatService  # ตรวจสอบ path import ให้ตรงกับโครงสร้างโปรเจกต์จริง
from typing import Literal
from pydantic import BaseModel, Field, model_validator
from google.genai import types
from helpers import gemini_chat

# สร้าง Router (เทียบเท่า Blueprint ใน Flask)
# tags=["Chat"] จะช่วยจัดกลุ่มในหน้า Swagger UI (/docs)
router = APIRouter(prefix="/api/v1", tags=["Chat"])


class DirectMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class DirectChatRequest(BaseModel):
    messages: list[DirectMessage] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_messages(self):
        if self.messages[-1].role != "user":
            raise ValueError("The last message must have role user")
        if any(message.role == "system" for message in self.messages[1:]):
            raise ValueError("A system message is only allowed at the beginning")
        return self


class DirectChatResponse(BaseModel):
    answer: str = Field(description="คำตอบที่สร้างโดยโมเดล")


@router.post(
    "/chat/completions",
    summary="Chat directly with Gemma without RAG",
    description="ส่ง messages ไปยัง Gemma โดยตรง ข้อความ system ใส่ได้เฉพาะรายการแรก และข้อความสุดท้ายต้องเป็น user",
    response_model=DirectChatResponse,
    responses={
        200: {"description": "คำตอบจากโมเดล", "content": {"application/json": {"example": {"answer": "ข้อมูลตัวอย่าง: ไม่ระบุ"}}}},
        503: {"model": ErrorResponse, "description": "บริการ Gemini ไม่พร้อมใช้งาน", "content": {"application/json": {"example": {"detail": "Gemini chat completion failed (upstream HTTP 503)"}}}},
    },
)
def direct_chat(request: DirectChatRequest = Body(openapi_examples={
    "synthetic_record": {
        "summary": "สรุปข้อมูลตัวอย่าง",
        "value": {"messages": [
            {"role": "system", "content": "สรุปข้อมูลเป็นภาษาไทย ใช้เฉพาะข้อมูลที่ให้มา หากไม่มีข้อมูลให้ตอบว่า ไม่ระบุ"},
            {"role": "user", "content": "สรุปข้อมูลตัวอย่าง: ผู้ใช้ทดลองมีนัดวันจันทร์"},
        ]},
    }
})):
    system = request.messages[0].content if request.messages[0].role == "system" else None
    messages = request.messages[1:] if system is not None else request.messages
    contents = [
        types.Content(role="model" if m.role == "assistant" else "user", parts=[types.Part.from_text(text=m.content)])
        for m in messages
    ]
    try:
        answer = gemini_chat.generate_response("", contents=contents, system_instruction=system, temperature=0.2, max_output_tokens=1024)
    except gemini_chat.GeminiChatError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"answer": answer}

@router.get(
    "/healthcheck",
    summary="Check service health",
    description="Reports the healthcheck result. It does not check PostgreSQL or the OCR/chat provider.",
    responses={
        200: {
            "model": HealthcheckResponse,
            "description": "The service reports that it is healthy.",
            "content": {"application/json": {"example": {"status": "ok"}}},
        },
        503: {
            "model": ErrorResponse,
            "description": "The healthcheck reports a non-healthy status.",
            "content": {
                "application/json": {
                    "example": {"detail": "Service is not healthy"}
                }
            },
        },
        500: {
            "model": ErrorResponse,
            "description": "An unexpected server error occurred.",
        },
    },
)
async def healthcheck():
    """
    เช็คสถานะระบบ
    """
    try:
        # เรียกใช้ method ธรรมดา (ถ้า healthcheck ไม่ได้เป็น async)
        checked = ChatService.healthcheck()
        
        if checked.get("status") == "ok":
            return checked
        else:
            # ใน FastAPI ใช้ raise HTTPException แทนการ return tuple
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
                detail="Service is not healthy"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=str(e)
        )

@router.post(
    "/chat",
    summary="Ask a question with an optional file",
    description="Send a question and, optionally, one PDF, PNG, or JPEG document as multipart form data. The OCR service capability endpoint must also advertise the corresponding media type and file must fit its reported upload limit.",
    responses={
        200: {
            "model": ChatResponse | ChatUploadResponse,
            "description": "The answer and processing time. The uploaded-file response also includes the sanitized filename.",
            "content": {
                "application/json": {
                    "examples": {
                        "withoutFile": {
                            "summary": "Without an uploaded file",
                            "value": {
                                "answer": "The generated answer.",
                                "process_time": "0.42s",
                            },
                        },
                        "withFile": {
                            "summary": "With an uploaded file",
                            "value": {
                                "answer": "The generated answer.",
                                "process_time": "0.42s",
                                "filename": "document.pdf",
                            },
                        },
                    }
                }
            },
        },
        400: {
            "model": ErrorResponse,
            "description": "The file extension is not allowed, or the message is empty without a file.",
            "content": {
                "application/json": {
                    "example": {"detail": "File type not allowed"}
                }
            },
        },
        500: {
            "model": ErrorResponse,
            "description": "An unexpected server error occurred.",
        },
    },
)
async def chat_endpoint(
    # ใช้ Form(...) สำหรับรับ text และ File(None) สำหรับไฟล์แนบ
    message: str = Form(..., description="คำถามที่ต้องการถาม"), 
    file: UploadFile | None = File(
        None,
        description="ไฟล์แนบไม่บังคับ รองรับ PDF, PNG, JPG และ JPEG เมื่อ OCR service ประกาศรองรับ media type นั้นและขนาดไฟล์ไม่เกิน limit ที่ service แจ้ง.",
    )
):
    """
    รับคำถามและไฟล์ -> ส่งเข้า ChatService
    """
    try:
        # เรียกใช้ async method จาก ChatService
        # หมายเหตุ: ใน Flask เดิมใช้ upload_file แต่ใน Service ล่าสุดเราแก้เป็น process_chat
        return await ChatService.process_chat(question=message, file=file)
        
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=str(e)
        )
