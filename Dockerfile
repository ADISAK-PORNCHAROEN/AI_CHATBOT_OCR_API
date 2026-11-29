FROM ghcr.io/astral-sh/uv:0.11.7 AS uv

FROM python:3.11-slim AS builder

COPY --from=uv /uv /bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-install-project --no-dev

# --- Stage 2: Runtime (ตัวใช้งานจริง) ---
FROM python:3.11-slim

COPY --from=uv /uv /bin/uv

WORKDIR /app

# 🚩 [แก้ปัญหา PDF] ลง poppler-utils ที่นี่
RUN apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy environment ที่ลงเสร็จแล้วมาจาก Stage 1
COPY --from=builder /app/.venv /app/.venv
COPY . .

ENV PATH="/app/.venv/bin:$PATH" \
    UV_PYTHON_DOWNLOADS=0 \
    PYTHONUTF8=1

EXPOSE 5000

# ใช้ uv จัดการ environment และรัน uvicorn
CMD ["uv", "run", "--locked", "--no-sync", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]
