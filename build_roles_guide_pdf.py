"""Script to generate the comprehensive AgentDesk Team Roles & Presentation Guide PDF."""
import os
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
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
                45,
                letter[1] - 30,
                "AgentDesk — DPRC & Mentor Presentation Guide (Team Role Distribution)",
            )
            self.setStrokeColor(colors.HexColor("#EAE2D6"))
            self.setLineWidth(0.5)
            self.line(45, letter[1] - 34, letter[0] - 45, letter[1] - 34)

        # Footer (all pages)
        footer_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(letter[0] - 45, 25, footer_text)
        self.drawString(
            45,
            25,
            "Confidential • Prepared for Academic Project Review & DPRC Evaluation",
        )
        self.setStrokeColor(colors.HexColor("#EAE2D6"))
        self.setLineWidth(0.5)
        self.line(45, 36, letter[0] - 45, 36)
        self.restoreState()


def build_pdf(filename: str):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=45,
        rightMargin=45,
        topMargin=45,
        bottomMargin=45,
    )

    styles = getSampleStyleSheet()

    # Custom Color Palette
    PRIMARY = colors.HexColor("#C2410C")  # Terracotta accent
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
        fontSize=20,
        leading=24,
        textColor=PRIMARY,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=TEXT_DARK,
        spaceAfter=12,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=TEXT_MUTED,
        spaceAfter=12,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=PRIMARY_DARK,
        spaceBefore=12,
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=TEXT_DARK,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.5,
        textColor=TEXT_DARK,
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.5,
        textColor=TEXT_DARK,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=3,
    )
    callout_style = ParagraphStyle(
        "Callout",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=TEXT_DARK,
    )
    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10.5,
        textColor=TEXT_DARK,
    )
    table_hdr_style = ParagraphStyle(
        "TableHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10.5,
        textColor=colors.white,
    )

    story = []

    # =========================================================================
    # HEADER / COVER TITLE
    # =========================================================================
    story.append(Paragraph("AgentDesk — DPRC & Mentor Presentation Guide", title_style))
    story.append(
        Paragraph(
            "Complete 4-Member Role Division, Plain-English Explanations, Presentation Scripts & Viva Defense",
            subtitle_style,
        )
    )
    story.append(
        Paragraph(
            "<b>Project:</b> AgentDesk (Agentic RAG Study Assistant & Productivity Desk) &nbsp;|&nbsp; "
            "<b>Team Size:</b> 4 Members &nbsp;|&nbsp; "
            "<b>Format:</b> DPRC Review / Mentor Presentation",
            meta_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceAfter=10))

    # =========================================================================
    # SECTION 1: DPRC PRESENTATION STRATEGY
    # =========================================================================
    story.append(Paragraph("1. Core Rule for DPRC: Equal Technical Depth", h1_style))
    story.append(
        Paragraph(
            "The Departmental Project Review Committee (DPRC) evaluates both <b>team cohesion</b> and <b>individual competency</b>. "
            "A frequent failure pattern in final year and capstone projects is having one student introduce the project, one do the demo, "
            "and two present generic slides. In this guide, <b>every single member owns a distinct, deep technical module</b>:",
            body_style,
        )
    )

    overview_table_data = [
        [
            Paragraph("Member", table_hdr_style),
            Paragraph("Official Role Title", table_hdr_style),
            Paragraph("Core Technical Domain", table_hdr_style),
            Paragraph("Codebase Ownership", table_hdr_style),
        ],
        [
            Paragraph("<b>Member 1</b>", table_cell_style),
            Paragraph("System Architect & Ingestion Lead", table_cell_style),
            Paragraph("Problem Statement, Ingestion (PDF, PPTX, Video/Audio, Whisper), Academic Study Engine", table_cell_style),
            Paragraph("<code>ingest/</code>, <code>library/summarizer.py</code>", table_cell_style),
        ],
        [
            Paragraph("<b>Member 2</b>", table_cell_style),
            Paragraph("AI Models & Hybrid RAG Specialist", table_cell_style),
            Paragraph("Adaptive Chunking, BGE-M3 1024-dim Embeddings, Hybrid BM25+Dense Retrieval, Groq vs HF trade-offs", table_cell_style),
            Paragraph("<code>rag/</code>, <code>core/models.yaml</code>", table_cell_style),
        ],
        [
            Paragraph("<b>Member 3</b>", table_cell_style),
            Paragraph("Agentic Intelligence & Automation Lead", table_cell_style),
            Paragraph("Multi-turn ReAct Orchestrator loop, AST-Sandboxed TableQA (Pandas), Gmail NLP & Calendar Sync", table_cell_style),
            Paragraph("<code>agent/</code>, <code>mail/</code>, <code>calendar_sync/</code>", table_cell_style),
        ],
        [
            Paragraph("<b>Member 4</b>", table_cell_style),
            Paragraph("Database, Security, UI/UX & QA Lead", table_cell_style),
            Paragraph("Supabase pgvector, Row Level Security (RLS), Fernet AES-128 Encryption, 92/92 Tests, Live Demo", table_cell_style),
            Paragraph("<code>data/</code>, <code>core/security.py</code>, <code>tests/</code>", table_cell_style),
        ],
    ]
    t_overview = Table(overview_table_data, colWidths=[65, 120, 195, 140])
    t_overview.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_CARD]),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(t_overview)
    story.append(Spacer(1, 8))

    # Timeline recommendation
    story.append(Paragraph("<b>Recommended 18-Minute Presentation Flow:</b>", h2_style))
    story.append(Paragraph("• <b>[0:00 - 4:00] Member 1:</b> Problem Statement, Architectural Blueprint, Ingestion Pipeline & Study Outputs", bullet_style))
    story.append(Paragraph("• <b>[4:00 - 8:00] Member 2:</b> RAG Mechanics, Chunking, BGE-M3 Embeddings, Hybrid Retrieval & Model Selection Rationale", bullet_style))
    story.append(Paragraph("• <b>[8:00 - 12:00] Member 3:</b> Agentic Loop (ReAct Pattern), AST-Sandboxed Code Execution & Email/Calendar Workflows", bullet_style))
    story.append(Paragraph("• <b>[12:00 - 15:00] Member 4:</b> Supabase Database Architecture, Row-Level Security, 92/92 PyTest Validation & Future Roadmap", bullet_style))
    story.append(Paragraph("• <b>[15:00 - 18:00] Team Live Demo:</b> Member 4 drives the screen while each member speaks when their module appears.", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=8))

    # =========================================================================
    # SECTION 2: MEMBER 1 IN DETAIL
    # =========================================================================
    story.append(Paragraph("2. Member 1: System Architect & Ingestion Pipeline Lead", h1_style))
    
    m1_box = [
        [Paragraph("<b>Role in Plain English:</b><br/>"
                   "\"I am responsible for how raw knowledge enters our application and how it turns into clear study aids. "
                   "Whether a student gives us a 50-page PDF, a PowerPoint deck, a 1-hour YouTube lecture, or an MP4 video, "
                   "my pipeline extracts the content cleanly and synthesizes it into notes, flashcards, quizzes, and a chronological milestone timeline.\"", callout_style)]
    ]
    t_m1 = Table(m1_box, colWidths=[520])
    t_m1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_m1)
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>Technical Components You Own & Explain:</b>", h2_style))
    story.append(Paragraph("• <b>Multi-Modal Extraction (<code>agentdesk/ingest/</code>):</b> Explain how you use <code>PyMuPDF</code> for PDFs (preserving reading order, captions, page numbers), <code>python-pptx</code> for PowerPoint (titles, body bullets, presenter notes), and <code>pandas</code> for tabular files.", bullet_style))
    story.append(Paragraph("• <b>Audio/Video Processing:</b> Explain how <code>yt-dlp</code> downloads audio streams and <code>ffmpeg</code> converts any audio/video into 16kHz mono audio before feeding it to <code>Whisper Large-v3</code> for word- and segment-level timestamps.", bullet_style))
    story.append(Paragraph("• <b>10% Milestone Progression:</b> Explain your unique chronological timeline. Instead of one flat summary, your system calculates timestamps at 0%, 10%, 20%, ... 90% of the video/audio duration and matches the exact Whisper segment spoken by the professor.", bullet_style))
    story.append(Paragraph("• <b>Academic Study Engine (<code>agentdesk/library/summarizer.py</code>):</b> Map-reduce generation of 1-liner thesis, study guide, 4-option multiple-choice quizzes, topic-wised flashcards, and an exhaustive glossary.", bullet_style))

    story.append(Paragraph("<b>Expected DPRC Cross-Questions & Your Exact Answers:</b>", h2_style))
    story.append(Paragraph("<b>Q: Why do you delete raw video files after transcription?</b><br/>"
                           "<i>Answer:</i> Video files are 500MB to 2GB. Storing them quickly exhausts server quotas. Since our knowledge engine only needs the semantic text, timestamps, and embeddings, we retain 100% of the intellectual value in Supabase while reducing storage overhead by 99%.", bullet_style))
    story.append(Paragraph("<b>Q: How do you handle poor audio quality or accents in lectures?</b><br/>"
                           "<i>Answer:</i> We selected OpenAI's Whisper Large-v3 because of its low Word Error Rate (WER) across noisy classroom recordings and accents, combined with ffmpeg preprocessing to 16kHz mono audio.", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=8))

    # =========================================================================
    # SECTION 3: MEMBER 2 IN DETAIL
    # =========================================================================
    story.append(KeepTogether([
        Paragraph("3. Member 2: AI Models & Hybrid RAG Specialist", h1_style),
        Table([
            [Paragraph("<b>Role in Plain English:</b><br/>"
                       "\"I am responsible for the brain and memory of the system. I cut documents into logical chunks, convert them into mathematical "
                       "vectors, search through them when a user asks a question, and ensure our AI answers with clickable citations without making things up (hallucinations). "
                       "I also chose and benchmarked the exact AI models we use to make responses lightning fast.\"", callout_style)]
        ], colWidths=[520], style=[
            ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
        Spacer(1, 6),
    ]))

    story.append(Paragraph("<b>Technical Components You Own & Explain:</b>", h2_style))
    story.append(Paragraph("• <b>Adaptive Chunking (<code>agentdesk/ingest/chunking.py</code>):</b> Documents are split into 600-token chunks with 80-token overlaps so that critical sentences at chunk boundaries are never truncated or lost.", bullet_style))
    story.append(Paragraph("• <b>Embeddings (<code>BAAI/bge-m3</code>):</b> Explain why you chose BGE-M3: 1024-dimensional vectors with an 8,192-token context length (unlike MiniLM which truncates at 256 tokens) and native multilingual support across 100+ languages.", bullet_style))
    story.append(Paragraph("• <b>Hybrid Retrieval Engine (<code>agentdesk/rag/retriever.py</code>):</b> Explain why pure vector search is not enough. You combined <b>dense cosine similarity</b> (for conceptual matching) with <b>BM25 keyword search</b> (for exact acronyms, names, and formulas) to prevent semantic drift.", bullet_style))
    story.append(Paragraph("• <b>Model Selection Benchmarking:</b>"
                           "<br/>&nbsp;&nbsp;- <i>Why Groq over Hugging Face:</i> 450–650 tokens/sec vs 15–35 tokens/sec; zero cold starts; avoids HF HTTP 402/503 rate limits."
                           "<br/>&nbsp;&nbsp;- <i>Why Qwen 2.5 / LLaMA 3.3 over OpenAI:</i> Open-weights, zero vendor lock-in, data privacy, and superior STEM benchmarks (MMLU, MATH)."
                           "<br/>&nbsp;&nbsp;- <i>Extractive Local Fallback:</i> A frequency-weighted extractive NLP fallback if internet or cloud APIs disconnect.", bullet_style))

    story.append(Paragraph("<b>Expected DPRC Cross-Questions & Your Exact Answers:</b>", h2_style))
    story.append(Paragraph("<b>Q: What is the benefit of Hybrid RAG over standard dense RAG?</b><br/>"
                           "<i>Answer:</i> Dense vector embeddings understand semantics (e.g., 'car' matches 'automobile'), but they often fail on exact technical codes, formulas, or acronyms like 'ECE402' or 'Theorem 4.1'. BM25 captures exact lexical tokens, while dense search captures conceptual meaning. Combining them yields significantly higher recall and precision.", bullet_style))
    story.append(Paragraph("<b>Q: What happens if Groq API goes down?</b><br/>"
                           "<i>Answer:</i> Our architecture has a multi-tier fallback: Groq LPU (Primary) ➔ Hugging Face Serverless (Secondary) ➔ Extractive NLP Engine (Local). The user is never stranded with an error screen.", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=8))

    # =========================================================================
    # SECTION 4: MEMBER 3 IN DETAIL
    # =========================================================================
    story.append(KeepTogether([
        Paragraph("4. Member 3: Agentic Intelligence & Automation Lead", h1_style),
        Table([
            [Paragraph("<b>Role in Plain English:</b><br/>"
                       "\"I transformed our project from a simple Q&A search bar into an active AI Agent. "
                       "My system has a reasoning loop where the AI can decide which tools to call, analyze complex Excel spreadsheets "
                       "by writing and safely running Python code, search student Gmail in plain English, and automatically extract deadlines for Google Calendar.\"", callout_style)]
        ], colWidths=[520], style=[
            ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
        Spacer(1, 6),
    ]))

    story.append(Paragraph("<b>Technical Components You Own & Explain:</b>", h2_style))
    story.append(Paragraph("• <b>The Agentic Orchestrator (<code>agentdesk/agent/orchestrator.py</code>):</b> Explain the ReAct reasoning pattern (Thought ➔ Action ➔ Observation). The agent has up to 5 reasoning rounds to query tools and evaluate intermediate results before speaking to the user.", bullet_style))
    story.append(Paragraph("• <b>Sandboxed Spreadsheet Analyst (<code>agentdesk/agent/table_qa.py</code>):</b> When a student uploads a CSV or Excel sheet, the LLM writes Python/pandas code. <b>Crucial:</b> Explain that you inspect the code tree with Python's <code>ast</code> (Abstract Syntax Tree) module to block malicious code (blocking <code>os</code>, <code>sys</code>, <code>subprocess</code>, <code>eval</code>, <code>open</code>) before running it in a safe runtime.", bullet_style))
    story.append(Paragraph("• <b>Inbox Agent (<code>agentdesk/mail/</code>):</b> Explain natural-language query translation. The user types <i>'mails from professor about assignment in last 5 days'</i> and your engine translates it to RFC 822 Gmail syntax (<code>from:professor assignment newer_than:5d</code>) with <code>gmail.readonly</code> OAuth.", bullet_style))
    story.append(Paragraph("• <b>Human-in-the-Loop Deadlines (<code>agentdesk/calendar_sync/</code>):</b> Detected dates stay in 'Pending Confirmation'. Events are pushed to Google Calendar API v3 only when the user explicitly clicks Confirm, storing the event ID for two-way undo.", bullet_style))

    story.append(Paragraph("<b>Expected DPRC Cross-Questions & Your Exact Answers:</b>", h2_style))
    story.append(Paragraph("<b>Q: What makes this 'Agentic' instead of standard RAG?</b><br/>"
                           "<i>Answer:</i> Standard RAG is a rigid one-way pipe: Query ➔ Vector Search ➔ Output. Our Agentic RAG treats vector retrieval as just one tool in a multi-tool registry. It can autonomously decide to query documents, run pandas code on a spreadsheet, or check an email inbox across multi-step reasoning rounds.", bullet_style))
    story.append(Paragraph("<b>Q: How do you protect against Remote Code Execution (RCE) in your spreadsheet tool?</b><br/>"
                           "<i>Answer:</i> We use Python's <code>ast</code> parser to inspect syntax nodes before execution. If the abstract syntax tree contains calls to built-ins like <code>exec</code>, <code>eval</code>, or imports like <code>subprocess</code> or <code>socket</code>, execution is aborted with a security violation error.", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=8))

    # =========================================================================
    # SECTION 5: MEMBER 4 IN DETAIL
    # =========================================================================
    story.append(KeepTogether([
        Paragraph("5. Member 4: Database, Security, UI/UX & QA Lead", h1_style),
        Table([
            [Paragraph("<b>Role in Plain English:</b><br/>"
                       "\"I built the secure foundation that everything runs on. I architected our Supabase PostgreSQL and pgvector database, "
                       "ensured total data privacy using Row-Level Security and encryption, engineered our custom Streamlit interface, "
                       "and built the automated test suite of 92 passing unit tests that proves our software is stable and bug-free.\"", callout_style)]
        ], colWidths=[520], style=[
            ("BACKGROUND", (0, 0), (-1, -1), HIGHLIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 1, PRIMARY),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
        Spacer(1, 6),
    ]))

    story.append(Paragraph("<b>Technical Components You Own & Explain:</b>", h2_style))
    story.append(Paragraph("• <b>Database Architecture (Supabase):</b> Explain why you used Supabase PostgreSQL with <code>pgvector</code> instead of Pinecone + MongoDB. It provides vectors and relational tables in one database, native foreign keys, and <code>ON DELETE CASCADE</code> which prevents 'ghost/orphan vectors' when a file is deleted.", bullet_style))
    story.append(Paragraph("• <b>Database-Level Privacy (Row Level Security - RLS):</b> Emphasize that user isolation is enforced directly by PostgreSQL policies (<code>auth.uid() = user_id</code>), not just by application code. Even if code has a bug, the database rejects unauthorized reads.", bullet_style))
    story.append(Paragraph("• <b>Token Encryption:</b> Sensitive OAuth tokens and user API keys are encrypted at rest using <b>Fernet AES-128 encryption</b> (<code>agentdesk/core/security.py</code>) before insertion into database tables.", bullet_style))
    story.append(Paragraph("• <b>Quality Assurance & Test Suite:</b> Point to the automated test suite in <code>agentdesk/tests/</code>. You wrote <b>92 unit and integration tests</b> covering ingestion, chunking, security, RAG, and agent tools with a 100% pass rate.", bullet_style))
    story.append(Paragraph("• <b>UI/UX Design System & Driving the Live Demo:</b> Explain the warm cream (<code>#FAF7F2</code>) and terracotta (<code>#C2410C</code>) editorial theme and Material Symbols Rounded icons. You lead the live demonstration during the review.", bullet_style))

    story.append(Paragraph("<b>Expected DPRC Cross-Questions & Your Exact Answers:</b>", h2_style))
    story.append(Paragraph("<b>Q: Why not use a dedicated vector database like Pinecone?</b><br/>"
                           "<i>Answer:</i> Dedicated vector databases create the 'Two-Database Problem'—you must synchronize metadata in MongoDB and vectors in Pinecone across multiple network hops. With Supabase pgvector, we perform vector similarity and relational metadata joins in a single SQL query, backed by ACID compliance and zero vendor lock-in.", bullet_style))
    story.append(Paragraph("<b>Q: What does your automated test suite cover?</b><br/>"
                           "<i>Answer:</i> Our 92 tests cover parsing edge cases (empty PDFs, corrupt audio), AST sandbox injection blocking, token encryption roundtrips, hybrid search scoring, and API error fallbacks.", bullet_style))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=8))

    # =========================================================================
    # SECTION 6: LIVE DEMO PROTOCOL & CHEATSHEET
    # =========================================================================
    story.append(KeepTogether([
        Paragraph("6. Step-by-Step Live Demo Protocol (3 Minutes)", h1_style),
        Paragraph(
            "During the demo, <b>Member 4 operates the mouse/screen</b>, but <b>all 4 members speak</b> as their respective features appear on screen:",
            body_style,
        ),
        Paragraph("<b>Step 1 (Member 1 speaks):</b> Navigate to Study Workspace. Upload a sample lecture PDF or YouTube link. Show how fast the 1-liner, detailed notes, flashcards, quiz, and 10% interval milestones generate.", bullet_style),
        Paragraph("<b>Step 2 (Member 2 speaks):</b> Type a conceptual question in the chat bar. Highlight the response and point out the <b>clickable citation bracket</b> (e.g. <code>[Lecture_01.pdf · Page 4]</code>) proving evidence verification without hallucinations.", bullet_style),
        Paragraph("<b>Step 3 (Member 3 speaks):</b> Switch to the Spreadsheet tab or Inbox Agent. Ask a plain-English question (e.g., <i>'Show top 3 highest scores'</i>) and show the generated Pandas code and chart. Then open Inbox Agent to show prioritized email digests.", bullet_style),
        Paragraph("<b>Step 4 (Member 4 speaks):</b> Open the Library to show saved study sets and export to Word (.docx) or PDF. Conclude by showing the terminal output with <b>92 passing tests</b> proving system stability.", bullet_style),
        Spacer(1, 10),
        Paragraph("<b>Quick Summary Cheatsheet for Review Day:</b>", h2_style),
    ]))

    summary_data = [
        [
            Paragraph("Member", table_hdr_style),
            Paragraph("One-Line Punchline for Presentation", table_hdr_style),
            Paragraph("Primary Tech Stack", table_hdr_style),
        ],
        [
            Paragraph("<b>Member 1</b>", table_cell_style),
            Paragraph("\"I built the multi-modal ingestion engine that extracts lectures, PDFs, and videos into structured study aids.\"", table_cell_style),
            Paragraph("PyMuPDF, python-pptx, yt-dlp, ffmpeg, Whisper Large-v3", table_cell_style),
        ],
        [
            Paragraph("<b>Member 2</b>", table_cell_style),
            Paragraph("\"I engineered the Hybrid RAG engine with BGE-M3 and Groq LPU inference for sub-3-second cited answers.\"", table_cell_style),
            Paragraph("BAAI/bge-m3, BM25, Groq (Qwen 2.5/Llama 3.3), Hugging Face", table_cell_style),
        ],
        [
            Paragraph("<b>Member 3</b>", table_cell_style),
            Paragraph("\"I designed the Agentic loop with AST-sandboxed code execution and automated email/calendar sync.\"", table_cell_style),
            Paragraph("ReAct Orchestrator, Python AST Sandbox, Gmail OAuth, Google Calendar v3", table_cell_style),
        ],
        [
            Paragraph("<b>Member 4</b>", table_cell_style),
            Paragraph("\"I architected the Supabase pgvector database, Row-Level Security, token encryption, and 92/92 test suite.\"", table_cell_style),
            Paragraph("Supabase pgvector, PostgreSQL RLS, Fernet AES-128, PyTest, Streamlit", table_cell_style),
        ],
    ]
    t_summary = Table(summary_data, colWidths=[70, 260, 190])
    t_summary.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_CARD]),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(t_summary)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF at: {filename}")


if __name__ == "__main__":
    out_pdf = os.path.join(os.getcwd(), "AgentDesk_Team_Roles_and_Presentation_Guide.pdf")
    build_pdf(out_pdf)
