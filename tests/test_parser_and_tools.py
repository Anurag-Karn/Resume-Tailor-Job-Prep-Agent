from src.parser import clean_text, read_resume_pdf
from src.tools import check_bullet_length, check_skill_match


# --- 1. clean_text & read_resume_pdf ---
def test_clean_text_normalizes_whitespace():
    raw = "  Python   and\t\tSQL  \n\n\n   Git   "
    assert clean_text(raw) == "Python and SQL\nGit"


def test_read_resume_pdf_missing_file():
    result = read_resume_pdf("does_not_exist_12345.pdf")
    assert result["ok"] is False
    assert "not found" in result["error"].lower()


def test_read_resume_pdf_rejects_non_pdf(tmp_path):
    txt_file = tmp_path / "resume.txt"
    txt_file.write_text("Not a PDF", encoding="utf-8")

    result = read_resume_pdf(str(txt_file))
    assert result["ok"] is False
    assert ".pdf" in result["error"].lower()


def test_read_resume_pdf_handles_corrupted_pdf(tmp_path):
    fake_pdf = tmp_path / "broken.pdf"
    fake_pdf.write_bytes(b"this is definitely not valid pdf bytes")

    result = read_resume_pdf(str(fake_pdf))
    assert result["ok"] is False
    assert "error" in result


# --- 2. check_skill_match ---
def test_skill_match_is_case_insensitive():
    result = check_skill_match.invoke({
        "candidate_skills": ["python", "SQL", "git"],
        "required_skills": ["Python", "sql", "Docker", "AWS"],
    })
    assert result["match_score"] == 50.0
    assert result["matched_skills"] == ["Python", "sql"]
    assert result["missing_skills"] == ["Docker", "AWS"]


def test_skill_match_handles_empty_required_list():
    result = check_skill_match.invoke({
        "candidate_skills": ["Python"],
        "required_skills": [],
    })
    assert result["match_score"] == 0.0
    assert result["matched_skills"] == []
    assert result["missing_skills"] == []


# --- 3. check_bullet_length (boundary values: 7, 8, 22, 23 words) ---
def test_bullet_length_boundaries():
    short_res = check_bullet_length.invoke({"bullet": " ".join(["word"] * 7)})
    min_ok = check_bullet_length.invoke({"bullet": " ".join(["word"] * 8)})
    max_ok = check_bullet_length.invoke({"bullet": " ".join(["word"] * 22)})
    long_res = check_bullet_length.invoke({"bullet": " ".join(["word"] * 23)})

    assert "Too short" in short_res["status"]
    assert min_ok["status"] == "Good length"
    assert max_ok["status"] == "Good length"
    assert "Too long" in long_res["status"]