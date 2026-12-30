from ddgs import DDGS
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from pathlib import Path

from src.parser import read_resume_pdf
from src.schemas import ResumeProfile
from src.guardrails import MAX_SEARCH_CHARS, truncate_text, invoke_with_retry

load_dotenv()

_extractor_llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
_structured_resume_llm = _extractor_llm.with_structured_output(ResumeProfile)


@tool
def parse_resume_pdf(file_path: str) -> dict:
    """Reads a PDF resume from disk and extracts structured skills, education, projects, and bullets.

    Args:
        file_path: Path to the PDF resume file (e.g., 'sample_resume.pdf').
    """
    print(f"\n>>> [TOOL] parse_resume_pdf({file_path!r})")
    pdf_result = read_resume_pdf(file_path)

    if not pdf_result["ok"]:
        return {"error": pdf_result["error"]}

    try:
        profile: ResumeProfile = invoke_with_retry(_structured_resume_llm.invoke,
            f"Extract the candidate's structured profile from this resume text:\n\n{pdf_result['text']}"
        )
        return profile.model_dump()
    except Exception as e:
        return {"error": f"Failed to structure resume: {e}"}


@tool
def search_web(query: str) -> str:
    """Searches the live web for up-to-date information about companies, roles, or tech stacks.

    Args:
        query: Focused search query string.
    """
    print(f"\n>>> [TOOL] search_web({query!r})")
    try:
        results = DDGS().text(query, max_results=3)
        if not results:
            return "No search results found."
        raw_output = "\n".join(
            f"- {r.get('title', 'No title')}: {r.get('body', '')}" for r in results
        )
        return truncate_text(raw_output, max_chars = MAX_SEARCH_CHARS, label = "search_web")
    except Exception as e:
        return f"Search failed: {e}"


@tool
def check_skill_match(candidate_skills: list[str], required_skills: list[str]) -> dict:
    """Calculates exact ATS skill match percentage and lists matched and missing skills.

    Args:
        candidate_skills: List of skills on the candidate's resume.
        required_skills: List of skills required by the job description.
    """
    print("\n>>> [TOOL] check_skill_match")
    candidate_lower = [s.lower() for s in candidate_skills]
    matched = [s for s in required_skills if s.lower() in candidate_lower]
    missing = [s for s in required_skills if s.lower() not in candidate_lower]

    try:
        score = round((len(matched) / len(required_skills)) * 100, 1)
    except ZeroDivisionError:
        score = 0.0

    return {"matched_skills": matched, "missing_skills": missing, "match_score": score}


@tool
def check_bullet_length(bullet: str) -> dict:
    """Checks whether a resume bullet point has an optimal word count (8 to 22 words).

    Args:
        bullet: The resume bullet point string to evaluate.
    """
    print("\n>>> [TOOL] check_bullet_length")
    word_count = len(bullet.split())
    if word_count < 8:
        status = "Too short - add more impact or context"
    elif word_count <= 22:
        status = "Good length"
    else:
        status = "Too long - trim for readability"
    return {"word_count": word_count, "status": status}

@tool
def save_markdown_report(filename: str,content: str)->str:
    """Saves a tailored resume analysis, cover letter, or interview prep report as a markdown file
    
    Args: 
    filename: Desired filename to save the file(eg: 'visa_prep.md')
    content: Full markdown text to save into the file

    """
    print(f"\n>>> [TOOL] save_markdown_report({filename!r})")
    try:
        output_dir = Path("outputs")
        output_dir.mkdir(exist_ok = True)

        safe_name = Path(filename).name
        if not safe_name.endswith(".md"):
            safe_name += ".md"

        file_path = output_dir/safe_name
        file_path.write_text(content,encoding = "utf-8")

        return f"Report successfully saved to '{file_path}'."

    except Exception as e:
        return f"Failed to save report: {e}"



ALL_TOOLS = [
    parse_resume_pdf,
    search_web,
    check_skill_match,
    check_bullet_length,
    save_markdown_report,
    ]