"""
agentdesk.agent.guardrails
==========================
Input / output guardrails for the AgentDesk orchestrator.

Responsibilities
----------------
- Detect prompt-injection attempts in user inputs.
- Validate that agent outputs don't accidentally leak sensitive data.
- Per-user in-memory rate limiting (rolling 60-second window).
"""
from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from agentdesk.agent.prompts import INJECTION_PATTERNS
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class GuardrailResult:
    safe: bool
    reason: str = ""
    matched_pattern: str = ""


# ---------------------------------------------------------------------------
# Injection detection
# ---------------------------------------------------------------------------

# Pre-compile normalised patterns for speed
_COMPILED_PATTERNS: list[re.Pattern] = [
    re.compile(re.escape(p), re.IGNORECASE) for p in INJECTION_PATTERNS
]


def scan_for_injection(text: str) -> GuardrailResult:
    """
    Scan *text* for known prompt-injection patterns.

    Returns a :class:`GuardrailResult` with ``safe=False`` if any pattern
    fires, otherwise ``safe=True``.
    """
    if not text or not isinstance(text, str):
        return GuardrailResult(safe=True)

    normalised = " ".join(text.lower().split())  # collapse whitespace

    for pattern, compiled in zip(INJECTION_PATTERNS, _COMPILED_PATTERNS):
        if compiled.search(normalised):
            logger.warning("Injection pattern detected: %s", pattern)
            return GuardrailResult(
                safe=False,
                reason="Potential prompt-injection detected.",
                matched_pattern=pattern,
            )

    return GuardrailResult(safe=True)


# ---------------------------------------------------------------------------
# Output safety validation
# ---------------------------------------------------------------------------

# Heuristics – crude but effective for the most common leakage patterns
_SECRET_PATTERNS: list[re.Pattern] = [
    re.compile(r"(?i)(hf_[A-Za-z0-9]{30,})"),          # HF tokens
    re.compile(r"(?i)(sk-[A-Za-z0-9]{32,})"),           # OpenAI-style keys
    re.compile(r"(?i)(FERNET_KEY\s*=\s*\S+)"),
    re.compile(r"(?i)(APP_SECRET_KEY\s*=\s*\S+)"),
    re.compile(r"(?i)(SUPABASE_SERVICE_ROLE_KEY\s*=\s*\S+)"),
    re.compile(r"(?i)(password\s*=\s*\S+)"),
    re.compile(r"(?i)(GOOGLE_OAUTH_CLIENT_SECRET\s*=\s*\S+)"),
]


def validate_output_safety(text: str) -> GuardrailResult:
    """
    Ensure the agent's response doesn't accidentally expose secrets or
    env-var values.
    """
    if not text:
        return GuardrailResult(safe=True)

    for pat in _SECRET_PATTERNS:
        m = pat.search(text)
        if m:
            # Use print-style to avoid pytest log-capture handler issues
            try:
                logger.warning("Potential secret pattern matched in output.")
            except Exception:
                pass
            return GuardrailResult(
                safe=False,
                reason="Output may contain sensitive credentials.",
                matched_pattern=pat.pattern,
            )

    return GuardrailResult(safe=True)


# ---------------------------------------------------------------------------
# Rate limiting  (rolling 60-second window, in-process)
# ---------------------------------------------------------------------------

@dataclass
class _RateLimiter:
    max_calls: int = 20          # per window
    window_seconds: int = 60
    _queues: dict[str, deque] = field(
        default_factory=lambda: defaultdict(deque)
    )

    def check(self, user_id: str) -> GuardrailResult:
        now = time.monotonic()
        q = self._queues[user_id]

        # Evict timestamps outside the window
        while q and (now - q[0]) > self.window_seconds:
            q.popleft()

        if len(q) >= self.max_calls:
            remaining = self.window_seconds - (now - q[0])
            return GuardrailResult(
                safe=False,
                reason=(
                    f"Rate limit exceeded. "
                    f"Please wait {remaining:.0f}s before sending another request."
                ),
            )

        q.append(now)
        return GuardrailResult(safe=True)


# Module-level singleton
_limiter = _RateLimiter()


def rate_limit_check(user_id: str, *, max_calls: int = 20, window_seconds: int = 60) -> GuardrailResult:
    """
    Check whether *user_id* has exceeded the allowed call rate.

    Parameters
    ----------
    user_id:
        Unique identifier for the user (Supabase UUID or "demo").
    max_calls:
        Maximum number of agent calls in *window_seconds*.
    window_seconds:
        Rolling window duration.
    """
    _limiter.max_calls = max_calls
    _limiter.window_seconds = window_seconds
    return _limiter.check(user_id)


def reset_rate_limiter(user_id: str | None = None) -> None:
    """Clear rate-limit state.  Pass ``user_id=None`` to reset all users."""
    if user_id is None:
        _limiter._queues.clear()
    else:
        _limiter._queues.pop(user_id, None)
