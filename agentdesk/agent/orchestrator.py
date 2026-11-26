"""
agentdesk.agent.orchestrator
=============================
Central agentic loop for AgentDesk.

Architecture
------------
1.  Input guardrails   – injection scan, rate-limit check
2.  Query router       – classify intent, pick primary tool
3.  Tool-calling loop  – up to MAX_TOOL_ROUNDS rounds
    a. Build messages list (system + history + current turn)
    b. Call Qwen2.5-72B-Instruct via HF InferenceClient
    c. Parse <tool_call>…</tool_call> JSON blocks from the response
    d. Dispatch tools, append tool results to messages
    e. Loop until no more tool calls or round limit reached
4.  Output guardrails  – secret-leak scan
5.  Return AgentResponse with final answer, step trace, and citations

Streaming
---------
When ``stream=True`` the orchestrator yields str chunks so the caller can
display them progressively with ``st.write_stream()``.

Demo mode
---------
When ``DEMO_MODE=true`` the LLM call is replaced with a canned response and
the tool dispatcher returns mock data.  No external API calls are made.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Generator, Iterator

import agentdesk.core.config as _cfg
from agentdesk.agent.guardrails import (
    GuardrailResult,
    rate_limit_check,
    scan_for_injection,
    validate_output_safety,
)
from agentdesk.agent.prompts import (
    ROUTER_SYSTEM_PROMPT,
    ROUTER_USER_TEMPLATE,
    build_system_prompt,
)
from agentdesk.agent.tools import dispatch_tool
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

MAX_TOOL_ROUNDS = 5
TOOL_CALL_RE = re.compile(r"<tool_call>(.*?)</tool_call>", re.DOTALL)

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class StepTrace:
    round_num: int
    tool_name: str
    params: dict
    result_summary: str
    duration_ms: float


@dataclass
class AgentResponse:
    answer: str
    intent: str = "general"
    steps: list[StepTrace] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    error: str = ""


# ---------------------------------------------------------------------------
# LLM client helper
# ---------------------------------------------------------------------------


def _get_hf_client():
    """Return a HuggingFace InferenceClient, or None in demo mode."""
    if _cfg.DEMO_MODE:
        return None
    try:
        from huggingface_hub import InferenceClient

        return InferenceClient(token=_cfg.HF_API_TOKEN)
    except Exception as exc:
        logger.warning("Could not create InferenceClient: %s", exc)
        return None


def _call_llm(
    client,
    messages: list[dict],
    *,
    model: str = "Qwen/Qwen2.5-72B-Instruct",
    max_tokens: int = 1024,
    stream: bool = False,
) -> str | Iterator[str]:
    """
    Call the LLM and return either a full string or a streaming iterator.
    Falls back to Llama-3.3-70B-Instruct on error.
    """
    if client is None:
        # Demo mode – return a canned response
        return _demo_llm_response(messages, stream=stream)

    # 1. Try Groq FIRST if GROQ_API_KEY is configured (fast & free)
    if _cfg.GROQ_API_KEY:
        groq_reply = _call_groq_chat(messages, max_tokens=max_tokens, stream=stream)
        if groq_reply is not None:
            return groq_reply

    models_to_try = [model, "meta-llama/Llama-3.3-70B-Instruct"]
    last_exc: Exception | None = None

    for m in models_to_try:
        try:
            response = client.chat_completion(
                messages=messages,
                model=m,
                max_tokens=max_tokens,
                stream=stream,
            )
            if stream:
                return _stream_chunks(response)
            return response.choices[0].message.content or ""
        except Exception as exc:
            logger.warning("LLM %s failed: %s – trying fallback", m, exc)
            last_exc = exc

    # All cloud LLMs failed — return extractive fallback instead of raising
    logger.warning("All LLM providers failed (%s); using extractive fallback.", last_exc)
    return _extractive_fallback(messages, stream=stream)


def _stream_chunks(response) -> Iterator[str]:
    for chunk in response:
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content


def _call_groq_chat(
    messages: list[dict],
    *,
    max_tokens: int = 1024,
    stream: bool = False,
) -> str | Iterator[str] | None:
    """Call Groq OpenAI-compatible chat completions endpoint."""
    if not _cfg.GROQ_API_KEY:
        return None
    import requests as _req

    # Groq does not accept bare role="tool" without tool_call_id; convert to system/user context
    sanitized: list[dict] = []
    for m in messages:
        if m.get("role") == "tool":
            sanitized.append({"role": "user", "content": f"[Tool Output]\n{m.get('content', '')}"})
        else:
            sanitized.append({"role": m.get("role", "user"), "content": m.get("content", "")})

    for groq_model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
        try:
            resp = _req.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {_cfg.GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": groq_model,
                    "messages": sanitized,
                    "max_tokens": max_tokens,
                    "stream": False,
                },
                timeout=30,
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"].get("content") or ""
                if content.strip():
                    logger.info("Groq %s succeeded.", groq_model)
                    if stream:
                        def _groq_gen(txt: str = content):
                            for word in txt.split(" "):
                                yield word + " "
                        return _groq_gen()
                    return content
        except Exception as exc:
            logger.warning("Groq %s failed: %s", groq_model, exc)
    return None


def _extractive_fallback(messages: list[dict], *, stream: bool) -> str | Iterator[str]:
    """
    When all cloud LLMs are unavailable, fall back to an extractive keyword answer
    using the user's question and tool results.
    """
    # Pure extractive fallback: pick the most informative tool result
    tool_results = [m["content"] for m in messages if m.get("role") == "tool"]
    last_user = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), "your question"
    )
    if tool_results:
        best = max(tool_results, key=len)[:600]
        answer = (
            f"🔍 **Extractive Answer** (AI summarization unavailable — add `GROQ_API_KEY` to `.env` for free AI answers)\n\n"
            f"Based on your documents, here is the most relevant content I found for: *{last_user[:80]}*\n\n"
            f"```\n{best}\n```\n\n"
            f"💡 **Tip:** Get a free Groq key at [console.groq.com](https://console.groq.com) and add it to `.env` as `GROQ_API_KEY=gsk_...`"
        )
    else:
        answer = (
            f"⚠️ **No AI provider available.** Cloud LLMs (HuggingFace, Groq) could not be reached.\n\n"
            f"To enable AI answers:\n"
            f"1. Get a free API key at [console.groq.com](https://console.groq.com)\n"
            f"2. Add `GROQ_API_KEY=gsk_...` to your `.env` file\n"
            f"3. Restart the app\n\n"
            f"Your question was: *{last_user[:120]}*"
        )
    if stream:
        def _gen():
            for word in answer.split(" "):
                yield word + " "
        return _gen()
    return answer


def _demo_llm_response(messages: list[dict], *, stream: bool) -> str | Iterator[str]:
    """Deterministic canned response used when DEMO_MODE=true."""
    last_user = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    answer = (
        f"**[Demo Mode]**  Here is a sample answer to: *{last_user[:80]}*\n\n"
        "I searched your documents and found 2 relevant passages.  Based on them:\n\n"
        "- Key finding 1: Mitochondria produce ATP via oxidative phosphorylation.\n"
        "- Key finding 2: The inner membrane houses the electron transport chain.\n\n"
        "[Source: Biology_Notes.pdf, p.3]"
    )
    if stream:
        def _gen():
            for word in answer.split(" "):
                yield word + " "
                time.sleep(0.01)
        return _gen()
    return answer


# ---------------------------------------------------------------------------
# Query router
# ---------------------------------------------------------------------------

_INTENT_KEYWORDS: dict[str, list[str]] = {
    "generate_summary": ["summarize", "summarise", "summary", "outline", "flashcard", "quiz", "qa pairs", "bullet"],
    "query_spreadsheet": ["spreadsheet", "csv", "excel", "chart", "plot", "dataframe"],
    "extract_deadlines": ["deadline", "due date", "when is", "calendar", "reminder"],
    "search_inbox": ["email", "inbox", "mail", "sender", "unread"],
    "search_documents": ["explain", "what is", "define", "notes", "lecture", "chapter", "document", "pdf"],
}


def query_router(query: str, client=None) -> str:
    """
    Classify *query* into one of the tool intents (or "general").

    Uses a fast keyword heuristic first; falls back to an LLM classifier
    when no keyword match fires.
    """
    q_lower = query.lower()

    # Keyword pass
    for intent, keywords in _INTENT_KEYWORDS.items():
        if any(kw in q_lower for kw in keywords):
            return intent

    # LLM pass (no-op in demo mode)
    if client is not None and not _cfg.DEMO_MODE:
        try:
            messages = [
                {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                {"role": "user", "content": ROUTER_USER_TEMPLATE.format(query=query)},
            ]
            intent = _call_llm(client, messages, max_tokens=10)
            intent = intent.strip().lower().split()[0]
            if intent in {*_INTENT_KEYWORDS, "general", "off_topic"}:
                return intent
        except Exception as exc:
            logger.warning("Router LLM failed: %s", exc)

    return "general"


# ---------------------------------------------------------------------------
# Tool-call parser
# ---------------------------------------------------------------------------


def _parse_tool_calls(text: str) -> list[tuple[str, dict]]:
    """Extract all <tool_call>…</tool_call> JSON blocks from *text*."""
    calls: list[tuple[str, dict]] = []
    for match in TOOL_CALL_RE.finditer(text):
        raw = match.group(1).strip()
        try:
            obj = json.loads(raw)
            name = obj.pop("tool", obj.pop("name", None))
            if name:
                calls.append((name, obj))
        except json.JSONDecodeError as exc:
            logger.warning("Could not parse tool call JSON: %s – %s", raw[:80], exc)
    return calls


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------


class AgentOrchestrator:
    """
    Stateless agentic loop.  Instantiate once per request (or reuse across
    a session by passing the accumulated *history*).
    """

    def __init__(self, user_id: str = "demo"):
        self.user_id = user_id
        self._client = _get_hf_client()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(
        self,
        query: str,
        history: list[dict] | None = None,
        *,
        stream: bool = False,
    ) -> AgentResponse | Generator[str, None, AgentResponse]:
        """
        Execute the full agentic pipeline for *query*.

        Parameters
        ----------
        query:
            The user's natural-language question.
        history:
            Prior conversation turns as OpenAI-style ``{"role": …, "content": …}`` dicts.
        stream:
            When True, yield text chunks and finally return the :class:`AgentResponse`.

        Returns
        -------
        AgentResponse (or a generator that yields str chunks then returns one).
        """
        if stream:
            return self._run_streaming(query, history or [])
        return self._run_blocking(query, history or [])

    # ------------------------------------------------------------------
    # Internal pipeline
    # ------------------------------------------------------------------

    def _preflight(self, query: str) -> GuardrailResult | None:
        """Run pre-flight guardrails.  Return a GuardrailResult on failure."""
        # Rate limit
        rl = rate_limit_check(self.user_id)
        if not rl.safe:
            return rl
        # Injection
        inj = scan_for_injection(query)
        if not inj.safe:
            return inj
        return None

    def _build_initial_messages(
        self, query: str, history: list[dict]
    ) -> list[dict]:
        messages: list[dict] = [
            {"role": "system", "content": build_system_prompt()}
        ]
        messages.extend(history)
        messages.append({"role": "user", "content": query})
        return messages

    def _run_blocking(self, query: str, history: list[dict]) -> AgentResponse:
        # Preflight
        fail = self._preflight(query)
        if fail:
            return AgentResponse(answer=fail.reason, error=fail.reason)

        intent = query_router(query, self._client)
        messages = self._build_initial_messages(query, history)
        steps: list[StepTrace] = []
        citations: list[dict] = []

        for round_num in range(1, MAX_TOOL_ROUNDS + 1):
            raw = _call_llm(self._client, messages, stream=False)
            if not isinstance(raw, str):
                raw = "".join(raw)

            tool_calls = _parse_tool_calls(raw)
            if not tool_calls:
                # No more tool calls – final answer
                break

            # Strip tool_call blocks from the assistant message so they
            # don't confuse the next turn
            assistant_text = TOOL_CALL_RE.sub("", raw).strip()
            messages.append({"role": "assistant", "content": assistant_text or raw})

            for tool_name, params in tool_calls:
                t0 = time.perf_counter()
                result = dispatch_tool(tool_name, params, self.user_id)
                duration_ms = (time.perf_counter() - t0) * 1000

                # Collect citations from document searches
                if tool_name == "search_documents" and "chunks" in result:
                    for chunk in result["chunks"]:
                        citations.append(chunk)

                result_str = json.dumps(result, ensure_ascii=False)[:2000]
                steps.append(
                    StepTrace(
                        round_num=round_num,
                        tool_name=tool_name,
                        params=params,
                        result_summary=result_str[:300],
                        duration_ms=round(duration_ms, 1),
                    )
                )
                messages.append(
                    {
                        "role": "tool",
                        "content": f"Tool '{tool_name}' result:\n{result_str}",
                    }
                )
        else:
            raw = _call_llm(self._client, messages, stream=False)
            if not isinstance(raw, str):
                raw = "".join(raw)

        # Output guardrail
        safety = validate_output_safety(raw)
        if not safety.safe:
            return AgentResponse(
                answer="I cannot display this response as it may contain sensitive information.",
                intent=intent,
                steps=steps,
                error=safety.reason,
            )

        return AgentResponse(
            answer=raw,
            intent=intent,
            steps=steps,
            citations=citations,
        )

    def _run_streaming(
        self, query: str, history: list[dict]
    ) -> Generator[str, None, AgentResponse]:
        """Generator version – yields str chunks, returns AgentResponse."""
        fail = self._preflight(query)
        if fail:
            yield fail.reason
            return AgentResponse(answer=fail.reason, error=fail.reason)

        intent = query_router(query, self._client)
        messages = self._build_initial_messages(query, history)
        steps: list[StepTrace] = []
        citations: list[dict] = []
        accumulated = ""

        # First do blocking tool rounds (tool calls must be parsed synchronously)
        for round_num in range(1, MAX_TOOL_ROUNDS + 1):
            raw = _call_llm(self._client, messages, stream=False)
            if not isinstance(raw, str):
                raw = "".join(raw)

            tool_calls = _parse_tool_calls(raw)
            if not tool_calls:
                break

            assistant_text = TOOL_CALL_RE.sub("", raw).strip()
            messages.append({"role": "assistant", "content": assistant_text or raw})

            for tool_name, params in tool_calls:
                t0 = time.perf_counter()
                result = dispatch_tool(tool_name, params, self.user_id)
                duration_ms = (time.perf_counter() - t0) * 1000

                if tool_name == "search_documents" and "chunks" in result:
                    citations.extend(result["chunks"])

                result_str = json.dumps(result, ensure_ascii=False)[:2000]
                steps.append(
                    StepTrace(
                        round_num=round_num,
                        tool_name=tool_name,
                        params=params,
                        result_summary=result_str[:300],
                        duration_ms=round(duration_ms, 1),
                    )
                )
                messages.append(
                    {
                        "role": "tool",
                        "content": f"Tool '{tool_name}' result:\n{result_str}",
                    }
                )

        # Stream the final answer
        for chunk in _call_llm(self._client, messages, stream=True):
            accumulated += chunk
            yield chunk

        safety = validate_output_safety(accumulated)
        if not safety.safe:
            yield "\n\n⚠️ Response redacted for safety."
            return AgentResponse(
                answer="[Redacted]",
                intent=intent,
                steps=steps,
                error=safety.reason,
            )

        return AgentResponse(
            answer=accumulated,
            intent=intent,
            steps=steps,
            citations=citations,
        )
