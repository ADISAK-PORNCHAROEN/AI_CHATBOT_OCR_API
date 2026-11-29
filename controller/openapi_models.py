from pydantic import BaseModel


class RootResponse(BaseModel):
    status: str
    message: str


class HealthcheckResponse(BaseModel):
    status: str


class ChatResponse(BaseModel):
    answer: str
    process_time: str


class ChatUploadResponse(ChatResponse):
    filename: str


class ErrorResponse(BaseModel):
    detail: str
