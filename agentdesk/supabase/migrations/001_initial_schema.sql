-- =============================================================================
-- Migration 001: Initial AgentDesk Schema with pgvector and RLS
-- =============================================================================

-- 1. Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 2. Files table
CREATE TABLE IF NOT EXISTS files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size BIGINT NOT NULL DEFAULT 0,
    storage_path TEXT,
    status TEXT NOT NULL DEFAULT 'uploaded', -- uploaded, processing, ready, error
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Document / Audio Chunks table with 1024-dimension vector embeddings
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    file_id UUID NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(1024),
    metadata JSONB DEFAULT '{}'::jsonb, -- e.g. {"page": 1, "timestamp": "02:15", "source_type": "pdf"}
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. Library items table (persists even if raw file is deleted)
CREATE TABLE IF NOT EXISTS library_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    source_type TEXT NOT NULL, -- video, audio, youtube, pdf, pptx, sheet
    source_url TEXT,
    file_id UUID REFERENCES files(id) ON DELETE SET NULL,
    duration TEXT,
    page_count INT,
    language TEXT DEFAULT 'English',
    favorite BOOLEAN NOT NULL DEFAULT false,
    folder_id UUID,
    status TEXT NOT NULL DEFAULT 'ready',
    original_file_deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 5. Summaries table
CREATE TABLE IF NOT EXISTS summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id UUID NOT NULL REFERENCES library_items(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    kind TEXT NOT NULL, -- short, detailed, key_points, glossary, flashcards, quiz, timeline
    content TEXT NOT NULL,
    model_used TEXT,
    length_setting TEXT DEFAULT 'medium',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 6. Folders and Tags
CREATE TABLE IF NOT EXISTS folders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS item_tags (
    item_id UUID NOT NULL REFERENCES library_items(id) ON DELETE CASCADE,
    tag_id UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    PRIMARY KEY (item_id, tag_id)
);

-- 7. Deadlines table
CREATE TABLE IF NOT EXISTS deadlines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    type TEXT DEFAULT 'assignment', -- assignment, exam, notice, meeting, bill
    due_datetime TIMESTAMPTZ NOT NULL,
    timezone TEXT DEFAULT 'UTC',
    priority TEXT DEFAULT 'medium', -- high, medium, low
    source_mail_id TEXT,
    source_snippet TEXT,
    confidence FLOAT DEFAULT 1.0,
    status TEXT NOT NULL DEFAULT 'pending', -- pending, confirmed, dismissed
    calendar_event_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 8. Connected Mail Accounts table
CREATE TABLE IF NOT EXISTS accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    provider TEXT NOT NULL, -- gmail, outlook
    email TEXT NOT NULL,
    encrypted_refresh_token TEXT NOT NULL,
    scopes TEXT[] DEFAULT ARRAY[]::TEXT[],
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 9. Background Jobs table
CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending', -- pending, processing, completed, failed
    progress INT NOT NULL DEFAULT 0,
    error_message TEXT,
    payload JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =============================================================================
-- INDEXES
-- =============================================================================
CREATE INDEX IF NOT EXISTS chunks_user_id_idx ON chunks(user_id);
CREATE INDEX IF NOT EXISTS chunks_file_id_idx ON chunks(file_id);
CREATE INDEX IF NOT EXISTS files_user_id_idx ON files(user_id);
CREATE INDEX IF NOT EXISTS library_user_id_idx ON library_items(user_id);
CREATE INDEX IF NOT EXISTS summaries_item_id_idx ON summaries(item_id);
CREATE INDEX IF NOT EXISTS deadlines_user_id_idx ON deadlines(user_id);

-- HNSW Vector Index for fast cosine similarity search
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw_idx 
ON chunks USING hnsw (embedding vector_cosine_ops);

-- =============================================================================
-- SIMILARITY SEARCH RPC FUNCTION (Strictly filters by user_id)
-- =============================================================================
CREATE OR REPLACE FUNCTION match_chunks (
    query_embedding vector(1024),
    match_count int DEFAULT 5,
    filter_user_id uuid DEFAULT NULL,
    filter_file_ids uuid[] DEFAULT NULL
)
RETURNS TABLE (
    id uuid,
    file_id uuid,
    user_id uuid,
    chunk_index int,
    content text,
    metadata jsonb,
    similarity float
)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY
    SELECT
        c.id,
        c.file_id,
        c.user_id,
        c.chunk_index,
        c.content,
        c.metadata,
        (1 - (c.embedding <=> query_embedding))::float AS similarity
    FROM chunks c
    WHERE c.user_id = filter_user_id
      AND (filter_file_ids IS NULL OR c.file_id = ANY(filter_file_ids))
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- =============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES ON EVERY TABLE
-- =============================================================================
ALTER TABLE files ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE summaries ENABLE ROW LEVEL SECURITY;
ALTER TABLE folders ENABLE ROW LEVEL SECURITY;
ALTER TABLE tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE item_tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE deadlines ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;

-- Files policies
CREATE POLICY "files_user_isolation" ON files FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Chunks policies
CREATE POLICY "chunks_user_isolation" ON chunks FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Library items policies
CREATE POLICY "library_user_isolation" ON library_items FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Summaries policies
CREATE POLICY "summaries_user_isolation" ON summaries FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Folders policies
CREATE POLICY "folders_user_isolation" ON folders FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Tags policies
CREATE POLICY "tags_user_isolation" ON tags FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Item tags policies
CREATE POLICY "item_tags_user_isolation" ON item_tags FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Deadlines policies
CREATE POLICY "deadlines_user_isolation" ON deadlines FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Accounts policies
CREATE POLICY "accounts_user_isolation" ON accounts FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Jobs policies
CREATE POLICY "jobs_user_isolation" ON jobs FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
