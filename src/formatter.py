from src.schemas import JobPrepPackage


def format_package_markdown(pkg: JobPrepPackage) -> str:
    """Renders a structured JobPrepPackage into a clean, readable Markdown report."""
    matched = ", ".join(pkg.matched_skills) if pkg.matched_skills else "None"
    missing = ", ".join(pkg.missing_skills) if pkg.missing_skills else "None"

    lines = [
        f"# Job Prep Package: {pkg.target_role} at {pkg.company_name}",
        "",
        "## 1. ATS Skill Match & Gap Analysis",
        f"- **ATS Match Score:** {pkg.match_score}%",
        f"- **Matched Skills:** {matched}",
        f"- **Missing Skills:** {missing}",
        "",
        "### Top Actionable Gaps",
    ]

    for i, gap in enumerate(pkg.top_gaps, start=1):
        lines.append(f"{i}. {gap}")

    lines.extend(["", "## 2. Rewritten Resume Bullets"])
    for i, item in enumerate(pkg.bullet_rewrites, start=1):
        lines.extend([
            f"### Bullet {i}",
            f"- **Original:** {item.original_bullet}",
            f"- **Improved:** {item.improved_bullet}",
            f"- **Why it works:** {item.reason}",
            "",
        ])

    lines.extend([
        "## 3. Tailored Cover Letter",
        pkg.cover_letter,
        "",
        "## 4. Top 5 Likely Interview Questions",
    ])

    for i, q in enumerate(pkg.interview_questions, start=1):
        lines.extend([
            f"{i}. **[{q.focus_area}] {q.question}**",
            f"   - *How to answer:* {q.how_to_answer}",
        ])

    return "\n".join(lines)