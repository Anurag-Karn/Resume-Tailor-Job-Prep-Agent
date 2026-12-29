import re
from pathlib import Path

from src.agent import run_agent_turn, run_job_prep


def read_multiline_input(prompt_msg: str) -> str:
    """Reads multi-line pasted text until the user enters 'END' on its own line."""
    print(prompt_msg)
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def make_slug(text: str) -> str:
    """Turns 'Razorpay AI/ML Intern' into 'razorpay_ai_ml_intern' for safe IDs/filenames."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def get_valid_pdf_path() -> str:
    """Prompts for a PDF path (defaulting to sample_resume.pdf) and validates it locally."""
    while True:
        raw = input("Resume PDF path [press Enter for 'sample_resume.pdf']: ").strip()
        pdf_path = raw if raw else "sample_resume.pdf"
        path = Path(pdf_path)

        if path.is_file() and path.suffix.lower() == ".pdf":
            return str(path)
        print(f"  -> Could not find a valid .pdf file at '{pdf_path}'. Please try again.")


def main():
    print("=== Resume Tailor & Job Prep Agent ===\n")

    # 1. Guided inputs
    resume_path = get_valid_pdf_path()
    company = input("Target Company (e.g., Razorpay, Visa): ").strip()
    role = input("Target Role (e.g., AI/ML Intern, SDE Intern): ").strip()

    if not company or not role:
        print("Company and Role are required. Exiting.")
        return

    job_description = read_multiline_input(
        "\nPaste the Job Description below (or leave blank to let the agent search the web).\n"
        "Type 'END' on a new line and press Enter when done:"
    )

    thread_id = make_slug(f"{company}_{role}")
    print(f"\n>>> Starting analysis for {role} at {company} (session: {thread_id})...\n")

    # 2. Generate the full 4-part package
    report = run_job_prep(
        resume_path=resume_path,
        company=company,
        role=role,
        job_description=job_description,
        thread_id=thread_id,
    )
    print("\n" + "=" * 60)
    print(report)
    print("=" * 60)

    # 3. Follow-up chat loop on the same memory thread
    print("\nFollow-up mode active! Ask to tweak anything, type ('/save') to save the report, or type 'exit' to quit.")
    while True:
        user_input = input("\nYou: ").strip()
        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            print("Goodbye! Good luck with your applications.")
            break

        if user_input.lower().startswith("/save"):
            output_dir = Path("outputs")
            output_dir.mkdir(exist_ok=True)
    
            file_path = output_dir/f"{thread_id}_prep.md"
            file_path.write_text(report,encoding = "utf-8")
    
            print(f"Report successfully saved to '{file_path}'.")
            continue


        reply = run_agent_turn(user_input, thread_id=thread_id, generate_package=False)
        print(f"\nAgent:\n{reply}")


if __name__ == "__main__":
    main()