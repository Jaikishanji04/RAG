"""Comprehensive tests for Phase 4: Sandboxed Code Execution and Table Q&A."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import pytest

os.environ["DEMO_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agentdesk.agent.sandbox import (
    SecurityViolationError,
    execute_sandboxed_pandas,
    validate_code_ast,
)
from agentdesk.agent.table_qa import (
    extract_python_code_from_response,
    generate_table_schema_summary,
    query_spreadsheet,
)


@pytest.fixture
def sample_sales_df() -> pd.DataFrame:
    return pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Keyboard", "Monitor", "Headphones"],
        "Category": ["Electronics", "Accessories", "Accessories", "Electronics", "Accessories"],
        "Price": [1200.0, 25.0, 75.0, 300.0, 100.0],
        "UnitsSold": [10, 150, 80, 20, 50],
    })


# ── Security AST Validation Tests ─────────────────────────────────────────────
def test_ast_blocks_dangerous_imports():
    with pytest.raises(SecurityViolationError, match="strictly prohibited"):
        validate_code_ast("import os\nresult = os.listdir('.')")

    with pytest.raises(SecurityViolationError, match="strictly prohibited"):
        validate_code_ast("import subprocess\nresult = subprocess.run(['ls'])")

    with pytest.raises(SecurityViolationError, match="strictly prohibited"):
        validate_code_ast("from sys import exit\nexit(0)")


def test_ast_blocks_file_and_network_calls():
    with pytest.raises(SecurityViolationError, match="prohibited in the sandbox"):
        validate_code_ast("f = open('/etc/passwd')\nresult = f.read()")

    with pytest.raises(SecurityViolationError, match="prohibited in the sandbox"):
        validate_code_ast("result = eval('1+1')")

    with pytest.raises(SecurityViolationError, match="prohibited in the sandbox"):
        validate_code_ast("result = __import__('os').system('whoami')")


def test_ast_blocks_dunder_and_private_attributes():
    with pytest.raises(SecurityViolationError, match="private/dunder attribute"):
        validate_code_ast("result = df.__class__.__subclasses__()")

    with pytest.raises(SecurityViolationError, match="private/dunder attribute"):
        validate_code_ast("result = df._mgr")


# ── Sandboxed Execution Tests ────────────────────────────────────────────────
def test_sandbox_executes_safe_pandas_math(sample_sales_df: pd.DataFrame):
    # Total revenue = (1200*10) + (25*150) + (75*80) + (300*20) + (100*50) = 32750.0
    code = "result = (df['Price'] * df['UnitsSold']).sum()"
    res = execute_sandboxed_pandas(code, sample_sales_df)
    assert res["success"] is True
    assert res["result_type"] == "scalar"
    assert res["result"] == 32750.0


def test_sandbox_executes_dataframe_filtering(sample_sales_df: pd.DataFrame):
    code = "result = df[df['Category'] == 'Electronics'][['Product', 'Price']]"
    res = execute_sandboxed_pandas(code, sample_sales_df)
    assert res["success"] is True
    assert res["result_type"] == "dataframe"
    assert len(res["result"]) == 2
    assert "Laptop" in res["result"]["Product"].values


def test_sandbox_executes_groupby(sample_sales_df: pd.DataFrame):
    code = "result = df.groupby('Category')['UnitsSold'].sum().reset_index()"
    res = execute_sandboxed_pandas(code, sample_sales_df)
    assert res["success"] is True
    assert res["result_type"] == "dataframe"
    assert len(res["result"]) == 2


def test_sandbox_timeout_terminates_infinite_loop(sample_sales_df: pd.DataFrame):
    code = "x = 0\nwhile True:\n    x += 1\nresult = x"
    with pytest.raises(TimeoutError, match="timed out"):
        execute_sandboxed_pandas(code, sample_sales_df, timeout_seconds=0.5)


# ── Table Q&A Agent Pipeline Tests ───────────────────────────────────────────
def test_generate_table_schema_summary(sample_sales_df: pd.DataFrame):
    schema = generate_table_schema_summary(sample_sales_df)
    assert "5 rows, 4 columns" in schema
    assert "Product" in schema
    assert "Price" in schema


def test_extract_python_code_from_response():
    llm_resp = "Here is the code to calculate average price:\n```python\nresult = df['Price'].mean()\n```\nEnjoy!"
    code = extract_python_code_from_response(llm_resp)
    assert code == "result = df['Price'].mean()"


def test_query_spreadsheet_demo_pipeline(sample_sales_df: pd.DataFrame):
    qa = query_spreadsheet(sample_sales_df, "What is the average price of products?")
    assert qa["success"] is True
    assert qa["result"] is not None
    assert qa["explanation"] != ""
    assert "result" in qa["code"]
