from sentence_transformers import SentenceTransformer
from db import getConnection
from openai import OpenAI
import os
from dotenv import load_dotenv
from typhoon_ocr import prepare_ocr_messages
import json
import time

# โหลด Environment Variables
load_dotenv()

conn = getConnection()
cur = conn.cursor()

# โหลด Embedding Model (สำหรับ Vector Search)
embedder = SentenceTransformer("BAAI/bge-m3")

# Setup OpenAI Client (สำหรับ Typhoon)
client = OpenAI(
    base_url=os.getenv("TYPHOON_BASE_URL"),
    api_key=os.getenv("TYPHOON_API_KEY")
)

def add_documents(documents):
    """
    แปลงข้อความเป็น Vector และบันทึกลง Database
    """
    embeddings = embedder.encode(documents).tolist()
    cur.execute("INSERT INTO documents (content, embedding) VALUES (%s, %s)", (documents, embeddings))
    conn.commit()

def query_documents(query, k=5):
    query_embedding = embedder.encode(query).tolist()
    query_embedding_str = "[" + ", ".join(map(str, query_embedding)) + "]"
    
    # SQL นี้ดีแล้วครับ ดึง 2 แบบ:
    # 1. แบบเหมือน (Semantic)
    # 2. แบบล่าสุด (ID DESC) โดยใส่ score 999 ไว้เป็นสัญลักษณ์
    
    sql_query = """
        (
            SELECT content, embedding <=> %s::vector AS similarity_score, id
            FROM documents
            ORDER BY similarity_score ASC
            LIMIT %s
        )
        UNION ALL
        (
            SELECT content, 999 as similarity_score, id 
            FROM documents
            ORDER BY id DESC 
            LIMIT 1
        )
    """
    
    cur.execute(sql_query, (query_embedding_str, k))
    results = cur.fetchall()
    return results

def generate_response(query_text):
    start = time.time()

    # 1. ค้นหาข้อมูล (จะได้ทั้งแบบที่เกี่ยวข้อง และแบบล่าสุดมาปนกัน)
    retrievend_docs = query_documents(query_text, 5)
    
    # === [จุดแก้ไขสำคัญ] จัดรูปแบบ Context ให้ AI แยกแยะได้ ===
    context_list = []
    seen_ids = set() # เอาไว้กันข้อมูลซ้ำ
    
    # เราจะเรียงลำดับใหม่ ให้ข้อมูลล่าสุด (999) ไปอยู่ล่างสุดเสมอ เพื่อให้น้ำหนักความสำคัญ
    # แยกเป็น 2 กองก่อน
    latest_docs = []
    normal_docs = []

    for doc in retrievend_docs:
        content = doc[0]
        score = doc[1]
        doc_id = doc[2]
        
        # ถ้าเจอ ID ซ้ำ ให้ข้าม (เช่น ไฟล์ล่าสุด ดันไปตรงกับผลค้นหาด้วย)
        if doc_id in seen_ids:
            continue
        seen_ids.add(doc_id)
        
        # เช็คว่าเป็นตัวแถม (ล่าสุด) หรือตัวค้นหาปกติ
        if score == 999:
            # นี่คือตัวล่าสุดที่เรา Force มา
            latest_docs.append(f"[ข้อมูลเอกสารล่าสุดที่เพิ่งอัปโหลด (ID: {doc_id})]:\n{content}")
        else:
            # นี่คือผลการค้นหาปกติ
            normal_docs.append(f"[ข้อมูลอ้างอิงส่วนที่ {len(normal_docs)+1}]:\n{content}")

    # รวมร่าง: เอาผลค้นหาขึ้นก่อน แล้วตบท้ายด้วยไฟล์ล่าสุด (Recency Bias ช่วยให้ AI สนใจอันล่างมากกว่านิดหน่อย)
    full_context_list = normal_docs + latest_docs
    context = "\n\n--------------------------------\n\n".join(full_context_list)
    # ========================================================

    # 2. สร้าง Prompt (เพิ่มคำสั่งให้สนใจป้ายกำกับ)
    prompt = f"""
    ข้อมูลอ้างอิง:
    {context}
    
    --------------------------------
    
    คำถาม: {query_text}
    
    คำสั่ง:
    1. หากคำถามถามว่า "ไฟล์คืออะไร" หรือ "ประเภทเอกสารคืออะไร" ให้คุณวิเคราะห์จากเนื้อหาใน [ข้อมูลเอกสารล่าสุด] แล้วสรุปประเภทของเอกสาร (เช่น Boarding Pass, ใบเสร็จ, สัญญา) ตามความเข้าใจของคุณได้เลย
    2. สำหรับรายละเอียดอื่นๆ (เช่น ชื่อ, ราคา, วันที่) ต้องตอบตามข้อมูลที่มีในเอกสารเท่านั้น ห้ามกุข้อมูลขึ้นมาเอง
    3. หากคำถามเกี่ยวกับ "ไฟล์ล่าสุด" ให้ยึดข้อมูลในส่วน [ข้อมูลเอกสารล่าสุด] เป็นคำตอบหลัก
    4. ตอบเป็นภาษาไทย
    """
    
    model_name = os.getenv("TYPHOON_MODEL")
    print(f"🤖 Generating response using model: {model_name}")

    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "คุณชื่อ Typhoon ผู้ช่วยอัจฉริยะที่สามารถแยกแยะข้อมูลเก่าและข้อมูลล่าสุดได้"},
                {"role": "user", "content": prompt}
            ],
            max_tokens=4096, 
            temperature=0.3, 
            top_p=0.9,
        )

        end = time.time()
        print(f"⏱️ Time taken: {end - start:.2f} seconds")

        return response.choices[0].message.content

    except Exception as e:
        print(f"❌ Error generating response: {e}")
        return "ขออภัย เกิดข้อผิดพลาดในการประมวลผลคำตอบ"

def process_document(pdf_or_image_path, task_type="default", page_number=1):
    """
    ประมวลผลเอกสาร PDF หรือรูปภาพด้วย Typhoon OCR
    """
    
    if not os.path.exists(pdf_or_image_path):
        return f"❌ ไม่พบไฟล์: {pdf_or_image_path}"
    
    try:
        print(f"🔄 กำลังประมวลผล: {pdf_or_image_path}")
        print(f"📄 หน้าที่: {page_number}")
        print(f"🎯 โหมด: {task_type}")
        print("-" * 50)
        
        # เตรียม OCR messages
        messages = prepare_ocr_messages(
            pdf_or_image_path=pdf_or_image_path,
            task_type=task_type,
            target_image_dim=1800,
            target_text_length=8000,
            page_num=page_number
        )
        
        print("✅ เตรียมข้อมูลสำเร็จ กำลังส่งไปยัง API...")
        
        # === [จุดแก้ไขที่ 3] เช็คชื่อโมเดล OCR ===
        ocr_model = os.getenv("TYPHOON_OCR_MODEL", "typhoon-ocr-preview")
        print(f"👁️ OCR Model: {ocr_model}")
        
        # ส่งไปยัง Typhoon OCR API
        response = client.chat.completions.create(
            model=ocr_model,
            messages=messages,
            max_tokens=16384, # OCR มักต้องการ Output ยาวๆ
            extra_body={
                "repetition_penalty": 1.2,
                "temperature": 0.1,
                "top_p": 0.6,
            },
        )
        
        text_output = response.choices[0].message.content
        
        # พยายามแปลง JSON และดึง natural_text
        try:
            json_data = json.loads(text_output)
            markdown_result = json_data.get('natural_text', "").replace("<figure>", "").replace("</figure>", "")
        except Exception as e:
            print(f"⚠️ ไม่สามารถแปลง JSON ได้: {str(e)}")
            print("📝 ใช้ output ดิบแทน...")
            markdown_result = text_output
        
        return markdown_result
    
    except Exception as e:
        return f"❌ เกิดข้อผิดพลาด: {str(e)}"