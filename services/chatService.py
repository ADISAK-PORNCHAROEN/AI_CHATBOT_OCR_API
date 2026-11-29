import os
import time
import shutil
import asyncio
from fastapi import UploadFile, HTTPException
from helpers.helper import allowed_file, clean_markdown, secure_filename
from helpers.embedding import add_documents, generate_response
from helpers.ocr_client import OCRClient, OCRServiceError
from config import UPLOAD_FOLDER # แนะนำให้ import จาก config file ตรงๆ

class ChatService:
    @staticmethod
    def healthcheck():
        return {"status": "ok"}

    @staticmethod
    async def process_chat(question: str, file: UploadFile | None = None):
        """
        Logic หลัก: รับไฟล์ (ถ้ามี) -> OCR -> เก็บ Vector -> ตอบคำถาม
        """
        # กรณีที่ 1: มีไฟล์แนบมา
        if file and file.filename:
            if not allowed_file(file.filename):
                raise HTTPException(status_code=400, detail="File type not allowed")

            start = time.time()
            filename = secure_filename(file.filename)
            save_path = os.path.join(UPLOAD_FOLDER, filename)

            # 1. บันทึกไฟล์ลง Disk (FastAPI ต้องเขียนไฟล์เอง)
            try:
                with open(save_path, "wb") as buffer:
                    # อ่านไฟล์แบบ Stream มาเขียนลง Disk
                    shutil.copyfileobj(file.file, buffer)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")
            finally:
                file.file.close() # สำคัญมาก! ต้องปิดไฟล์เสมอ

            try:
                combined_context = await asyncio.to_thread(
                    OCRClient().extract_text, save_path, filename
                )
                if not combined_context.strip():
                    raise OCRServiceError("OCR service returned no readable text")

                add_documents(combined_context)

                # ตอบคำถาม
                response = generate_response(question)
                cleanResult = clean_markdown(response)
                
                end = time.time()
                print(f"Time taken: {end - start:.2f} seconds")
                
                return {
                    "answer": cleanResult,
                    "process_time": f"{end - start:.2f}s",
                    "filename": filename
                }

            except Exception as e:
                if os.path.exists(save_path):
                    os.remove(save_path)
                raise HTTPException(status_code=500, detail=str(e)) from e

        # กรณีที่ 2: มีแค่คำถาม (ไม่มีไฟล์)
        elif question:
            start = time.time()
            response = generate_response(question)
            cleanResult = clean_markdown(response)
            end = time.time()
            print(f"Time taken: {end - start:.2f} seconds")
            return {
                "answer": cleanResult,
                "process_time": f"{end - start:.2f}s"
            }

        else:
            raise HTTPException(status_code=400, detail="No file or question provided")
