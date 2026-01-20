import os
import sys
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from config import UPLOAD_FOLDER
from controller.chatController import router as chat_router

app = FastAPI()

# Load Env
print("UTF-8 Mode:", sys.flags.utf8_mode)
load_dotenv()

# Setup Upload Folder
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
    print(f"Created upload folder: {UPLOAD_FOLDER}")

# สร้าง App FastAPI
app = FastAPI(
    title="AI OCR API",
    description="Refactored API from Flask to FastAPI",
    version="1.0.0"
)

# Setup CORS (แทน flask_cors)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # อนุญาตทุก Origin (หรือใส่ list domain ของ Frontend)
)

# Register Router (แทน Blueprint)
# prefix="/api/v1" หมายความว่าทุก route ในนี้จะขึ้นต้นด้วย /api/v1 เสมอ
# app.include_router(api_v1_router, prefix="/api/v1")
app.include_router(chat_router)

@app.get("/")
def health_check():
    return {"status": "ok", "message": "Service is running"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=True)