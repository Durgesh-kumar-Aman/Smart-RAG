from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
from docx import Document
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class SmartRAG:
    def __init__(self) -> None:
        self.documents: List[Dict[str, Any]] = []
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.doc_matrix = None

    def _normalize_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _read_file_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            pages = [
                page.extract_text() or ""
                for page in reader.pages
            ]
            return "\n".join(pages)

        if suffix == ".docx":
            document = Document(str(file_path))
            paragraphs = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]
            return "\n".join(paragraphs)

        return file_path.read_text(encoding="utf-8", errors="ignore")

    def _chunk_text(self, text: str, max_chars: int = 500) -> List[str]:
        normalized = self._normalize_text(text)

        if not normalized:
            return []

        if len(normalized) <= max_chars:
            return [normalized]

        sentences = re.split(r"(?<=[.!?])\s+", normalized)
        chunks: List[str] = []
        current: List[str] = []

        for sentence in sentences:
            if not sentence:
                continue

            combined = " ".join(current + [sentence])

            if len(combined) <= max_chars:
                current.append(sentence)
            else:
                if current:
                    chunks.append(" ".join(current))
                current = [sentence]

        if current:
            chunks.append(" ".join(current))

        return chunks

    def load_file(self, file_path: str | Path) -> None:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        text = self._read_file_text(path)

        if not text.strip():
            return

        chunks = self._chunk_text(text)

        for chunk in chunks:
            self.documents.append({
                "source": path.name,
                "text": chunk,
            })

        self._reindex()

    def _reindex(self) -> None:
        if not self.documents:
            self.vectorizer = None
            self.doc_matrix = None
            return

        chunk_texts = [entry["text"] for entry in self.documents]
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
        )
        self.doc_matrix = self.vectorizer.fit_transform(chunk_texts)

    def ask(
    self,
    question: str,
    top_k: int = 4,
    history: List[Dict[str, str]] | None = None,
) -> Dict[str, Any]:
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if self.vectorizer is None or self.doc_matrix is None:
            answer = self._build_answer(
                question,
                [{
                    "source": "General AI Knowledge",
                    "text": (
                        "No documents are available. Answer using your general "
                        "knowledge. Clearly mention uncertainty when needed."
                    ),
                }],
                history=history,
            )

            return {
                "answer": answer,
                "sources": [],
                "matches": [],
                "score": 0.0,
                "mode": "general_ai",
            }

        question_vector = self.vectorizer.transform([question])
        similarities = cosine_similarity(
            question_vector,
            self.doc_matrix,
        ).ravel()

        ranked_indices = np.argsort(similarities)[::-1][:top_k]

        matches: List[Dict[str, Any]] = []

        for index in ranked_indices:
            score = float(similarities[index])

            if score <= 0:
                continue

            chunk = self.documents[index]
            matches.append({
                "source": chunk["source"],
                "score": round(score, 4),
                "text": chunk["text"],
            })

        if not matches:
            general_match = [{
                "source": "General AI Knowledge",
                "text": (
                    "No relevant document passage was found. Answer the "
                    "user's question using your general pretrained knowledge."
                ),
            }]

            answer = self._build_answer(
    question,
    general_match,
    history=history,
)

            return {
                "answer": answer,
                "sources": [],
                "matches": [],
                "score": 0.0,
                "mode": "general_ai",
            }

        best_match = matches[0]
        answer = self._build_answer(
    question,
    matches,
    history=history,
)

        return {
            "answer": answer,
            "sources": list(
                dict.fromkeys(item["source"] for item in matches)
            ),
            "matches": matches,
            "score": best_match["score"],
        }

    def _build_answer(
        self,
        question: str,
        matches: List[Dict[str, Any]],
        history: List[Dict[str, str]] | None = None,
    ) -> str:
        context_parts: List[str] = []

        for index, match in enumerate(matches, start=1):
            context_parts.append(
                f"Source {index}: {match['source']}\n"
                f"Content: {match['text']}"
            )

        context = "\n\n".join(context_parts)
        history = history or []

        history_parts = []

        for item in history[-2:]: 
            history_parts.append(
                f"User: {item['question']}\n"
                f"Assistant: {item['answer']}"
            )

        conversation_context = "\n\n".join(history_parts)

        if not conversation_context:
            conversation_context = "No previous conversation."

        is_general = any(
            match["source"] == "General AI Knowledge"
            for match in matches
        )

        if is_general:
            answer_instruction = (
                "Answer using your general pretrained knowledge. "
                "Explain clearly and mention uncertainty when appropriate."
            )
        else:
            answer_instruction = (
                "Answer using only the provided document context. "
                "Do not invent facts that are not supported by the documents."
            )

        prompt: str = f"""
IMPORTANT CONVERSATION RULES:
- Answer the CURRENT USER QUESTION directly.
- Use previous conversation only to understand relevant follow-up questions.
- Treat a new topic independently.
- Never repeat previous answers unnecessarily.
- Do not mix unrelated topics.
- If you do not know something, clearly say so.
- Avoid unnecessary repetition and overlapping points.

{answer_instruction}

ANSWER QUALITY RULES:
- Explain concepts in clear, simple, natural language.
- Organize answers using headings or numbered points when appropriate.
- - Every numbered point must describe a different concept.
- Never use synonyms or alternative names of the same concept as separate features.
- Before generating the final answer, check for duplicate or overlapping points and replace them with distinct features.
- If examples are requested, provide at least one short, relevant example for each point.
- Provide technically accurate information.
- Use examples only when they help explain the concept.
- Complete every sentence and finish the answer properly.
- Follow the requested number of points when specified.
- Do not add unrelated information just to make the answer longer.
- If the context contains code, explain what it does instead of copying large code blocks unless requested.
- Never invent facts or claim something is in the documents if it is not.
- If the context does not contain enough information, clearly say so.
- Do not reuse the same explanation for different features.
- Explain the actual mechanism behind each feature.
- Do not claim that JIT compilation is responsible for unrelated features.
- Do not invent technical explanations when uncertain.
- Keep examples directly connected to the feature being explained.
- If the requested answer cannot fit within the output limit, prioritize accuracy and completeness over unnecessary detail.

PREVIOUS CONVERSATION:
{conversation_context}

Use previous conversation to understand follow-up questions and references.
Do not treat previous answers as verified document evidence.

DOCUMENT CONTEXT:
{context}

USER QUESTION:
{question}

ANSWER:
"""

        payload = {
            "model": "qwen2.5:3b",
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,
                "num_predict": 900,
                "num_ctx": 2048,
            },
        }

        request = Request(
            "http://localhost:11434/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))

            answer = result.get("response", "").strip()

            if not answer:
                return "The AI model returned an empty answer. Please try again."

            return answer

        except HTTPError as exc:
            return (
                f"AI generation failed with HTTP error {exc.code}. "
                "Check that Ollama is running and the model is available."
            )
        except URLError as exc:
            return (
                f"Could not connect to Ollama: {exc.reason}. "
                "Check that Ollama is running at http://localhost:11434."
            )
        except json.JSONDecodeError:
            return "Ollama returned an invalid JSON response. Please try again."
        except TimeoutError:
            return "AI generation timed out. Please try again."