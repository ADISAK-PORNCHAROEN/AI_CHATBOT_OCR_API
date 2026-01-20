import re
import fitz

ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg'}
    
def clean_markdown(md_text):
    """
    ลบ Markdown syntax ที่ไม่ต้องการ เช่น ###, **bold**, ---
    """
    md_text = re.sub(r'^#+\s?', '', md_text, flags=re.MULTILINE)  # ลบ heading เช่น ###, ##
    md_text = re.sub(r'\*\*(.*?)\*\*', r'\1', md_text)            # ลบ bold **ข้อความ**
    md_text = re.sub(r'\*(.*?)\*', r'\1', md_text)                # ลบ italic *ข้อความ*
    md_text = re.sub(r'\n-{3,}\n', '\n', md_text)                 # ลบเส้นคั่น --- (3 ตัวขึ้นไป)
    return md_text.strip()
    
    
def allowed_file(filename):
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
        
def get_pdf_page_count(file_path):
    doc = fitz.open(file_path)
    page_count = doc.page_count
    doc.close()
    return page_count

import re
import os
import unicodedata

def secure_filename(filename: str) -> str:
    """
    Sanitize the filename to ensure it is safe to save on the filesystem.
    1. Converts unicode characters to ASCII (e.g., 'café' -> 'cafe').
    2. Removes non-alphanumeric characters (except for '.', '_', '-').
    3. Prevents directory traversal (../../).
    """
    
    # 1. ป้องกัน Path Traversal: รับมาเฉพาะชื่อไฟล์ ตัด Path ข้างหน้าทิ้ง
    # เช่น "folder/../file.txt" จะเหลือแค่ "file.txt"
    filename = os.path.basename(filename)

    # 2. Normalize Unicode: แปลงตัวอักษรแปลกๆ ให้เป็น ASCII 
    # (เช่น สระภาษาต่างประเทศ หรือตัวอักษรไทยจะถูกตัดออกถ้า Encode เป็น ASCII ไม่ได้)
    # หมายเหตุ: ถ้าต้องการรองรับชื่อไฟล์ภาษาไทย ให้ข้ามบรรทัดนี้ไป แต่ไม่แนะนำสำหรับ Production
    filename = unicodedata.normalize('NFKD', filename).encode('ascii', 'ignore').decode('ascii')

    # 3. ใช้ Regex กรองเฉพาะตัวอักษร A-Z, a-z, 0-9, _, ., -
    # ตัวอื่นๆ จะถูกแทนที่ด้วย underscore (_)
    filename = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)

    # 4. ลบ _ ที่ซ้ำกันเกินไป หรือ _ ที่อยู่หน้า/หลังสุด (Optional เพื่อความสวยงาม)
    filename = re.sub(r'_+', '_', filename)
    filename = filename.strip('._')

    # 5. กรณีชื่อไฟล์ว่างเปล่าหลังจาก Clean แล้ว (เช่น ใส่มาแต่ emoji) ให้ตั้งชื่อ Default
    if len(filename) == 0:
        filename = "unnamed_file"

    return filename