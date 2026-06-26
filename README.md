# LLM-Powered Knowledge Assistant

A full-stack AI knowledge assistant built with Python, FastAPI, the OpenAI API, and React. The app lets users ask questions, retrieves relevant context from a local knowledge base, and generates focused answers through an LLM-powered backend.

## Tech Stack

- **Frontend:** React, TypeScript, Vite, CSS
- **Backend:** Python, FastAPI, Pydantic
- **AI Integration:** OpenAI API
- **Runtime:** Node.js, Uvicorn

## Features

- Ask natural-language questions through a React interface
- Retrieve relevant context snippets before generating an answer
- Use recent conversation history for better follow-up responses
- Display generated answers alongside the context used
- Handle loading, empty, and error states in the UI
- Provide a FastAPI backend with `/ask` and `/health` endpoints

## Demo Flow

1. Enter a question in the frontend.
2. The React app sends the question and recent history to the backend.
3. The backend selects relevant knowledge snippets.
4. The selected context is sent to the OpenAI API with the user's question.
5. The generated answer and retrieved context are returned to the frontend.

## Project Structure

```text
knowledge-assistant/
  backend/
    app/
      main.py
    .env.example
    requirements.txt
  frontend/
    src/
      App.tsx
      styles.css
    index.html
    package.json
  README.md
```

## Getting Started

### Prerequisites

- Python 3.10 or newer
- Node.js and npm
- OpenAI API key

### Backend Setup

From the project root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and add your OpenAI API key:

```text
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4.1-mini
```

Start the API:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The backend health check is available at:

```text
http://127.0.0.1:8000/health
```

### Frontend Setup

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend:

```text
http://127.0.0.1:5173/
```

## How It Works

The backend contains a small local knowledge base. When a question is submitted, the backend scores those knowledge snippets against the user's question, selects the most relevant ones, and includes them in the prompt sent to the OpenAI API.

The frontend keeps the interaction simple: users submit questions, view responses, and see which context snippets were used to generate the answer.

## API Endpoints

### `GET /health`

Returns a simple health check response.

```json
{
  "status": "ok"
}
```

### `POST /ask`

Accepts a question and optional conversation history.

```json
{
  "question": "What does the backend do?",
  "history": []
}
```

Returns an answer and the retrieved context snippets.

## Environment Variables

Create `backend/.env` from `backend/.env.example`.

```text
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4.1-mini
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

## Future Improvements

- Replace the local knowledge list with uploaded documents or a database
- Add embeddings and vector search for stronger retrieval
- Stream responses from the backend for faster answers
- Add authentication and saved user workspaces
- Support document upload and indexing
