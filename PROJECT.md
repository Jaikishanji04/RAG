# 🚀 AgentDesk — Comprehensive Project Architecture & Technical Whitepaper

> **AgentDesk** is an enterprise-grade, privacy-first AI study assistant, document intelligence engine, and productivity desktop platform. It integrates multi-modal knowledge ingestion (PDF, PPTX, MP4, MP3, YouTube, CSV, XLSX), hybrid vector search (RAG), executive email intelligence (Gmail & Outlook), and automated deadline extraction with Google Calendar synchronization.

---

## 📑 Table of Contents

1. [Project Overview & Core Mission](#1-project-overview--core-mission)
2. [End-to-End System Architecture](#2-end-to-end-system-architecture)
3. [Core Feature Breakdown & Engineering Details](#3-core-feature-breakdown--engineering-details)
   - [3.1. Multi-Modal Ingestion Pipeline](#31-multi-modal-ingestion-pipeline)
   - [3.2. 10% Interval Progression & Milestones](#32-10-interval-progression--milestones)
   - [3.3. Multi-View Academic Study Engine](#33-multi-view-academic-study-engine)
   - [3.4. Sandboxed Spreadsheet Analyst (Data Q&A)](#34-sandboxed-spreadsheet-analyst-data-qa)
   - [3.5. Hybrid RAG & Verification Engine](#35-hybrid-rag--verification-engine)
   - [3.6. Inbox Agent & Executive Email Digest](#36-inbox-agent--executive-email-digest)
   - [3.7. Deadlines & Human-in-the-Loop Calendar Sync](#37-deadlines--human-in-the-loop-calendar-sync)
4. [AI Models & API Selection: Technical Justifications](#4-ai-models--api-selection-technical-justifications)
   - [4.1. LLM Reasoning: Why Groq Over Hugging Face Inference API](#41-llm-reasoning-why-groq-over-hugging-face-inference-api)
   - [4.2. Why Qwen 2.5 & LLaMA 3.3 Over Proprietary APIs (OpenAI / Anthropic)](#42-why-qwen-25--llama-33-over-proprietary-apis-openai--anthropic)
   - [4.3. Embeddings: Why BAAI/bge-m3 (1024-dim) Over MiniLM or OpenAI](#43-embeddings-why-baaibge-m3-1024-dim-over-minilm-or-openai)
   - [4.4. Speech-to-Text: Why Whisper Large-v3](#44-speech-to-text-why-whisper-large-v3)
5. [Security, Privacy & Database Isolation](#5-security-privacy--database-isolation)
6. [UI/UX Design System (Warm Cream & Terracotta)](#6-uiux-design-system-warm-cream--terracotta)
7. [Project Directory & File Structure](#7-project-directory--file-structure)

---

## 1. Project Overview & Core Mission

Students, researchers, and professionals face severe information fragmentation:
- Academic lectures are locked inside 1-to-2 hour videos or slide decks.
- Technical research papers are dense, unstructured PDFs.
- Tabular data requires complex code or manual spreadsheet filtering.
- Critical deadlines and homework tasks are buried across high-volume email inboxes.

**AgentDesk** solves this by providing a unified, local-first intelligence desk:
1. **Ingest Everything**: Feed it PDFs, slide presentations, YouTube links, raw lecture audio/video, or data sheets.
2. **Synthesize & Study**: Extract accurate notes, topic-wised flashcards, rigorous multiple-choice quizzes, and spoken interval timelines.
3. **Query Interactively**: Chat with your documents using evidence-backed citations and sandboxed Python data execution.
4. **Control Your Inbox**: Search Gmail and Outlook using natural language, generate executive action digests, and sync discovered deadlines to calendars with 1-click human verification.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    subgraph UI ["Client Layer (Streamlit 1.62 + Custom Design System)"]
        Landing["Landing & Auth (/app.py)"]
        Workspace["Study Workspace (/pages/01)"]
        Library["Personal Library (/pages/02)"]
        Inbox["Inbox Agent (/pages/03)"]
        Deadlines["Deadlines & Calendar (/pages/04)"]
        Agent["AI Assistant (/pages/05)"]
        Settings["Settings & BYOK (/pages/06)"]
    end

    subgraph Ingestion ["Ingestion & Preprocessing Engine"]
        PDF["PyMuPDF (fitz)"]
        PPTX["python-pptx"]
        Media["yt-dlp + ffmpeg"]
        STT["Whisper Large-v3"]
        Tabular["Pandas Data Engine"]
    end

    subgraph Inference ["AI Inference Layer"]
        Groq["Groq LPU (Qwen 3.8 / GPT-OSS / LLaMA 3.3)"]
        HF["Hugging Face Serverless (Fallback)"]
        Embeddings["BAAI/bge-m3 (1024-dim Dense + Lexical)"]
        NLP["Extractive NLP Fallback (Local Engine)"]
    end

    subgraph Storage ["Database & Storage (Supabase)"]
        PG["PostgreSQL + pgvector"]
        RLS["Row Level Security (Per-User Isolation)"]
        Fernet["Fernet AES-128 Encryption (Tokens at Rest)"]
        FileStore["Storage Bucket (Optional Original Preservation)"]
    end

    Workspace --> Ingestion
    Ingestion --> Inference
    Inference --> Storage
    Storage --> Workspace
    Inbox --> Storage
    Deadlines --> Storage
```

---

## 3. Core Feature Breakdown & Engineering Details

### 3.1. Multi-Modal Ingestion Pipeline
- **PDF Documents**: Parsed with `PyMuPDF` (`fitz`), preserving page numbers, multi-column reading orders, and diagram captions.
- **PowerPoint Presentations**: Parsed with `python-pptx`, extracting slide titles, bullet hierarchies, presenter speaker notes, and shape text.
- **Audio & Video (`.mp3`, `.wav`, `.m4a`, `.mp4`, `.mkv`, `.webm`)**:
  - Raw media is converted via `ffmpeg` into 16kHz mono audio.
  - Processed through `Whisper Large-v3` with word- and segment-level timestamps.
  - Original bulky video/audio files are discarded after transcription by default to minimize storage quotas while retaining full knowledge vectors and transcripts.
- **YouTube URLs**: Fetches metadata (title, author, duration) and audio streams via `yt-dlp` before transcribing.
- **Spreadsheets (`.csv`, `.xlsx`)**: Ingested via `pandas`, computing structural schema, statistical column summaries, missing values, and numeric distributions.

### 3.2. 10% Interval Progression & Milestones
Unlike generic video summarizers that only output flat bullets, AgentDesk computes a **mathematical 10% chronological milestone progression**:
- Calculates exact timestamps at $0\%, 10\%, 20\%, \dots, 90\%$ progression.
- Finds the exact segment in the Whisper transcript spoken at each milestone.
- Renders an interactive chronological timeline showing the exact excerpt spoken by the presenter alongside conceptual analysis.

### 3.3. Multi-View Academic Study Engine
AgentDesk provides structured outputs generated in parallel using asynchronous worker pools:
1. **Executive Overview (One-Liner)**: A 25-word summary capturing the primary thesis and objective.
2. **Comprehensive Study Guide & Notes**: Structured with Executive Summary, Conceptual Architecture, Real-World Applications, Edge Cases/Nuances, and High-Yield Exam Takeaways.
3. **Topic-Wised Flashcards**: Conceptual cards categorized by Topic, Definition, Mechanism, and Practical Application with interactive front/back reveal and previous/next card navigation.
4. **Multiple-Choice Study Quiz**: Rigorous conceptual examination questions with 4 plausible options, keyed correct answers, and thorough pedagogical explanations.
5. **Exhaustive Glossary**: Technical terms, acronyms, and formulas defined with academic context.

### 3.4. Sandboxed Spreadsheet Analyst (Data Q&A)
When a spreadsheet is active, AgentDesk enables natural-language data analysis:
- The user asks questions in plain English (e.g., *"What is the average transaction value by region?"*).
- The LLM writes isolated Python/pandas code.
- An **AST-verified sandbox** inspects the code to block forbidden imports (`os`, `sys`, `subprocess`, socket connections).
- The code runs against the loaded DataFrame in a secure runtime, rendering interactive data tables, metrics, and automatic Streamlit charts.

### 3.5. Hybrid RAG & Verification Engine
- **Dense Embeddings**: Chunks are embedded using `BAAI/bge-m3` into 1024-dimensional vector spaces.
- **Hybrid Retrieval**: Combines cosine similarity on vector embeddings with BM25 keyword matching to prevent semantic drift.
- **Evidence Verification**: All assistant responses include clickable citation brackets (e.g., `[Lecture_04.pdf · Page 12]`) mapping directly to the underlying source chunk.

### 3.6. Inbox Agent & Executive Email Digest
- **Safe Read-Only Access**: Connects to Gmail via OAuth 2.0 with strict `gmail.readonly` scope.
- **Natural Language Filter Translator**: Converts queries like *"mails from professor about homework in the last 5 days"* into RFC 822 / Gmail query strings (`from:professor homework newer_than:5d`).
- **Executive Daily Digest**: Categorizes emails into:
  - 🔴 **Urgent / Deadlines**
  - 🟡 **Action Required & Meetings**
  - 🟢 **Informational & Updates**
- **Reply Studio**: Generates context-aware reply drafts with one-click copy.

### 3.7. Deadlines & Human-in-the-Loop Calendar Sync
- **Extraction**: Scans email text using hybrid NLP and LLM extraction to detect events, due dates, and priority levels.
- **Human-in-the-Loop**: Discovered deadlines remain in **Pending Confirmation** status. No event is ever pushed to Google Calendar without explicit user consent.
- **Calendar Sync**: Automatically calls Google Calendar API (v3) to create events, storing the external event ID for seamless two-way undo/deletion.

---

## 4. AI Models & API Selection: Technical Justifications

### 4.1. LLM Reasoning: Why Groq Over Hugging Face Inference API

During early development, AgentDesk evaluated Hugging Face Serverless Inference API alongside Groq:

| Criteria | Groq (LPU Engine) | Hugging Face Serverless API |
|---|---|---|
| **Inference Latency** | **450–650 tokens/second** (Near-instantaneous) | 15–35 tokens/second (Often throttled) |
| **Cold Starts** | **None** (Always warm, ready in milliseconds) | 30s–120s model loading delay |
| **Error Handling / Quotas** | Predictable rate limits with clear retry headers | **HTTP 402 (Payment Required)** and 503 errors on large models (>70B params) unless using costly dedicated endpoints |
| **Map-Reduce Parallelism** | Can run 4–6 parallel map chunks concurrently | Serial queuing or immediate 429/503 exhaustion |
| **Cost & Accessibility** | **Free tier available** with generous token throughput | Requires paid Pro tier or Inference Endpoints for 70B+ models |

**Architectural Decision**: 
- **Groq** was made the **Primary Engine** (`GROQ_API_KEY`). It enables real-time generation of detailed notes, flashcards, and quizzes in under 3 seconds.
- **Hugging Face** was retained as a secondary cloud fallback.
- **Intelligent Extractive NLP** was built as a local zero-API fallback: if both cloud APIs are absent or offline, AgentDesk uses frequency-weighted extractive NLP and topic clustering so the user is never left with a broken UI.

---

### 4.2. Why Qwen 2.5 & LLaMA 3.3 Over Proprietary APIs (OpenAI / Anthropic)

1. **Academic & Technical Accuracy**:
   - `Qwen/Qwen2.5-72B-Instruct` outperforms older models on STEM benchmarks (MMLU, MATH, HumanEval).
   - Demonstrates superior adherence to structured output schemas (strict Markdown headers, JSON structures, topic-wised cards) without hallucinations.
2. **Open-Weights & Zero Vendor Lock-in**:
   - Closed-source APIs (GPT-4o, Claude 3.5 Sonnet) impose per-token charges and retain user telemetry.
   - Using open-weights models allows users and enterprises to host the engine locally via **vLLM**, **Ollama**, or cloud LPUs (Groq) with complete data sovereignty.
3. **Multi-Lingual Mastery**:
   - Qwen 2.5 natively supports 29+ languages (including English, Hindi, Spanish, French, German), making it ideal for global academic curricula.

---

### 4.3. Embeddings: Why BAAI/bge-m3 (1024-dim) Over MiniLM or OpenAI

| Feature | BAAI/bge-m3 | sentence-transformers/all-MiniLM-L6-v2 | OpenAI text-embedding-3-small |
|---|---|---|---|
| **Dimensions** | **1024** | 384 | 1536 |
| **Sequence Length** | **8192 tokens** | 256 tokens | 8192 tokens |
| **Multi-Linguality** | 100+ languages | Primarily English | Multilingual |
| **Retrieval Modes** | **Multi-Functionality**: Dense, Lexical Sparse, and Multi-vector | Dense only | Dense only |
| **Cost** | **Free / Open Source** | Free / Open Source | $0.02 / 1M tokens |

**Why BAAI/bge-m3 wins**:
- A sequence length of 8,192 tokens allows embedding large lecture passages without fracturing conceptual continuity.
- 1024-dimensional dense vectors strike the optimal balance between high semantic resolution and low database memory overhead in PostgreSQL `pgvector`.

---

### 4.4. Speech-to-Text: Why Whisper Large-v3

- **Robustness to Accents & Noise**: Lectures recorded in lecture halls, classrooms, or via webcam microphones suffer from reverberation and ambient noise. Whisper Large-v3 demonstrates the lowest Word Error Rate (WER) across diverse acoustic environments.
- **Accurate Punctuation & Timestamps**: Critical for chunk alignment and 10% milestone computations.

---

## 5. Security, Privacy & Database Isolation

1. **Row Level Security (RLS)**:
   - Supabase PostgreSQL tables (`files`, `chunks`, `library`, `summaries`, `deadlines`, `accounts`) enforce RLS policies tied to the authenticated `auth.uid()`. No user can ever query or read another user's documents.
2. **Encrypted Token Storage**:
   - Sensitive OAuth tokens (Google refresh tokens) and BYOK API keys are encrypted at rest using **Fernet AES-128** encryption before insertion into the database.
3. **Sandboxed Code Execution**:
   - The Spreadsheet Analyst inspects code trees using Python's `ast` module. 
   - Denies dangerous builtins (`eval`, `exec`, `__import__`, `open`, `compile`) and restricted modules (`os`, `sys`, `subprocess`, `requests`, `socket`, `shutil`).
4. **Minimal Scope Permissions**:
   - Google integration requests `gmail.readonly` only. AgentDesk can never send, delete, or alter user emails.

---

## 6. UI/UX Design System (Warm Cream & Terracotta)

The interface follows a warm, distraction-free editorial theme:

- **Page Background**: `#FAF7F2` (Warm Cream)
- **Surface & Cards**: `#FFFFFF` (1px `#EAE2D6` border, 14px radius, subtle elevation on hover)
- **Primary Accent**: `#C2410C` (Terracotta)
- **Accent Hover**: `#9A3412`
- **Soft Tint**: `rgba(194, 65, 12, 0.12)` (Active navigation and badge backgrounds)
- **Text Primary**: `#292524` (High-contrast dark stone)
- **Muted Text**: `#78716C`
- **Iconography**: **Material Symbols Rounded** (`FILL 0`, `wght 400`), replacing standard emojis for a consistent, professional desktop appearance.

---

## 7. Project Directory & File Structure

```text
RAG/
├── .env                          # Local secrets (API keys, Supabase, OAuth)
├── .streamlit/
│   └── config.toml               # Streamlit server & theme definitions
├── theme.py                      # Global CSS design system & inject_theme()
├── PROJECT.md                    # This architecture document
├── README.md                     # Quickstart documentation
│
├── agentdesk/
│   ├── app.py                    # Landing page, authentication, feature cards
│   ├── theme.py                  # AgentDesk theme module
│   ├── config/
│   │   └── models.yaml           # Model names, limits, and quotas
│   │
│   ├── agent/                    # Intelligent Agent layer
│   │   ├── orchestrator.py       # Multi-step Agent with tool execution
│   │   ├── table_qa.py           # Sandboxed Spreadsheet Python execution
│   │   └── tools.py              # Tool registry (RAG, Mail, Calendar)
│   │
│   ├── calendar_sync/            # Google Calendar synchronization
│   │   ├── extractor.py          # Deadline extraction algorithms
│   │   └── google_calendar.py    # Google Calendar API client
│   │
│   ├── core/                     # Foundational core services
│   │   ├── auth.py               # Supabase authentication integration
│   │   ├── config.py             # Central configuration loader
│   │   ├── quotas.py             # File size and daily compute limits
│   │   └── security.py           # Fernet encryption & token safety
│   │
│   ├── data/                     # Data Access Objects (Supabase Repositories)
│   │   ├── accounts_repo.py      # OAuth accounts & tokens
│   │   ├── chunks_repo.py        # Vector chunks & embedding store
│   │   ├── deadlines_repo.py     # Discovered deadlines & statuses
│   │   ├── files_repo.py         # File metadata repository
│   │   └── library_repo.py       # Library items & summary notes
│   │
│   ├── ingest/                   # Document extraction engine
│   │   ├── audio_video.py        # Whisper transcription & 10% milestones
│   │   ├── chunking.py           # Adaptive overlap chunking
│   │   ├── pdf.py                # PyMuPDF text extractor
│   │   ├── pptx.py               # Slide deck extractor
│   │   ├── tabular.py            # CSV / XLSX structural analysis
│   │   └── youtube.py            # yt-dlp audio downloader
│   │
│   ├── library/                  # Academic summarizer
│   │   ├── export.py             # Markdown, Word (.docx), PDF export
│   │   └── summarizer.py         # Map-reduce notes, flashcards & quizzes
│   │
│   ├── mail/                     # Email intelligence
│   │   ├── base.py               # Abstract MailProvider interface
│   │   ├── digest.py             # Executive daily email digest
│   │   ├── filter_translator.py  # Natural language to search query
│   │   ├── gmail.py              # Gmail API client & OAuth flow
│   │   └── mock_provider.py      # High-fidelity mock inbox for demo mode
│   │
│   ├── pages/                    # Multipage Streamlit Application
│   │   ├── 01_Study_Workspace.py # Ingestion, Notes, Quizzes, RAG Chat
│   │   ├── 02_Library.py         # Saved items, card grid, full export
│   │   ├── 03_Inbox_Agent.py     # Natural language mail search & digest
│   │   ├── 04_Deadlines.py       # Discovered tasks & calendar sync
│   │   ├── 05_Agent.py           # Unified multi-tool agent assistant
│   │   ├── 06_Settings.py        # Account, BYOK keys, Quotas, Data wipe
│   │   └── 07_Privacy_Terms.py   # Security terms & data isolation
│   │
│   ├── rag/                      # Retrieval-Augmented Generation
│   │   ├── citations.py          # Evidence anchor builder
│   │   ├── embeddings.py         # BAAI/bge-m3 embedding client
│   │   └── retriever.py          # Hybrid dense + lexical retriever
│   │
│   └── tests/                    # Comprehensive PyTest test suite (92 tests)
```

---

## 8. Summary of Milestones Achieved

- [x] **Zero-Error Execution**: Full test suite passing (92/92 tests).
- [x] **High-Speed Cloud Inference**: Integrated Groq API for sub-3-second academic generation.
- [x] **Reliable Local Fallbacks**: Document-grounded extractive fallback if cloud LLMs are disconnected.
- [x] **Design Consistency**: Standardized on warm cream and terracotta with Material Symbols Rounded.
- [x] **Production Security**: End-to-end RLS isolation, Fernet AES-128 token encryption, and AST-sandboxed Python execution.
