FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --upgrade pip setuptools wheel

COPY requirements.txt .

# 🔥 [เทคนิคแก้ PyTorch บวม] 🔥
# 1. ใช้ sed ลบบรรทัดที่มีคำว่า 'torch==' ออกจาก requirements.txt ชั่วคราว
#    เพื่อป้องกันไม่ให้มันไปโหลดตัว GPU มา
RUN sed -i '/torch==/d' requirements.txt

# 2. ลง PyTorch CPU แยกต่างหาก (ระบุเวอร์ชั่นให้ตรงกับที่คุณต้องการ)
RUN pip install --no-cache-dir torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu

# 3. ลง Library ที่เหลือจาก requirements.txt (ที่ไม่มี torch แล้ว)
RUN pip install --no-cache-dir -r requirements.txt

# --- Stage 2: Runtime (ตัวใช้งานจริง) ---
FROM python:3.11-slim

WORKDIR /app

# 🚩 [แก้ปัญหา PDF] ลง poppler-utils ที่นี่
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy environment ที่ลงเสร็จแล้วมาจาก Stage 1
COPY --from=builder /opt/venv /opt/venv
COPY . .

ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONUTF8=1

EXPOSE 5000

# ใช้ uvicorn รัน
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]