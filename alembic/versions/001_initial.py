"""Initial schema migration with pgvector and RLS

Revision ID: 001_initial
Revises: 
Create Date: 2026-11-25 04:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from pathlib import Path

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Read the SQL migration file and execute
    sql_path = Path(__file__).resolve().parents[2] / "agentdesk" / "supabase" / "migrations" / "001_initial_schema.sql"
    if sql_path.exists():
        sql_content = sql_path.read_text(encoding="utf-8")
        op.execute(sa.text(sql_content))


def downgrade() -> None:
    op.execute(sa.text("""
        DROP FUNCTION IF EXISTS match_chunks;
        DROP TABLE IF EXISTS jobs CASCADE;
        DROP TABLE IF EXISTS accounts CASCADE;
        DROP TABLE IF EXISTS deadlines CASCADE;
        DROP TABLE IF EXISTS item_tags CASCADE;
        DROP TABLE IF EXISTS tags CASCADE;
        DROP TABLE IF EXISTS folders CASCADE;
        DROP TABLE IF EXISTS summaries CASCADE;
        DROP TABLE IF EXISTS library_items CASCADE;
        DROP TABLE IF EXISTS chunks CASCADE;
        DROP TABLE IF EXISTS files CASCADE;
    """))
