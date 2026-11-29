# AI_CHATBOT_OCR_API

FastAPI service for document OCR and question answering. The configured OCR service extracts document text. Gemini chat uses the question and retrieved document text to produce the answer.

## Run locally

Use uv 0.11.7, then install the project environment and start the API:

```powershell
uv sync --locked
uv run --locked --env-file .env.local uvicorn main:app --host 0.0.0.0 --port 5000
```

The project targets Python 3.11. Set `OCR_SERVICE_BASE_URL`, `GEMINI_API_KEY`, and PostgreSQL values in the ignored `.env.local` file before starting the API. The OCR service currently advertises PDF, PNG, and JPEG with a 20 MiB upload limit. `GEMINI_MODEL` defaults to `gemma-4-26b-a4b-it`.

The Gemini request contains the question and retrieved document text. Google's [Gemini API pricing page](https://ai.google.dev/gemini-api/docs/pricing) currently says that free-tier Gemma 4 content may be used to improve Google products. Do not send sensitive documents unless that data use is approved.

## Run with Docker Compose

```powershell
docker compose --env-file .env.local up --build
```
