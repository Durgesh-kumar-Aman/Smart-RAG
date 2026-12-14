from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.openapi.utils import get_openapi
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .rag_system import SmartRAG

app = FastAPI(
    title="Smart RAG API",
    description="A lightweight retrieval-augmented generation API for document Q&A.",
    version="1.0.0",
)

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    upload_schema = (
        schema.get("components", {})
        .get("schemas", {})
        .get("Body_upload_documents_api_upload_post", {})
    )

    files_property = upload_schema.get("properties", {}).get("files", {})
    file_item = files_property.get("items", {})

    if file_item.get("contentMediaType") == "application/octet-stream":
        file_item["format"] = "binary"
        file_item.pop("contentMediaType", None)

    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploaded_documents"
UPLOAD_DIR.mkdir(exist_ok=True)

app.state.rag = SmartRAG()
app.state.chat_histories = {}

sample_dir = BASE_DIR / "sample_data"
if sample_dir.exists():
    for file in sorted(sample_dir.iterdir()):
        if file.is_file():
            app.state.rag.load_file(file)


class QuestionRequest(BaseModel):
    question: str
    session_id: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

@app.get("/api/documents")
def list_documents() -> dict:
    documents = {}

    for chunk in app.state.rag.documents:
        source = chunk["source"]
        if source not in documents:
            documents[source] = 0
        documents[source] += 1

    return {
        "total_documents": len(documents),
        "documents": [
            {"name": name, "chunks": count}
            for name, count in sorted(documents.items())
        ],
    }


@app.delete("/api/documents")
def clear_documents() -> dict:
    app.state.rag.documents.clear()
    app.state.rag._reindex()

    return {
        "message": "Knowledge base cleared successfully.",
        "total_documents": 0,
    }




@app.post("/api/upload")
async def upload_documents(files: List[UploadFile] = File(...)) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="No files were uploaded.")

    uploaded_names: List[str] = []
    for upload in files:
        file_name = Path(upload.filename or "uploaded_document.txt").name
        destination = UPLOAD_DIR / file_name
        with destination.open("wb") as handle:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
        app.state.rag.load_file(destination)
        uploaded_names.append(file_name)

    return {"message": "Documents uploaded successfully.", "files": uploaded_names}



@app.post("/api/query")
async def query_documents(payload: QuestionRequest) -> dict:
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    session_id = payload.session_id.strip()

    if not session_id:
        raise HTTPException(status_code=400, detail="Session ID cannot be empty.")

    history = app.state.chat_histories.setdefault(session_id, [])
   
    try:
        result = app.state.rag.ask(
            payload.question,
            history=history,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    history.append({
        "question": payload.question,
        "answer": result["answer"],
    })

    return result

@app.delete("/api/chat/{session_id}")
async def clear_chat(session_id: str) -> dict:
    session_id = session_id.strip()

    if not session_id:
        raise HTTPException(
            status_code=400,
            detail="Session ID cannot be empty."
        )

    app.state.chat_histories.pop(session_id, None)

    return {
        "message": "Chat history cleared successfully."
    }
