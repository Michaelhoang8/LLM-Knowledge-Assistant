from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()


SYSTEM_PROMPT = """You are a concise knowledge assistant.
Answer only from the provided context when possible. If the context does not
contain the answer, say what is missing and give a careful general answer."""


@dataclass(frozen=True)
class KnowledgeItem:
    title: str
    body: str


KNOWLEDGE_BASE: list[KnowledgeItem] = [
    KnowledgeItem(
        title="Application overview",
        body=(
            "This project is an LLM-powered knowledge assistant built with a "
            "Python FastAPI backend, the OpenAI API, and a React frontend."
        ),
    ),
    KnowledgeItem(
        title="Backend responsibilities",
        body=(
            "The backend accepts user questions, retrieves relevant context, "
            "builds prompts, calls the OpenAI API, and returns generated answers."
        ),
    ),
    KnowledgeItem(
        title="Frontend responsibilities",
        body=(
            "The frontend provides an interface for asking questions, viewing "
            "answers, and inspecting which context snippets were used."
        ),
    ),
    KnowledgeItem(
        title="Context management",
        body=(
            "Context management improves answer quality by selecting relevant "
            "knowledge snippets, including recent conversation turns, and "
            "keeping prompts focused."
        ),
    ),
]


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: List[ChatMessage] = Field(default_factory=list, max_length=8)


class ContextSnippet(BaseModel):
    title: str
    body: str


class AskResponse(BaseModel):
    answer: str
    context: list[ContextSnippet]


app = FastAPI(title="LLM Knowledge Assistant API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def retrieve_context(question: str, limit: int = 3) -> list[KnowledgeItem]:
    query_terms = {
        term.strip(".,?!:;()[]{}\"'").lower()
        for term in question.split()
        if len(term.strip(".,?!:;()[]{}\"'")) > 2
    }

    scored: list[tuple[int, KnowledgeItem]] = []
    for item in KNOWLEDGE_BASE:
        searchable = f"{item.title} {item.body}".lower()
        score = sum(1 for term in query_terms if term in searchable)
        scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    selected = [item for score, item in scored if score > 0][:limit]
    return selected or KNOWLEDGE_BASE[:limit]


def build_messages(request: AskRequest, context: list[KnowledgeItem]) -> list[dict[str, str]]:
    context_text = "\n\n".join(
        f"Title: {item.title}\nContent: {item.body}" for item in context
    )
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": f"Context:\n{context_text}"},
    ]

    for message in request.history[-6:]:
        messages.append({"role": message.role, "content": message.content})

    messages.append({"role": "user", "content": request.question})
    return messages


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="OPENAI_API_KEY is not configured on the backend.",
        )

    context = retrieve_context(request.question)
    client = OpenAI(api_key=api_key)

    try:
        completion = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            messages=build_messages(request, context),
            temperature=0.2,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    answer = completion.choices[0].message.content or ""
    return AskResponse(
        answer=answer,
        context=[ContextSnippet(title=item.title, body=item.body) for item in context],
    )
