import os
import time
import shutil
from multiprocessing.dummy import Pool as ThreadPool
from fastapi import UploadFile, HTTPException
from helpers.helper import allowed_file, clean_markdown, get_pdf_page_count, secure_filename
from helpers.embedding import add_documents, generate_response, process_document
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

            # 2. เริ่มกระบวนการ OCR (Logic เดิม)
            try:
                total_pages = get_pdf_page_count(save_path)
                print("📄 จำนวนหน้าทั้งหมด:", total_pages)

                # ฟังก์ชันสำหรับรันใน Thread (เหมือนเดิม)
                def process_page_wrapper(page_count):
                    try:
                        TASK_TYPE = "default"
                        PAGE_NUMBER = page_count + 1
                        # หมายเหตุ: process_document เป็น CPU bound 
                        # การรันใน ThreadPool ถือว่าโอเคแล้วสำหรับ MVP
                        result = process_document(save_path, TASK_TYPE, PAGE_NUMBER)
                        cleanResult = clean_markdown(result)
                        print(f"✅ เสร็จแล้วหน้า {page_count + 1}")
                        return cleanResult
                    except Exception as e:
                        print(f"❌ Error หน้า {page_count + 1}: {e}")
                        return ""

                # ใช้ ThreadPool เพื่อรัน OCR หลายหน้าพร้อมกัน
                pool_size = min(3, total_pages)
                with ThreadPool(pool_size) as pool:
                    # map เป็น blocking แต่เนื่องจากเราอยู่ใน async def
                    # มันอาจจะ block event loop ได้ ถ้างานหนักมาก 
                    # แต่สำหรับเคสนี้ใช้ logic เดิมไปก่อนได้ครับ
                    all_result = pool.map(process_page_wrapper, range(total_pages))

                combined_context = "\n".join(filter(None, all_result))
                
                # เพิ่มลง Embedding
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
                # ลบไฟล์ทิ้งถ้า error (Best Practice)
                if os.path.exists(save_path):
                    os.remove(save_path)
                raise HTTPException(status_code=500, detail=str(e))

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