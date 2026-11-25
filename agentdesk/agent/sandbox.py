"""Restricted execution sandbox for pandas code with AST inspection, timeouts, and limits."""
from __future__ import annotations

import ast
import io
import sys
import threading
from typing import Any

import numpy as np
import pandas as pd

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

# Safe whitelist of built-in functions
SAFE_BUILTINS: dict[str, Any] = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "format": format,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "pow": pow,
    "print": print,
    "range": range,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
}

BLOCKED_NAMES = {
    "eval", "exec", "compile", "open", "__import__", "globals", "locals",
    "getattr", "setattr", "delattr", "system", "popen", "spawn", "subprocess",
    "os", "sys", "shutil", "socket", "requests", "urllib", "builtins", "breakpoint",
}


class SecurityViolationError(Exception):
    """Raised when Python code violates AST safety rules."""


class SandboxSecurityVisitor(ast.NodeVisitor):
    """AST visitor that checks for disallowed operations, imports, and dunder attribute access."""

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name not in ["pandas", "numpy", "math"]:
                raise SecurityViolationError(f"Import of module '{alias.name}' is strictly prohibited.")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module not in ["pandas", "numpy", "math"]:
            raise SecurityViolationError(f"Import from module '{node.module}' is strictly prohibited.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_NAMES:
            raise SecurityViolationError(f"Calling '{node.func.id}()' is prohibited in the sandbox.")
        elif isinstance(node.func, ast.Attribute) and node.func.attr in BLOCKED_NAMES:
            raise SecurityViolationError(f"Calling '.{node.func.attr}()' is prohibited in the sandbox.")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("_"):
            raise SecurityViolationError(f"Access to private/dunder attribute '{node.attr}' is prohibited.")
        self.generic_visit(node)


def validate_code_ast(code: str) -> None:
    """Parse code into an AST and verify it adheres to strict security constraints."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise SyntaxError(f"Syntax error in generated code: {e}")

    visitor = SandboxSecurityVisitor()
    visitor.visit(tree)


def execute_sandboxed_pandas(
    code: str,
    df: pd.DataFrame,
    timeout_seconds: float = 5.0,
    max_return_rows: int = 100,
) -> dict[str, Any]:
    """Execute pandas code in a restricted sandbox with timeout and row limits.
    
    Returns a dictionary containing:
        - success: bool
        - result: Any (DataFrame preview, Series, or scalar value)
        - result_type: str ('dataframe', 'series', 'scalar', 'none')
        - row_count: int | None
        - stdout: str
        - error: str | None
    """
    # 1. Static AST Security Validation
    validate_code_ast(code)

    # 2. Setup sandbox namespace and execution context
    df_copy = df.copy()
    safe_globals = {
        "__builtins__": SAFE_BUILTINS,
        "pd": pd,
        "np": np,
        "df": df_copy,
        "result": None,
    }
    safe_locals: dict[str, Any] = {}

    exec_container: dict[str, Any] = {
        "done": False,
        "error": None,
        "stdout": "",
        "raw_res": None,
    }

    def _worker():
        old_stdout = sys.stdout
        redirected = io.StringIO()
        sys.stdout = redirected
        try:
            exec(code, safe_globals, safe_locals)
            exec_container["stdout"] = redirected.getvalue()
            exec_container["raw_res"] = safe_locals.get("result", safe_globals.get("result"))
            exec_container["done"] = True
        except Exception as exc:
            exec_container["error"] = exc
        finally:
            sys.stdout = old_stdout

    # 3. Execute in daemon thread with timeout
    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    thread.join(timeout=timeout_seconds)

    if not exec_container["done"] and exec_container["error"] is None:
        raise TimeoutError(f"Code execution timed out after {timeout_seconds} seconds.")

    if exec_container["error"]:
        raise RuntimeError(f"Runtime execution error: {exec_container['error']}")

    raw_res = exec_container["raw_res"]
    captured_stdout = exec_container["stdout"]

    # 4. Format and enforce row & memory limits
    result_type = "none"
    formatted_res = raw_res
    row_count = None

    if isinstance(raw_res, pd.DataFrame):
        result_type = "dataframe"
        row_count = len(raw_res)
        formatted_res = raw_res.head(max_return_rows)
    elif isinstance(raw_res, pd.Series):
        result_type = "series"
        row_count = len(raw_res)
        formatted_res = raw_res.head(max_return_rows).reset_index()
    elif isinstance(raw_res, (int, float, str, bool, np.number)):
        result_type = "scalar"
        if isinstance(raw_res, (float, np.floating)):
            formatted_res = round(float(raw_res), 4)

    return {
        "success": True,
        "result": formatted_res,
        "result_type": result_type,
        "row_count": row_count,
        "stdout": captured_stdout,
        "error": None,
    }
