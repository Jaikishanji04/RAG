"""Script to generate the updated, ultra-detailed AgentDesk Team Roles & Viva Defense Guide PDF.

Tailored specifically for Jai, Krish, Khushi, and Harshit with plain-English scripts,
novelty points, and cross-questioning defense strategies.
"""
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and draw total page numbers and headers."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#78716C"))

        # Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(
                40,
                letter[1] - 28,
                "AgentDesk — DPRC & Mentor Presentation Guide (Jai, Krish, Khushi, Harshit)",
            )
            self.setStrokeColor(colors.HexColor("#EAE2D6"))
            self.setLineWidth(0.5)
            self.line(40, letter[1] - 32, letter[0] - 40, letter[1] - 32)

        # Footer (all pages)
        footer_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(letter[0] - 40, 22, footer_text)
        self.drawString(
            40,
            22,
            "Confidential • Comprehensive Project Guide & Viva Defense Strategy",
        )
        self.setStrokeColor(colors.HexColor("#EAE2D6"))
        self.setLineWidth(0.5)
        self.line(40, 32, letter[0] - 40, 32)
        self.restoreState()


def build_pdf(filename: str):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()

    # Color Palette
    PRIMARY = colors.HexColor("#C2410C")        # Terracotta
    PRIMARY_DARK = colors.HexColor("#9A3412")
    TEXT_DARK = colors.HexColor("#292524")
    TEXT_MUTED = colors.HexColor("#78716C")
    BG_CARD = colors.HexColor("#FAF7F2")
    BORDER_COLOR = colors.HexColor("#EAE2D6")
    HIGHLIGHT_BG = colors.HexColor("#FFF7ED")

    # Typography styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=PRIMARY,
        spaceAfter=3,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=TEXT_DARK,
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=TEXT_MUTED,
        spaceAfter=8,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=PRIMARY_DARK,
        spaceBefore=10,
        spaceAfter=5,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        textColor=TEXT_DARK,
        spaceBefore=7,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.3,
        leading=11.8,
        textColor=TEXT_DARK,
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.3,
        leading=11.8,
        textColor=TEXT_DARK,
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=2.5,
    )
    callout_style = ParagraphStyle(
        "Callout",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.3,
        leading=11.5,
        textColor=TEXT_DARK,
    )
    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10,
        textColor=TEXT_DARK,
    )
    table_hdr_style = ParagraphStyle(
        "TableHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.8,
        leading=10,
        textColor=colors.white,
    )

    story = []

    # =========================================================================
    # HEADER / TITLE
    # =========================================================================
    story.append(Paragraph("AgentDesk — DPRC & Mentor Presentation Guide", title_style))
    story.append(
        Paragraph(
            "Complete Role Blueprint, Simple Plain-English Scripts, Project Novelty & Cross-Questioning Defense",
            subtitle_style,
        )
    )
    story.append(
        Paragraph(
            "<b>Team Members:</b> Jai &nbsp;|&nbsp; Krish &nbsp;|&nbsp; Khushi &nbsp;|&nbsp; Harshit &nbsp;&nbsp;•&nbsp;&nbsp; "
            "<b>Project:</b> AgentDesk (Agentic RAG Study Assistant) &nbsp;&nbsp;•&nbsp;&nbsp; "
            "<b>Verified Test Suite:</b> 92/92 Passing (100%)",
            meta_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceAfter=8))

    # =========================================================================
    # SECTION 1: THE 5 MAJOR NOVELTIES OF AGENTDESK
    # =========================================================================
    story.append(Paragraph("1. Core Novelty of AgentDesk (Why This Project Stands Out)", h1_style))
    story.append(
        Paragraph(
            "Mentors and DPRC evaluators frequently ask: <i>'Isn't this just another wrapper around ChatGPT or LangChain? What is novel here?'</i> "
            "AgentDesk has <b>5 major technical novelties</b> that distinguish it from standard college projects:",
            body_style,
        )
    )

    novelty_table_data = [
        [
            Paragraph("Novelty Factor", table_hdr_style),
            Paragraph("Standard / Generic Projects", table_hdr_style),
            Paragraph("AgentDesk Innovation", table_hdr_style),
        ],
        [
            Paragraph("<b>1. 10% Chronological Milestone Progression</b>", table_cell_style),
            Paragraph("Outputs a single flat summary of a 1-hour video lecture with no time mapping.", table_cell_style),
            Paragraph("<b>Mathematical Progression:</b> Computes exact timestamps at 0%, 10%, 20%...90% duration, matching the spoken Whisper segment with concepts so students can follow lecture progression chronologically.", table_cell_style),
        ],
        [
            Paragraph("<b>2. Multi-Tier Cascade with Offline Extractive NLP Fallback</b>", table_cell_style),
            Paragraph("Completely crashes with HTTP 429 or 500 error if the LLM API limit or internet drops.", table_cell_style),
            Paragraph("<b>Graceful Degradation:</b> Cascades from Groq ➔ Hugging Face ➔ <b>Local Extractive NLP</b> (TF-IDF frequency scoring + regex linguistics). Builds flashcards, notes, and MCQs offline in 50ms with zero API cost.", table_cell_style),
        ],
        [
            Paragraph("<b>3. AST-Sandboxed Tabular Code Execution</b>", table_cell_style),
            Paragraph("Chatbot hallucinates calculations or unsafely runs raw Python code on the host machine.", table_cell_style),
            Paragraph("<b>Syntax-Tree Sandboxing:</b> The LLM writes real Python/pandas code, but an AST parser inspects the syntax tree and strictly blocks forbidden modules (<code>os</code>, <code>sys</code>, <code>subprocess</code>) before execution.", table_cell_style),
        ],
        [
            Paragraph("<b>4. True Agentic ReAct Loop vs. Linear RAG</b>", table_cell_style),
            Paragraph("Rigid linear pipe: User Query ➔ Vector Search ➔ Answer. Cannot use tools or take actions.", table_cell_style),
            Paragraph("<b>Autonomous Tool Calling:</b> The LLM reasons iteratively (up to 5 rounds) choosing between vector search, pandas execution, natural-language Gmail querying, and Google Calendar scheduling.", table_cell_style),
        ],
        [
            Paragraph("<b>5. Unified Relational + Vector Storage with RLS</b>", table_cell_style),
            Paragraph("Splits data across Pinecone + MongoDB with no native user permissions or transactional integrity.", table_cell_style),
            Paragraph("<b>Postgres + pgvector in Supabase:</b> Vectors and metadata live in the same DB. <b>Row-Level Security (RLS)</b> physically prevents cross-user leaks, and <code>ON DELETE CASCADE</code> prevents ghost vectors.", table_cell_style),
        ],
    ]
    t_nov = Table(novelty_table_data, colWidths=[120, 160, 250])
    t_nov.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_CARD]),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ])
    )
    story.append(t_nov)
    story.append(Spacer(1, 6))

    # =========================================================================
    # SECTION 2: TEAM ROLES & PRESENTATION TIMELINE
    # =========================================================================
    story.append(Paragraph("2. Official Role Division & 18-Minute Presentation Timeline", h1_style))

    roles_summary = [
        [
            Paragraph("Team Member", table_hdr_style),
            Paragraph("Official Title", table_hdr_style),
            Paragraph("Technical Focus Area", table_hdr_style),
            Paragraph("Speaking Time", table_hdr_style),
        ],
        [
            Paragraph("<b>Jai</b>", table_cell_style),
            Paragraph("System Architect & Ingestion Lead", table_cell_style),
            Paragraph("Problem Statement, System Overview, Multi-modal Ingestion (PDF, PPTX, Media), Academic Study Engine", table_cell_style),
            Paragraph("Min 0:00 - 4:00", table_cell_style),
        ],
        [
            Paragraph("<b>Krish</b>", table_cell_style),
            Paragraph("AI Models & Hybrid RAG Specialist", table_cell_style),
            Paragraph("Adaptive Chunking, BGE-M3 1024-dim Embeddings, Hybrid BM25+Dense Retrieval, Groq vs HF, Offline Fallback", table_cell_style),
            Paragraph("Min 4:00 - 8:00", table_cell_style),
        ],
        [
            Paragraph("<b>Khushi</b>", table_cell_style),
            Paragraph("Agentic Intelligence & Automation Lead", table_cell_style),
            Paragraph("ReAct Orchestrator loop, AST-Sandboxed TableQA (Pandas), Gmail NLP Translation, Calendar Sync", table_cell_style),
            Paragraph("Min 8:00 - 12:00", table_cell_style),
        ],
        [
            Paragraph("<b>Harshit</b>", table_cell_style),
            Paragraph("Database, Security, UI/UX & QA Lead", table_cell_style),
            Paragraph("Supabase pgvector, Row-Level Security, Fernet AES-128 Encryption, 92/92 PyTest suite, Driving Live Demo", table_cell_style),
            Paragraph("Min 12:00 - 15:00", table_cell_style),
        ],
        [
            Paragraph("<b>All 4 Members</b>", table_cell_style),
            Paragraph("Live System Demonstration", table_cell_style),
            Paragraph("Harshit drives the mouse/screen while Jai, Krish, Khushi, and Harshit explain their respective features live.", table_cell_style),
            Paragraph("Min 15:00 - 18:00", table_cell_style),
        ],
    ]
    t_roles = Table(roles_summary, colWidths=[70, 130, 240, 90])
    t_roles.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_CARD]),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ])
    )
    story.append(t_roles)
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=6))

    # =========================================================================
    # SECTION 3: JAI'S ROLE & VIVA DEFENSE
    # =========================================================================
    story.append(Paragraph("3. Jai — System Architect & Ingestion Pipeline Lead", h1_style))

    story.append(Table([
        [Paragraph("<b>Jai's Role in Plain English:</b><br/>"
                   "\"I handle how information enters our app and how it gets transformed into study material. "
                   "Whether a student gives us a 50-page PDF, a slide deck, an MP4 video, or a YouTube lecture, "
                   "my pipeline extracts the text cleanly and turns it into summaries, flashcards, quizzes, and a chronological video timeline.\"", callout_style)]
    ], colWidths=[530], style=[
        ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(Spacer(1, 4))

    story.append(Paragraph("<b>Jai's Presentation Script (What to say during your 4 minutes):</b>", h2_style))
    story.append(Paragraph("1. <b>Problem:</b> 'Students waste hours scrubbing through 1-hour lecture videos and reading dense 40-page PDFs just to find exam-relevant points.'", bullet_style))
    story.append(Paragraph("2. <b>Architecture:</b> 'We designed AgentDesk with a modular ingestion engine in <code>agentdesk/ingest/</code> that supports PDFs via <code>PyMuPDF</code>, slides via <code>python-pptx</code>, and video/audio via <code>ffmpeg</code> and OpenAI's <code>Whisper Large-v3</code>.'", bullet_style))
    story.append(Paragraph("3. <b>Academic Study Engine:</b> 'Once ingested, my pipeline automatically generates an Executive One-Liner, detailed study notes, interactive topic-wise flashcards, 4-option multiple-choice quizzes with explanations, and an academic glossary.'", bullet_style))
    story.append(Paragraph("4. <b>10% Milestone Progression:</b> 'Our novelty for video lectures is the 10% chronological milestone progression. Instead of a flat summary, our algorithm calculates timestamps at 0%, 10%, 20%...90% duration and pairs each milestone with the exact spoken sentence from Whisper.'", bullet_style))

    story.append(Paragraph("<b>Jai's Cross-Question Defense (Questions Evaluators Will Ask You):</b>", h2_style))
    story.append(Paragraph("<b>Q1: Why did you use Whisper Large-v3 instead of smaller models or Google Speech API?</b><br/>"
                           "<i>Your Answer:</i> 'Classroom lectures often have echo, background noise, and varying professor accents. Whisper Large-v3 has the lowest Word Error Rate (WER) across noisy academic environments, and running it with 16kHz mono audio gives exact word-level timestamps.'", bullet_style))
    story.append(Paragraph("<b>Q2: Why do you delete raw video files after transcription?</b><br/>"
                           "<i>Your Answer:</i> 'Video files are 500MB to 2GB each. Storing them would quickly exhaust server disk quotas. Since our knowledge engine only needs the semantic text, timestamps, and embeddings, we store 100% of the intellectual value in Supabase while eliminating 99% of storage overhead.'", bullet_style))
    story.append(Paragraph("<b>Q3: How do you extract text from complex multi-column PDFs?</b><br/>"
                           "<i>Your Answer:</i> 'We use PyMuPDF (fitz) with bounding-box extraction. It respects column flow and line spacing so text from two side-by-side columns does not get merged into a jumbled sentence.'", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=6))

    # =========================================================================
    # SECTION 4: KRISH'S ROLE & VIVA DEFENSE
    # =========================================================================
    story.append(Paragraph("4. Krish — AI Models & Hybrid RAG Specialist", h1_style))

    story.append(Table([
        [Paragraph("<b>Krish's Role in Plain English:</b><br/>"
                   "\"I built the brain and search engine of the system. I cut documents into smart chunks, turn them into mathematical vectors, "
                   "and search them so the AI answers student questions with exact page citations without hallucinating. "
                   "I also chose the fastest AI models and built an offline fallback so our app never crashes even if the internet drops.\"", callout_style)]
    ], colWidths=[530], style=[
        ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(Spacer(1, 4))

    story.append(Paragraph("<b>Krish's Presentation Script (What to say during your 4 minutes):</b>", h2_style))
    story.append(Paragraph("1. <b>Adaptive Chunking:</b> 'We split documents into 600-token chunks with an 80-token overlap. The overlap ensures that critical sentences at chunk boundaries are never cut in half.'", bullet_style))
    story.append(Paragraph("2. <b>Embeddings (BAAI/bge-m3):</b> 'We chose BGE-M3 because it creates 1024-dimensional vectors with an 8,192-token context window. Traditional models like MiniLM truncate at 256 tokens, which destroys context in long academic paragraphs.'", bullet_style))
    story.append(Paragraph("3. <b>Hybrid Retrieval:</b> 'Standard RAG only uses vector search, which often misses exact technical terms or formulas like 'ECE402' or 'Theorem 3.1'. We combined dense cosine similarity with BM25 keyword matching for maximum precision.'", bullet_style))
    story.append(Paragraph("4. <b>Model Selection (Groq LPU):</b> 'We chose Groq's LPU engine running Qwen 2.5 / LLaMA 3.3. It generates responses at 450–650 tokens per second with zero cold starts, generating complete study guides in under 3 seconds.'", bullet_style))
    story.append(Paragraph("5. <b>Offline Extractive Fallback:</b> 'If internet or API limits fail, our system automatically falls back to our local Extractive NLP engine, using TF-IDF frequency scoring to generate notes, flashcards, and quizzes offline in 50ms.'", bullet_style))

    story.append(Paragraph("<b>Krish's Cross-Question Defense (Questions Evaluators Will Ask You):</b>", h2_style))
    story.append(Paragraph("<b>Q1: What is the difference between Dense Retrieval and Hybrid Retrieval?</b><br/>"
                           "<i>Your Answer:</i> 'Dense retrieval searches by semantic meaning (e.g., 'automobile' matches 'car'). BM25 searches by exact keyword frequency. Dense search is great for concepts, but fails on exact codes, acronyms, or formulas. Hybrid search combines both scores so you get semantic understanding without losing exact keyword precision.'", bullet_style))
    story.append(Paragraph("<b>Q2: Why did you choose Groq instead of Hugging Face Inference API?</b><br/>"
                           "<i>Your Answer:</i> 'Hugging Face serverless models have 30–120 second cold starts, 15–35 tokens/sec throughput, and return HTTP 402/503 errors on 70B models. Groq LPUs deliver 500+ tokens/sec with zero cold starts, enabling multi-chunk map-reduce in parallel.'", bullet_style))
    story.append(Paragraph("<b>Q3: How can you generate a quiz without an AI model during an API outage?</b><br/>"
                           "<i>Your Answer:</i> 'Our extractive fallback scores all sentences by keyword frequency, extracts core definition sentences, and formats them into pedagogical question templates. The correct answer is the source sentence, and distractors are mined from other high-scoring sections of the text.'", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=6))

    # =========================================================================
    # SECTION 5: KHUSHI'S ROLE & VIVA DEFENSE
    # =========================================================================
    story.append(Paragraph("5. Khushi — Agentic Intelligence & Automation Lead", h1_style))

    story.append(Table([
        [Paragraph("<b>Khushi's Role in Plain English:</b><br/>"
                   "\"I turned our project from a simple search bar into an active AI Agent. "
                   "My system has a reasoning loop where the AI decides what tools to call, safely executes Python code to analyze Excel sheets, "
                   "searches Gmail in plain English, and automatically extracts assignment deadlines for Google Calendar.\"", callout_style)]
    ], colWidths=[530], style=[
        ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(Spacer(1, 4))

    story.append(Paragraph("<b>Khushi's Presentation Script (What to say during your 4 minutes):</b>", h2_style))
    story.append(Paragraph("1. <b>Agentic Orchestration:</b> 'Standard RAG only retrieves text. AgentDesk implements an autonomous ReAct reasoning loop in <code>agentdesk/agent/orchestrator.py</code> that can call up to 5 rounds of tools dynamically.'", bullet_style))
    story.append(Paragraph("2. <b>Tool Registry:</b> 'The LLM has access to 4 registered tools: <code>search_documents</code> (RAG), <code>query_spreadsheet</code> (Python TableQA), <code>search_inbox</code> (Gmail), and <code>sync_calendar</code> (Google Calendar).' ", bullet_style))
    story.append(Paragraph("3. <b>AST-Sandboxed Spreadsheet Analyst:</b> 'When a user asks a question about an Excel sheet, the agent writes Python/pandas code. Crucially, before running it, our Abstract Syntax Tree (AST) validator checks the code tree and blocks dangerous calls like <code>os</code>, <code>sys</code>, <code>subprocess</code>, or file deletion.'", bullet_style))
    story.append(Paragraph("4. <b>Inbox Agent & Calendar Sync:</b> 'Students can search their email in plain English (e.g., 'mails from professor about quiz'). Our translator converts this to RFC 822 Gmail queries with read-only OAuth, extracts deadlines, and lets the student sync them to Google Calendar with one click.'", bullet_style))

    story.append(Paragraph("<b>Khushi's Cross-Question Defense (Questions Evaluators Will Ask You):</b>", h2_style))
    story.append(Paragraph("<b>Q1: What exactly makes your RAG 'Agentic'?</b><br/>"
                           "<i>Your Answer:</i> 'In standard RAG, the retrieval step is hardcoded. In Agentic RAG, retrieval is treated as one tool inside a multi-turn reasoning loop. The agent inspects user intent, decides whether it needs documents, email, or a spreadsheet, and can chain multiple tools across multi-step queries.'", bullet_style))
    story.append(Paragraph("<b>Q2: How do you prevent users or the LLM from executing malicious Python code?</b><br/>"
                           "<i>Your Answer:</i> 'We built compile-time AST inspection using Python's <code>ast</code> module. It parses the code syntax tree before execution. If it detects imports like <code>subprocess</code>, <code>socket</code>, or builtins like <code>eval</code>, <code>exec</code>, or <code>open</code>, it raises a security violation and aborts.'", bullet_style))
    story.append(Paragraph("<b>Q3: Why do you require Human-in-the-Loop confirmation before syncing to Google Calendar?</b><br/>"
                           "<i>Your Answer:</i> 'Autonomous agents should not make irreversible external changes without user consent. We keep extracted deadlines in 'Pending Confirmation' status so the student verifies the date before an event is created in their calendar.'", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=6))

    # =========================================================================
    # SECTION 6: HARSHIT'S ROLE & VIVA DEFENSE
    # =========================================================================
    story.append(Paragraph("6. Harshit — Database, Security, UI/UX & QA Lead", h1_style))

    story.append(Table([
        [Paragraph("<b>Harshit's Role in Plain English:</b><br/>"
                   "\"I built the secure foundation that the entire application runs on. I architected our Supabase database, "
                   "ensured strict user privacy so no student can ever view another student's files, styled our custom Streamlit interface, "
                   "and built our automated test suite of 92 passing tests that proves our software is reliable and bug-free.\"", callout_style)]
    ], colWidths=[530], style=[
        ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(Spacer(1, 4))

    story.append(Paragraph("<b>Harshit's Presentation Script (What to say during your 3 minutes):</b>", h2_style))
    story.append(Paragraph("1. <b>Database Architecture (Supabase pgvector):</b> 'We chose Supabase PostgreSQL with the <code>pgvector</code> extension. Storing both vector embeddings and relational metadata in one database solves the 'Two-Database Problem' and supports SQL joins with ACID transactions.'", bullet_style))
    story.append(Paragraph("2. <b>Database-Level Security (RLS):</b> 'We enforce Row-Level Security (RLS) directly inside PostgreSQL (<code>auth.uid() = user_id</code>). This guarantees that user isolation is enforced by the database engine itself, not just application code.'", bullet_style))
    story.append(Paragraph("3. <b>Token Encryption:</b> 'Sensitive Google OAuth refresh tokens and API keys are encrypted at rest using <b>Fernet AES-128 encryption</b> before being written to the database.'", bullet_style))
    story.append(Paragraph("4. <b>Test Engineering (92/92 Passing):</b> 'To ensure software stability, we built an automated test suite of <b>92 PyTest unit and integration tests</b> covering ingestion, security, RAG, and agent tools with a 100% pass rate.'", bullet_style))
    story.append(Paragraph("5. <b>UI/UX Design System:</b> 'We customized Streamlit with a clean editorial theme (Warm Cream <code>#FAF7F2</code> and Terracotta <code>#C2410C</code>) and Material Symbols Rounded icons for a professional desktop experience.'", bullet_style))

    story.append(Paragraph("<b>Harshit's Cross-Question Defense (Questions Evaluators Will Ask You):</b>", h2_style))
    story.append(Paragraph("<b>Q1: Why use Supabase pgvector instead of a dedicated vector database like Pinecone?</b><br/>"
                           "<i>Your Answer:</i> 'Pinecone requires managing two separate databases—vectors in Pinecone and metadata in MongoDB. If a vector is deleted in Pinecone but fails in MongoDB, data gets corrupt. Supabase gives us atomic transactions, foreign keys, and <code>ON DELETE CASCADE</code>, wiping chunks and embeddings in one step.'", bullet_style))
    story.append(Paragraph("<b>Q2: How does Row-Level Security (RLS) protect student data?</b><br/>"
                           "<i>Your Answer:</i> 'In typical apps, data isolation is checked in Python code using <code>WHERE user_id = ...</code>. If a developer makes a bug, data leaks. With RLS, the PostgreSQL engine itself blocks unauthorized queries at the database kernel level based on the authenticated user JWT.'", bullet_style))
    story.append(Paragraph("<b>Q3: What did your 92 test cases cover?</b><br/>"
                           "<i>Your Answer:</i> 'Our test suite covers 8 phases: configuration validation, corrupted file handling, token encryption/decryption roundtrips, AST sandbox injection blocking, hybrid search scoring, and API error fallback recovery.'", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=6))

    # =========================================================================
    # SECTION 7: STEP-BY-STEP LIVE DEMO PROTOCOL
    # =========================================================================
    story.append(KeepTogether([
        Paragraph("7. Step-by-Step Live Demo Protocol (3 Minutes)", h1_style),
        Paragraph(
            "<b>Golden Rule for Demo:</b> Harshit operates the mouse and keyboard on the projector screen, while each team member speaks when their feature is demonstrated:",
            body_style,
        ),
        Paragraph("• <b>Step 1 (Jai speaks):</b> Open <b>Study Workspace</b>. Ingest a sample PDF / YouTube link. Show how fast the 1-liner overview, detailed notes, topic-wise flashcards, quiz, and 10% milestone timeline appear on screen.", bullet_style),
        Paragraph("• <b>Step 2 (Krish speaks):</b> Type a conceptual question in the document chat. Point out the <b>clickable citation bracket</b> (e.g. <code>[Lecture_01.pdf · Page 4]</code>) proving evidence verification without hallucinations.", bullet_style),
        Paragraph("• <b>Step 3 (Khushi speaks):</b> Switch to the Spreadsheet tab and ask a plain-English question (e.g. <i>'What is the highest score by region?'</i>). Show the generated Pandas code and chart. Then open Inbox Agent to show prioritized email digests.", bullet_style),
        Paragraph("• <b>Step 4 (Harshit speaks):</b> Open <b>Library</b> to show saved study bundles and export to Word (.docx) or PDF. Conclude by showing the terminal window running <code>python -m pytest agentdesk/tests/ -q</code> showing <b>92 passed</b>.", bullet_style),
        Spacer(1, 8),
        Paragraph("8. Emergency Survival Guide for Difficult Committee Questions", h1_style),
        Paragraph("• <b>If asked something nobody knows:</b> Say: <i>'That is an excellent research question, Sir/Ma'am. In our current architecture we prioritized sub-3-second latency and AST sandboxing, but integrating [their suggestion] is a promising direction for Phase 2 of our roadmap.'</i>", bullet_style),
        Paragraph("• <b>If asked about cost:</b> Say: <i>'AgentDesk was built with zero-cost sustainability in mind: Groq free tier, open-weights Qwen 2.5, Supabase free tier, and an offline extractive NLP fallback that costs $0.00.'</i>", bullet_style),
        Paragraph("• <b>If asked why not LangChain / LlamaIndex:</b> Say: <i>'LangChain introduces heavy abstractions and hidden overhead. We engineered custom, lightweight orchestrators and retrievers directly, giving us complete control over latency, AST security, and error recovery.'</i>", bullet_style),
    ]))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated updated PDF at: {filename}")


if __name__ == "__main__":
    out_pdf = os.path.join(os.getcwd(), "AgentDesk_Team_Roles_and_Presentation_Guide.pdf")
    build_pdf(out_pdf)
