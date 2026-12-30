import pytest

from src.guardrails import audit_package, invoke_with_retry, truncate_text
from src.schemas import BulletRewrite, InterviewQuestion, JobPrepPackage
from src.formatter import format_package_markdown


def _make_package(
    bullets: list[BulletRewrite] | None = None,
    question_count: int = 5,
) -> JobPrepPackage:
    """Helper to build a valid JobPrepPackage for testing."""
    if bullets is None:
        bullets = [
            BulletRewrite(
                original_bullet="Built a C++ RPG game with classes.",
                improved_bullet=(
                    "Architected a modular C++ game engine using object-oriented "
                    "design patterns and state management."
                ),
                reason="Highlights software architecture.",
            )
        ]

    questions = [
        InterviewQuestion(
            question=f"Sample technical question {i}?",
            focus_area="Python/ML",
            how_to_answer="Tie it back to your real project experience.",
        )
        for i in range(1, question_count + 1)
    ]

    return JobPrepPackage(
        company_name="Razorpay",
        target_role="AI/ML Intern",
        match_score=50.0,
        matched_skills=["Python", "NumPy"],
        missing_skills=["PyTorch", "SQL"],
        top_gaps=["Learn PyTorch", "Practice SQL"],
        bullet_rewrites=bullets,
        cover_letter="Paragraph 1.\n\nParagraph 2.\n\nParagraph 3.",
        interview_questions=questions,
    )


# --- 1. truncate_text ---
def test_truncate_text_keeps_short_input_unchanged():
    text = "Short job description."
    assert truncate_text(text, max_chars=100, label="JD") == text


def test_truncate_text_caps_long_input():
    long_text = "A" * 200
    result = truncate_text(long_text, max_chars=50, label="JD")
    assert result.startswith("A" * 50)
    assert "[Truncated JD at 50 characters" in result


# --- 2. invoke_with_retry ---
def test_retry_recovers_from_transient_503():
    attempts = {"count": 0}

    def flaky_call():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("503 UNAVAILABLE: temporary spike")
        return "success"

    result = invoke_with_retry(flaky_call, max_attempts=3, base_delay=0.0)
    assert result == "success"
    assert attempts["count"] == 3


def test_retry_does_not_retry_non_transient_error():
    attempts = {"count": 0}

    def bad_call():
        attempts["count"] += 1
        raise ValueError("Invalid schema argument")

    with pytest.raises(ValueError, match="Invalid schema"):
        invoke_with_retry(bad_call, max_attempts=3, base_delay=0.0)

    assert attempts["count"] == 1  # Stopped immediately on attempt 1


def test_retry_raises_after_exhausting_attempts():
    def always_rate_limited():
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    with pytest.raises(RuntimeError, match="429"):
        invoke_with_retry(always_rate_limited, max_attempts=3, base_delay=0.0)


# --- 3. audit_package ---
def test_audit_package_passes_clean_output():
    pkg = _make_package()
    warnings = audit_package(pkg, tool_context="Skills: Python, C++, NumPy.")
    assert warnings == []


def test_audit_package_catches_hallucinated_metric_and_bad_counts():
    bad_bullet = BulletRewrite(
        original_bullet="Built an ML classifier in Python.",
        improved_bullet="Boosted accuracy by 42%.",  # Too short (4 words) AND invented 42%
        reason="Added impact.",
    )
    pkg = _make_package(bullets=[bad_bullet], question_count=3)

    warnings = audit_package(pkg, tool_context="Built an ML classifier in Python.")

    assert any("Expected 5 interview questions" in w for w in warnings)
    assert any("4 words" in w for w in warnings)
    assert any("42%" in w for w in warnings)

# --- 4. format_package_markdown ---
def test_format_package_markdown_includes_all_sections():
    pkg = _make_package()
    md = format_package_markdown(pkg)

    assert "# Job Prep Package: AI/ML Intern at Razorpay" in md
    assert "## 1. ATS Skill Match & Gap Analysis" in md
    assert "## 2. Rewritten Resume Bullets" in md
    assert "## 3. Tailored Cover Letter" in md
    assert "## 4. Top 5 Likely Interview Questions" in md


def test_format_package_markdown_handles_empty_missing_skills():
    pkg = _make_package()
    pkg.missing_skills = []
    md = format_package_markdown(pkg)

    assert "- **Missing Skills:** None" in md