-- Standalone Row Level Security (RLS) Policies file for AgentDesk
-- Can be run directly in the Supabase SQL Editor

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

-- Files
DROP POLICY IF EXISTS "files_user_isolation" ON files;
CREATE POLICY "files_user_isolation" ON files FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Chunks
DROP POLICY IF EXISTS "chunks_user_isolation" ON chunks;
CREATE POLICY "chunks_user_isolation" ON chunks FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Library Items
DROP POLICY IF EXISTS "library_user_isolation" ON library_items;
CREATE POLICY "library_user_isolation" ON library_items FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Summaries
DROP POLICY IF EXISTS "summaries_user_isolation" ON summaries;
CREATE POLICY "summaries_user_isolation" ON summaries FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Deadlines
DROP POLICY IF EXISTS "deadlines_user_isolation" ON deadlines;
CREATE POLICY "deadlines_user_isolation" ON deadlines FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Accounts
DROP POLICY IF EXISTS "accounts_user_isolation" ON accounts;
CREATE POLICY "accounts_user_isolation" ON accounts FOR ALL 
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
