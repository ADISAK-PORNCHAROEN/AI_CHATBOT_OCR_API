from sentence_transformers import SentenceTransformer
from db import getConnection
from helpers import gemini_chat
from dotenv import load_dotenv
import time

# โหลด Environment Variables
load_dotenv()

conn = getConnection()
cur = conn.cursor()

# โหลด Embedding Model (สำหรับ Vector Search)
embedder = SentenceTransformer("BAAI/bge-m3")

NO_DOCUMENTS_ANSWER = (
    "ขณะนี้ยังไม่มีข้อมูลหรือเอกสารปรากฏในระบบครับ "
    "หากคุณต้องการให้ฉันวิเคราะห์หรือสรุปข้อมูล กรุณาส่งเนื้อหาหรืออัปโหลดเอกสารเข้ามาได้เลยครับ "
    "ฉันพร้อมที่จะดำเนินการตามคำสั่งทันทีที่ได้รับข้อมูลครับ"
)


def add_documents(documents):
    """
    แปลงข้อความเป็น Vector และบันทึกลง Database
    """
    embeddings = embedder.encode(documents).tolist()
    cur.execute(
        "INSERT INTO chat.documents (content, embedding) VALUES (%s, %s)",
        (documents, embeddings),
    )
    conn.commit()

def query_documents(query, k=5):
    query_embedding = embedder.encode(query).tolist()
    query_embedding_str = "[" + ", ".join(map(str, query_embedding)) + "]"
    
    # SQL นี้ดีแล้วครับ ดึง 2 แบบ:
    # 1. แบบเหมือน (Semantic)
    # 2. แบบล่าสุด (ID DESC) โดยใส่ score 999 ไว้เป็นสัญลักษณ์
    
    sql_query = """
        (
            SELECT content, embedding OPERATOR(public.<=>) %s::public.vector AS similarity_score, id
            FROM chat.documents
            ORDER BY similarity_score ASC
            LIMIT %s
        )
        UNION ALL
        (
            SELECT content, 999 as similarity_score, id 
            FROM chat.documents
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
    if not retrievend_docs:
        return NO_DOCUMENTS_ANSWER
    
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
            latest_docs_text = f"[เอกสารล่าสุด ID: {doc_id}]\n{content}"
        else:
            normal_docs_list.append(f"[ข้อมูลอ้างอิง ID: {doc_id}]\n{content}")

    # รวมร่าง
    normal_context = "\n\n".join(normal_docs_list)
    # เอา Latest ไว้ล่างสุดเสมอ
    final_context = f"{normal_context}\n\n{latest_docs_text}"

    # === [DEBUG] เช็คว่าป้ายล่าสุดมาหรือยัง ===
    # print(f"\n📢 DEBUG PROMPT:\n{final_context}\n")

    prompt = (
        "ตอบคำถามโดยใช้ข้อมูลอ้างอิงด้านล่าง หากถามถึงไฟล์ล่าสุด, ไฟล์ที่เพิ่งส่ง, "
        "หรือ ‘อันนี้คืออะไร’ ให้ยึด [เอกสารล่าสุด] เป็นหลัก ห้ามตอบว่าไม่พบเมื่อมีรายละเอียด "
        "และสรุปประเภทเอกสารโดยไม่กล่าวถึงรหัสเอกสาร, ID หรือลำดับข้อมูล; "
        "คำถามอื่นให้ใช้ข้อมูลอ้างอิงทั้งหมด "
        "ตอบเป็นภาษาไทยที่เข้าใจง่าย กระชับ และตรงประเด็น.\n\n"
        f"ข้อมูลอ้างอิง:\n{final_context}\n\nคำถาม: {query_text}"
    )
    
    answer = gemini_chat.generate_response(prompt)
    end = time.time()
    print(f"Gemini response completed in {end - start:.2f} seconds")
    return answer
