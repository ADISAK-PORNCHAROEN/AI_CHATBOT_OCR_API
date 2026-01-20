from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from services.chatService import ChatService  # ตรวจสอบ path import ให้ตรงกับโครงสร้างโปรเจกต์จริง

# สร้าง Router (เทียบเท่า Blueprint ใน Flask)
# tags=["Chat"] จะช่วยจัดกลุ่มในหน้า Swagger UI (/docs)
router = APIRouter(prefix="/api/v1", tags=["Chat"])

@router.get("/healthcheck")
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

@router.post("/chat")
async def chat_endpoint(
    # ใช้ Form(...) สำหรับรับ text และ File(None) สำหรับไฟล์แนบ
    message: str = Form(..., description="คำถามที่ต้องการถาม"), 
    file: UploadFile | None = File(None, description="ไฟล์ PDF (ถ้ามี)")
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