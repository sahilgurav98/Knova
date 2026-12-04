# Knova — Adaptive AI Learning Assistant

> *"Illuminate what you don’t know yet."*

**Knova** is a full-stack, multimodal adaptive learning assistant built with **React**, **Flask**, **LangGraph**, **ChromaDB**, and **MySQL**. Upload lecture PDFs, slide decks, Word documents, text notes, or photos of handwritten notes, study with a citation-grounded AI tutor over real-time streaming chat, take MCQ and rubric-graded theoretical quizzes, and track concept-level mastery over time.

---

## Key Features

- **Multimodal Document Ingestion**
  - Supports **PDF, PPT, PPTX, DOCX, TXT, PNG, JPG, JPEG** (up to 25 MB).
  - Extracts digital text with PyMuPDF (`fitz`), `python-docx`, and `python-pptx`.
  - Automatically detects scanned/image-heavy PDF pages (`< 40` extracted characters) and runs concurrent Vision OCR (`GeminiVisionProvider`) to preserve headings, Markdown tables, and LaTeX equations.
  - Processes files asynchronously in the background with live status polling (`uploaded` → `processing` → `ready` / `failed`) and one-click retry.

- **Citation-Grounded Agentic RAG**
  - LangGraph `create_agent` orchestrated with 6 study tools:
    - `search_user_documents` — retrieves only from the authenticated user's `ready` documents in ChromaDB with **document name, page number, and section citations**.
    - `generate_quiz` — creates quizzes directly from chat and surfaces an interactive quiz card.
    - `evaluate_quiz` — grades quiz attempts and updates mastery.
    - `analyze_knowledge_gaps` — inspects weak concepts and repeated mistakes.
    - `generate_learning_recommendations` — suggests prioritized revision steps.
    - `web_search` — optional external search via Tavily when `TAVILY_API_KEY` is configured.
  - Real-time **Server-Sent Events (SSE)** token streaming (`?stream=1`) with live tool-status indicators, **Stop** stream cancellation (`AbortController`), and **Regenerate** support.
  - Bounded sliding-window memory (`CONTEXT_WINDOW_MESSAGES`) with asynchronous background conversation summarization.

- **Quiz Studio & Rubric Evaluation**
  - Generate **MCQ**, **Theoretical**, or **Mixed** quizzes (`1–15` questions, `easy` / `medium` / `hard`), optionally grounded in a specific uploaded document.
  - Deterministic MCQ grading and single-call batched JSON rubric grading for theoretical answers, returning `score_ratio`, detailed feedback, and missing key points.
  - Idempotent submissions via `submission_token` and one-click **"Review Missed Concepts with Knova"** handoff back to the tutor.

- **Performance & Mastery Radar**
  - Difficulty-weighted adaptive mastery updates (`easy: 0.85`, `medium: 1.0`, `hard: 1.2`) with prior-attempt dampening.
  - Interactive Recharts dashboards for score progression, concept mastery tiers, mastery distribution, and actionable study recommendations.

- **Safety, Isolation & Reliability**
  - JWT authentication (`Flask-JWT-Extended`) with strict per-user isolation in SQL and ChromaDB `where` filters; deleting a document removes its disk file, DB row, and ChromaDB vectors.
  - Per-user sliding-window rate limiting (`30 req/min` default on chat), bounded exponential backoff + jitter on transient `429`/`5xx`/timeout errors, and explicit AI-grading disclaimers.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 5, Tailwind CSS, React Router v6, Axios, Recharts, Lucide React, `react-markdown`, `remark-gfm`, `remark-math`, `rehype-katex`, KaTeX |
| **Backend** | Flask 3, Flask-CORS, Flask-JWT-Extended, Flask-SQLAlchemy, Flask-Migrate, SQLAlchemy 2.0, PyMySQL |
| **AI & RAG** | LangChain, LangGraph, `langchain-google-genai`, `langchain-openai`, `google-genai`, ChromaDB, Tavily |
| **Document Parsing** | PyMuPDF (`fitz`), `python-docx`, `python-pptx`, Pillow (`PIL`) |
| **Testing** | `pytest` (isolated SQLite + temporary Chroma/upload directories) |

---

## Project Structure

```text
adaptive-learning-assistant/
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   │   ├── providers/          # LLM, Embedding, and Vision provider adapters
│   │   │   ├── agent.py            # LangGraph agent + SSE streaming + retry handling
│   │   │   ├── memory.py           # Bounded history window + async summary compression
│   │   │   ├── prompts.py          # Personalized, grounded system prompt builder
│   │   │   ├── rag.py              # Cached ChromaDB VectorStoreManager + model checks
│   │   │   └── tools.py            # 6 agent tools (RAG, quizzes, gaps, recs, web search)
│   │   ├── analytics/
│   │   │   └── mastery_engine.py   # Difficulty-weighted mastery & recommendation engine
│   │   ├── document_processing/
│   │   │   ├── extractors.py       # PDF, DOCX, PPTX, TXT, image & concurrent OCR extraction
│   │   │   └── pipeline.py         # Chunking & async ingestion worker
│   │   ├── models/                 # SQLAlchemy models (User, Document, Quiz, Mastery, etc.)
│   │   ├── quiz/
│   │   │   └── engine.py           # Quiz generation & batch theoretical rubric grading
│   │   ├── routes/                 # auth, profile, documents, chat, quizzes, analytics
│   │   ├── utils/                  # rate_limit.py, resilience.py
│   │   ├── config.py
│   │   └── __init__.py             # App factory, CORS, error handlers, /api/health
│   ├── tests/
│   │   └── test_learning_assistant.py
│   ├── requirements.txt
│   └── run.py
└── frontend/
    ├── public/assets/knova-logo.png
    ├── src/
    │   ├── components/
    │   │   ├── layout/AppShell.jsx
    │   │   ├── MarkdownRenderer.jsx
    │   │   └── QuizStudioModal.jsx
    │   ├── context/AuthContext.jsx
    │   ├── pages/                  # LandingPage, AuthPage, OnboardingPage, WorkspacePage, AnalyticsPage
    │   ├── services/api.js
    │   ├── App.jsx
    │   └── index.css
    ├── package.json
    └── vite.config.js
```

---

## Getting Started

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** & **npm**
- **MySQL** (or compatible SQLAlchemy database URL)
- API key for **Gemini** (`GEMINI_API_KEY`) and/or **xAI / OpenAI-compatible** (`XAI_API_KEY`), plus optional `TAVILY_API_KEY` for web search.

### 1. Backend Setup

```bash
cd adaptive-learning-assistant/backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

Create `backend/.env` (use `backend/.env.example` as a template, replacing placeholder values with your own secrets and DB credentials):

```env
FLASK_ENV=development
SECRET_KEY=replace-with-strong-secret-key
JWT_SECRET_KEY=replace-with-32-plus-byte-jwt-secret

DATABASE_URL=mysql+pymysql://root:your_password@localhost:3306/adaptive_learning
LANGGRAPH_CHECKPOINT_DB=./storage/langgraph_checkpoints.sqlite

LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
VISION_PROVIDER=gemini
VISION_MODEL=gemini-3.8-flash
GEMINI_API_KEY=your_gemini_api_key

EMBEDDING_PROVIDER=gemini
EMBEDDING_MODEL=gemini-embedding-001
CHROMA_PERSIST_DIRECTORY=./chroma_data
CHROMA_COLLECTION=learning_documents

TAVILY_API_KEY=your_optional_tavily_key
FRONTEND_ORIGIN=http://localhost:5173
```

Initialize the database tables and start the Flask server:

```bash
python run.py
```

The backend runs on `http://localhost:5000` (health check: `GET /api/health`).

### 2. Frontend Setup

```bash
cd adaptive-learning-assistant/frontend
npm install
```

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:5000/api
```

Start the Vite dev server:

```bash
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests & Production Build

- **Backend test suite (`pytest`):**
  ```bash
  cd adaptive-learning-assistant/backend
  python -m pytest -v
  ```
- **Frontend production build:**
  ```bash
  cd adaptive-learning-assistant/frontend
  npm run build
  ```

---

## API Overview

| Prefix | Purpose |
| :--- | :--- |
| `/api/auth` | Register, login, and fetch current user (`/me`) |
| `/api/profile` | Get and update student learning profile |
| `/api/documents` | Upload, list, check status, retry failed ingestion, delete (with vector cleanup) |
| `/api/chat` | Create/list/rename/delete conversations; send messages (`?stream=1` for SSE) |
| `/api/quizzes` | Generate, list, view, submit, rename, and delete quizzes |
| `/api/analytics` | Overview KPIs, score series, concept mastery, and personalized recommendations |
