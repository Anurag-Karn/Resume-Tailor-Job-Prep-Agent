from pydantic import BaseModel, Field


class ResumeProfile(BaseModel):
    candidate_name: str = Field(description="Full name of the candidate.")
    education: str = Field(description="Degree, university, and graduation timeline.")
    technical_skills: list[str] = Field(
        description="Flat list of all programming languages, libraries, tools, and AI/ML skills."
    )
    projects: list[str] = Field(
        description="Short list of project titles with 1-line summaries."
    )
    experience_bullets: list[str] = Field(
        description="Exact bullet points from the candidate's experience and project sections."
    )

class BulletRewrite(BaseModel):
    original_bullet: str = Field(description="Exact original bullet point from the candidate's resume.")
    improved_bullet: str = Field(
        description="Rewritten ATS-friendly bullet (8-22 words) without fabricating skills or metrics."
    )
    reason: str = Field(description="1-sentence explanation of why this rewrite fits the target role better.")


class InterviewQuestion(BaseModel):
    question: str = Field(description="A likely technical or behavioral interview question for this role.")
    focus_area: str = Field(description="Short tag like 'Python/ML', 'System Design', or 'Behavioral'.")
    how_to_answer: str = Field(
        description="2-sentence strategy tying the answer back to the candidate's real projects or skills."
    )


class JobPrepPackage(BaseModel):
    company_name: str = Field(description="Target company name.")
    target_role: str = Field(description="Target job title or internship role.")
    match_score: float = Field(description="Exact ATS match score percentage returned by check_skill_match.")
    matched_skills: list[str] = Field(description="Skills matched between the resume and role requirements.")
    missing_skills: list[str] = Field(description="Required skills missing from the resume.")
    top_gaps: list[str] = Field(description="Top 2-3 actionable skill or project gaps to close.")
    bullet_rewrites: list[BulletRewrite] = Field(
        description="3 rewritten resume bullets tailored to the target role using only real experience."
    )
    cover_letter: str = Field(
        description="Tailored, 3-paragraph cover letter grounded strictly in the candidate's real background.3 paragraphs separated by blank lines (\\n\\n)"
    )
    interview_questions: list[InterviewQuestion] = Field(
        description="Exactly 5 likely interview questions tailored to this company, role, and resume."
    )