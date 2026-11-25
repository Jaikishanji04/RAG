"""Table Q&A agent that writes pandas code, runs it in the sandbox, and explains results."""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

from agentdesk.agent.sandbox import execute_sandboxed_pandas
from agentdesk.core.config import (
    DEMO_MODE,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def generate_table_schema_summary(df: pd.DataFrame) -> str:
    """Generate a clean metadata summary of DataFrame structure for the LLM prompt."""
    row_count, col_count = df.shape
    columns_info = [f"- {col} (dtype: {df[col].dtype})" for col in df.columns]

    # Sample head rows as markdown
    sample_preview = df.head(3).to_string(index=False)

    return (
        f"DataFrame Shape: {row_count} rows, {col_count} columns\n"
        f"Columns:\n" + "\n".join(columns_info) + "\n\n"
        f"Sample Data (top 3 rows):\n{sample_preview}"
    )


def extract_python_code_from_response(llm_output: str) -> str:
    """Extract code block from LLM markdown response."""
    match = re.search(r"```python\s*(.*?)\s*```", llm_output, re.DOTALL)
    if match:
        return match.group(1).strip()
    match_generic = re.search(r"```\s*(.*?)\s*```", llm_output, re.DOTALL)
    if match_generic:
        return match_generic.group(1).strip()
    return llm_output.strip()


def query_spreadsheet(df: pd.DataFrame, question: str) -> dict[str, Any]:
    """Full Table Q&A pipeline:
    1. Send schema & question to LLM to generate pandas code
    2. Validate AST and execute in restricted sandbox
    3. Synthesize natural language answer with computed result
    """
    schema_summary = generate_table_schema_summary(df)

    # 1. Generate code via LLM or Demo Mode
    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        # Heuristic demo code for common questions
        q_lower = question.lower()
        if "average" in q_lower or "mean" in q_lower:
            num_cols = df.select_dtypes(include="number").columns
            target_col = num_cols[0] if len(num_cols) > 0 else df.columns[0]
            code = f"# Calculate average\nresult = df['{target_col}'].mean()"
        elif "top" in q_lower or "highest" in q_lower or "sort" in q_lower:
            num_cols = df.select_dtypes(include="number").columns
            target_col = num_cols[0] if len(num_cols) > 0 else df.columns[0]
            code = f"# Sort and find top values\nresult = df.sort_values(by='{target_col}', ascending=False).head(5)"
        elif "count" in q_lower or "total" in q_lower:
            code = "# Count records\nresult = len(df)"
        else:
            code = "# Preview dataset summary\nresult = df.describe(include='all')"

        # Execute sandbox
        exec_res = execute_sandboxed_pandas(code, df)
        explanation = (
            f"Here is the computed result for your query **'{question}'** based on dataset `{len(df)}` rows. "
            f"The computation executed safely inside the AgentDesk pandas sandbox."
        )

        return {
            "success": True,
            "question": question,
            "code": code,
            "result": exec_res["result"],
            "result_type": exec_res["result_type"],
            "row_count": exec_res["row_count"],
            "explanation": explanation,
            "stdout": exec_res["stdout"],
            "error": None,
        }

    # Live LLM Code Generation with Qwen2.5-72B-Instruct
    from huggingface_hub import InferenceClient

    models = get_model_config()["llm"]
    primary = models.get("primary", "Qwen/Qwen2.5-72B-Instruct")
    fallback = models.get("fallback", "meta-llama/Llama-3.3-70B-Instruct")
    inf_cfg = get_inference_config()
    timeout = inf_cfg.get("timeout_seconds", 60)

    client = InferenceClient(token=HF_API_TOKEN, timeout=timeout)

    system_prompt = (
        "You are AgentDesk Spreadsheet Analyst, an expert in Python and pandas data analysis. "
        "Given a DataFrame named `df`, write concise, idiomatic pandas code to answer the user's question. "
        "IMPORTANT RULES:\n"
        "1. Always assign your final computed output (DataFrame, Series, or scalar number/string) to variable `result`.\n"
        "2. Do NOT import any modules other than pandas or numpy.\n"
        "3. Do NOT attempt any file or network I/O.\n"
        "4. Wrap your executable code inside ```python and ``` code blocks.\n"
        "5. Be resilient to missing values or mixed column types."
    )

    user_prompt = (
        f"Dataset Information:\n{schema_summary}\n\n"
        f"User Question: {question}\n\n"
        f"Write pandas code to compute the answer and assign it to `result`:"
    )

    generated_code = ""
    for model_name in [primary, fallback]:
        try:
            resp = client.chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                model=model_name,
                max_tokens=600,
                temperature=0.1,
            )
            raw_content = resp.choices[0].message.content or ""
            generated_code = extract_python_code_from_response(raw_content)
            if generated_code:
                break
        except Exception as exc:
            logger.warning("Code generation failed on %s: %s", model_name, exc)

    if not generated_code:
        raise RuntimeError("Failed to generate pandas analysis code.")

    # Execute in sandbox
    try:
        exec_res = execute_sandboxed_pandas(generated_code, df)
    except Exception as exc:
        return {
            "success": False,
            "question": question,
            "code": generated_code,
            "result": None,
            "result_type": "none",
            "row_count": None,
            "explanation": f"The analysis code could not be executed: {exc}",
            "stdout": "",
            "error": str(exc),
        }

    # Generate natural language synthesis of result
    result_val_str = str(exec_res["result"])
    if isinstance(exec_res["result"], pd.DataFrame):
        result_val_str = exec_res["result"].to_string()

    explain_prompt = (
        f"Question: {question}\n"
        f"Computed Data Result:\n{result_val_str[:1500]}\n\n"
        f"Provide a clear, concise 2-sentence plain-language summary of what this result means."
    )

    try:
        resp_exp = client.chat_completion(
            messages=[{"role": "user", "content": explain_prompt}],
            model=primary,
            max_tokens=250,
            temperature=0.2,
        )
        explanation = resp_exp.choices[0].message.content or "Computed result displayed above."
    except Exception:
        explanation = "The computed answer is presented above."

    return {
        "success": True,
        "question": question,
        "code": generated_code,
        "result": exec_res["result"],
        "result_type": exec_res["result_type"],
        "row_count": exec_res["row_count"],
        "explanation": explanation.strip(),
        "stdout": exec_res["stdout"],
        "error": None,
    }
