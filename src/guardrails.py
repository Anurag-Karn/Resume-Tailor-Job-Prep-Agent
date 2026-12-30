import re
import time
from typing import Callable, TypeVar

from src.schemas import JobPrepPackage

T = TypeVar("T")

MAX_JD_CHARS = 6000
MAX_SEARCH_CHARS = 1500

TRANSIENT_ERRORS = (
    "503",
    "429",
    "unavailable",
    "resource_exhausted",
    "timeout",
    "deadline",
)


def truncate_text(text: str, max_chars: int, label: str = "input") -> str:
    """Caps oversized text to protect token budgets and context limits."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned

    print(f">>> [GUARDRAIL] Truncated {label}: {len(cleaned)} -> {max_chars} chars.")
    return (
        cleaned[:max_chars].rstrip()
        + f"\n\n[Truncated {label} at {max_chars} characters to stay within token limits.]"
    )


def invoke_with_retry(
    fn: Callable[..., T],
    *args,
    max_attempts: int = 3,
    base_delay: float = 2.0,
    **kwargs,
) -> T:
    """Retries transient LLM/API errors (503, 429, timeouts) with exponential backoff."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            err_lower = str(e).lower()
            is_transient = any(token in err_lower for token in TRANSIENT_ERRORS)

            if not is_transient or attempt == max_attempts:
                raise

            delay = base_delay * (2 ** (attempt - 1))
            print(
                f">>> [RETRY {attempt}/{max_attempts}] Transient API error ({type(e).__name__}). "
                f"Retrying in {delay:.0f}s..."
            )
            time.sleep(delay)


def audit_package(package: JobPrepPackage, tool_context: str) -> list[str]:
    """Deterministic post-check on writer_node output (zero extra LLM calls)."""
    warnings: list[str] = []

    # 1. Check interview question count
    if len(package.interview_questions) != 5:
        warnings.append(
            f"Expected 5 interview questions, got {len(package.interview_questions)}."
        )

    # 2. Check rewritten bullet lengths & detect potentially invented numbers/metrics
    for idx, item in enumerate(package.bullet_rewrites, start=1):
        word_count = len(item.improved_bullet.split())
        if word_count < 8 or word_count > 22:
            warnings.append(
                f"Bullet {idx} is {word_count} words (target: 8-22 words)."
            )

        # Pull numbers/percentages like 40%, 9.15, 400+, 10x from the rewritten bullet
        numbers = re.findall(r"\b\d+(?:\.\d+)?(?:[%+xX])?", item.improved_bullet)
        for num in numbers:
            if num not in tool_context and num not in item.original_bullet:
                warnings.append(
                    f"Bullet {idx} introduced metric/number '{num}' not found in resume tool data — verify manually."
                )

    return warnings