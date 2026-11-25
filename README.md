# AgentDesk 🤖

An enterprise-ready, multi-user, Agentic RAG assistant for students, researchers, and professionals.

- **Study Workspace**: Ingests lectures, videos, audio, PDFs, PowerPoints, and spreadsheets. Generates detailed study notes, summaries, flashcards, quizzes, and transcripts.
- **Interactive RAG Chat**: Real-time Q&A with grounded evidence citations `[Source · Page/Timestamp]` and reranked semantic retrieval.
- **Personal Library**: Persistent knowledge repository that preserves summaries, notes, transcripts, and vector embeddings even when raw files are deleted.
- **Storage Conscious**: Safe-by-default storage policy that discards raw media after transcription while preserving structured intelligence.
- **Inbox Agent** (coming in Phase 5): Natural language email querying and deadline extraction into Google Calendar.

---

## 🛠️ Architecture & Tech Stack

- **Frontend**: Streamlit multipage application with dark teal, cream, and terracotta theme (`ui/theme.py`).
- **Backend & Auth**: Supabase (PostgreSQL, Supabase Auth, pgvector, Supabase Storage).
- **Security & Multi-Tenancy**:
  - Row Level Security (RLS) on every table: users can only read and write rows where `user_id = auth.uid()`.
  - RPC function `match_chunks` strictly filters vector similarity search by `user_id`.
  - OAuth refresh tokens encrypted at rest using Fernet symmetric encryption.
- **AI Models** via Hugging Face InferenceClient:
  - **STT**: `openai/whisper-large-v3` (fallback `openai/whisper-large-v3-turbo`)
  - **LLM**: `Qwen/Qwen2.5-72B-Instruct` (fallback `meta-llama/Llama-3.3-70B-Instruct`)
  - **Embeddings**: `BAAI/bge-m3` (1024 dimensions)
  - **Reranker**: `BAAI/bge-reranker-v2-m3`
- **Media Processing**: `ffmpeg`, `yt-dlp`, `pymupdf` (PDF), `python-pptx` (slides), `pandas` & `openpyxl` (spreadsheets).
- **Storage Abstraction**: `FileStore` ABC with `SupabaseFileStore` and S3/Cloudflare R2 compatible `S3FileStore`.

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.11+
- ffmpeg installed and available on your system `PATH`
- Supabase account and project
- Hugging Face API token

### 2. Setup Environment
Copy `.env.example` to `.env` or verify your existing `.env`:
```bash
python agentdesk/scripts/check_env.py
```

### 3. Apply Database Migrations
Open the [Supabase Dashboard](https://supabase.com/dashboard) -> Select your project -> **SQL Editor** -> New Query:
Copy and paste the contents of:
`agentdesk/supabase/migrations/001_initial_schema.sql`
Click **Run**. This enables `pgvector`, creates all tables with RLS policies, and defines the `match_chunks` similarity search function.

### 4. Run the Application
```bash
# Set PYTHONPATH
$env:PYTHONPATH = "." # Windows PowerShell
# or export PYTHONPATH=. # Linux / macOS

streamlit run agentdesk/app.py
```
Open [http://localhost:8501](http://localhost:8501) in your browser.

### 5. Run Test Suite
```bash
pytest agentdesk/tests/ -v
```
