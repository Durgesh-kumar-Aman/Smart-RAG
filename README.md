# Smart RAG

A lightweight retrieval-augmented generation application built with a FastAPI backend and a simple frontend interface.

## Features

- Upload text, markdown, or PDF documents
- Split documents into searchable chunks
- Retrieve the most relevant chunks for a question
- Return an answer grounded in the uploaded content
- Simple browser UI for testing the workflow

## Project structure

- `backend/app` contains the FastAPI application and retrieval logic
- `backend/sample_data` contains a starter knowledge base
- `frontend` contains the browser UI

## Run the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

On Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Run the frontend

Open the `frontend/index.html` file in a browser, or serve it locally with a simple static server if preferred:

```bash
cd frontend
python -m http.server 8080
```

Then open `http://localhost:8080`.

## API

- `GET /health` checks the backend status
- `POST /api/upload` uploads documents
- `POST /api/query` asks a question to the indexed documents

Example request:

```json
{
  "question": "What is Smart RAG?"
}
```
