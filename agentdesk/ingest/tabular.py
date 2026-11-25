"""Tabular data extraction for CSV and Excel (XLSX)."""
from __future__ import annotations

import io
from typing import Any

import pandas as pd

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def extract_tabular_data(file_path_or_bytes: str | bytes, filename: str) -> dict[str, Any]:
    """Parse CSV or Excel file and return metadata and text summary representation."""
    if isinstance(file_path_or_bytes, bytes):
        source = io.BytesIO(file_path_or_bytes)
    else:
        source = file_path_or_bytes

    if filename.lower().endswith(".csv"):
        df = pd.read_csv(source)
    else:
        df = pd.read_excel(source)

    # Clean DataFrame column names
    df.columns = [str(c).strip() for c in df.columns]

    row_count, col_count = df.shape
    columns_info = [f"- {col} ({df[col].dtype})" for col in df.columns]

    # Generate head snippet representation
    preview_rows = df.head(5).to_string(index=False)
    summary_text = (
        f"Spreadsheet Dataset Summary for {filename}:\n"
        f"Rows: {row_count}, Columns: {col_count}\n"
        f"Columns:\n" + "\n".join(columns_info) + "\n\n"
        f"Sample rows:\n{preview_rows}\n"
    )

    return {
        "df": df,
        "row_count": row_count,
        "col_count": col_count,
        "columns": list(df.columns),
        "text_summary": summary_text,
    }
