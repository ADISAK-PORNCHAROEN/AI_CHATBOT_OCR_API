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

    retrievend_docs = query_documents(query_text, 5)
    
    # === [จุดแก้ไข Logic] ===
    # 1. หา ID ของไฟล์ล่าสุดก่อน (ตัวที่มี Score 999)
    latest_doc_id = None
    for doc in retrievend_docs:
        if doc[1] == 999: # เช็คจาก Score ที่เรามาร์คไว้
            latest_doc_id = doc[2]
            break
            
    # 2. จัดเตรียม Context
    seen_ids = set()
    latest_docs_text = ""
    normal_docs_list = []

    for doc in retrievend_docs:
        content = doc[0]
        score = doc[1]
        doc_id = doc[2]
        
        if doc_id in seen_ids: continue
        seen_ids.add(doc_id)
        
        # เงื่อนไขใหม่: ถ้า ID ตรงกับ latest_doc_id ให้ถือว่าเป็นล่าสุดเสมอ 
        # (ไม่ว่าจะเจอในรอบ Search หรือรอบ 999 ก็ตาม)
        if doc_id == latest_doc_id:
            latest_docs_text = f"--- [ เอกสารล่าสุดที่เพิ่งอัปโหลด (ID: {doc_id}) ] ---\n{content}\n--------------------------------------------------"
        else:
            normal_docs_list.append(f"[ข้อมูลอ้างอิง ID: {doc_id}]:\n{content}")

    # รวมร่าง
    normal_context = "\n\n".join(normal_docs_list)
    # เอา Latest ไว้ล่างสุดเสมอ
    final_context = f"{normal_context}\n\n{latest_docs_text}"

    # === [DEBUG] เช็คว่าป้ายล่าสุดมาหรือยัง ===
    # print(f"\n📢 DEBUG PROMPT:\n{final_context}\n")

    prompt = f"""
    คุณคือผู้ช่วย AI อัจฉริยะที่มีหน้าที่วิเคราะห์เอกสาร ข้อมูลข้างล่างนี้คือเนื้อหาจากเอกสารในระบบ:

    {final_context}
    
    ==================================================
    คำถามของผู้ใช้: "{query_text}"
    ==================================================
    
    คำสั่ง (System Instructions):
    1. **กรณีคำถามเกี่ยวกับ "ไฟล์ล่าสุด", "ไฟล์ที่เพิ่งส่ง", "อันนี้คืออะไร":**
       - ให้คุณมองไปที่ส่วน "--- [ เอกสารล่าสุดที่เพิ่งอัปโหลด ] ---" เป็นอันดับแรกทันที และยึดข้อมูลในส่วนนี้เป็นคำตอบหลัก
       - ห้ามตอบว่า "ไม่พบข้อมูล" ถ้ารายละเอียดมีอยู่ในส่วนเอกสารล่าสุด
       - ให้วิเคราะห์เนื้อหาในส่วนนั้น แล้วสรุปว่ามันคือเอกสารประเภทอะไร
       - **ห้าม** พูดถึงรหัสเอกสาร, ID, หรือลำดับที่ของข้อมูลในคำตอบ ให้ตอบเฉพาะเนื้อหา
    
    2. **กรณีคำถามเจาะจงเนื้อหาอื่นๆ:**
       - ให้ค้นหาคำตอบจาก [ข้อมูลอ้างอิง] ทั้งหมดที่ให้ไป
    
    3. **การตอบ:**
       - ตอบเป็นภาษาไทยที่เข้าใจง่าย กระชับ และตรงประเด็น
    """
    
    model_name = os.getenv("TYPHOON_MODEL", "typhoon-v2.5-30b-a3b-instruct")
    # print(f"🤖 Generating response using model: {model_name}")

    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "คุณเป็นผู้เชี่ยวชาญด้านการวิเคราะห์และสรุปความข้อมูลจากเอกสาร"},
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