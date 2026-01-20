FROM python:3.11-slim AS builder

WORKDIR /app

# (ส่วนนี้เหมือนเดิม: ลง Library พื้นฐานและ Torch)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# (ส่วนนี้เหมือนเดิม: ถ้ายังใช้ Torch CPU)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Stage 2: Runtime ---
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv
COPY . .

ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONUTF8=1

EXPOSE 5000

# 🚩 [จุดที่แก้] เปลี่ยนจาก python app.py เป็น uvicorn
# main:app หมายถึงไฟล์ main.py และตัวแปร app = FastAPI()
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]