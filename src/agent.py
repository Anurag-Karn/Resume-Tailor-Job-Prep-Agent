from datetime import date
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from src.formatter import format_package_markdown
from src.schemas import JobPrepPackage
from src.tools import ALL_TOOLS
from src.guardrails import MAX_JD_CHARS, audit_package, invoke_with_retry, truncate_text

load_dotenv()


class AgentState(MessagesState):
    generate_package: bool
    prep_package: dict | None


def _build_writer_context(messages) -> str:
    """Collects readable text from conversation history and tool outputs for the writer node."""
    parts = []
    for msg in messages:
        text = msg.text if hasattr(msg, "text") else str(msg.content)
        if text and text.strip():
            parts.append(f"[{msg.type.upper()}]\n{text}")
    return "\n\n".join(parts)


def build_agent(model_name: str = "gemini-3.5-flash-lite"):
    """Compiles and returns the multi-node LangGraph Resume Tailor & Job Prep Agent."""
    llm = ChatGoogleGenerativeAI(
        model=model_name,
        timeout = 30,
        max_output_tokens = 2048,    
    )
    
    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    writer_llm = llm.with_structured_output(JobPrepPackage)

    system_prompt = SystemMessage(
        content=(
            f"You are an expert Resume Tailor & Job Prep Agent. Today's date is {date.today()}.\n"
            "Workflow:\n"
            "1. When given a PDF path, call parse_resume_pdf first to read the candidate's real skills and bullets.\n"
            "2. Use search_web to research target companies, tech stacks, or role expectations (max 2 focused searches; do not repeat queries).\n"
            "3. Always use check_skill_match for exact ATS scores. If checking multiple bullets with check_bullet_length, call them in parallel in a single turn.\n"
            "4. ONLY call save_markdown_report when the user explicitly asks to save a file.\n"
            "5. Never fabricate skills, metrics, projects, or work experience."
        )
    )

    def agent_node(state: AgentState):

        response =  invoke_with_retry(llm_with_tools.invoke,[system_prompt] + state["messages"])

        return {"messages": [response]}

    def writer_node(state: AgentState):
        print("\n>>> [NODE] writer_node generating structured JobPrepPackage...")
        context = _build_writer_context(state["messages"])
        writer_prompt = (
            f"Today's date is {date.today()}.\n"
            "Using ONLY the verified resume data, company research, and exact ATS match score below, "
            "produce the complete JobPrepPackage.\n"
            "Rules:\n"
            "- Never invent skills, metrics, or work experience the candidate does not have.\n"
            "- Keep rewritten bullets between 8 and 22 words.\n"
            "- Write a concise, authentic 3-paragraph cover letter.\n"
            "- Provide exactly 5 likely interview questions.\n\n"
            f"=== GATHERED CONTEXT ===\n{context}"
        )
        try:
            package: JobPrepPackage = invoke_with_retry(writer_llm.invoke,writer_prompt)
            markdown_report = format_package_markdown(package)

            tool_context = "\n".join(
                str(m.content)
                for m in state["messages"]
                if getattr(m,"type","") == "tool"
            )

            warnings = audit_package(package,tool_context)

            if warnings:
                print(f">>> [GUARDRAIL WARNINGS] {len(warnings)} issue(s) flagged.")
                warning_block = "\n\n---\n### Guardrail Audit Notes\n" + "\n".join(
                    f"- {w}" for w in warnings
                )
                markdown_report += warning_block
            else:
                print(">>> [GUARDRAIL OK] Package passed all audit checks.")

            return {
                "messages": [AIMessage(content=markdown_report)],
                "prep_package": package.model_dump(),
                "generate_package": False,
            }
        except Exception as e:
            print(f">>> [WRITER ERROR] {e}")
            return {
                "messages": [AIMessage(content=f"[ERROR] Failed to generate structured package: {e}")],
                "generate_package": False,
            }

    def router(state: AgentState):
        last_msg = state["messages"][-1]
        if last_msg.tool_calls:
            print(f">>> [ROUTER] {len(last_msg.tool_calls)} tool call(s) -> 'tools'")
            return "tools"
        if state.get("generate_package", False):
            print(">>> [ROUTER] Research complete -> 'writer'")
            return "writer"
        print(">>> [ROUTER] No tool calls -> END")
        return END

    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(ALL_TOOLS, handle_tool_errors=True))
    builder.add_node("writer", writer_node)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", router, ["tools", "writer", END])
    builder.add_edge("tools", "agent")
    builder.add_edge("writer", END)

    return builder.compile(checkpointer=MemorySaver())


agent_app = build_agent()


def run_agent_turn(
    prompt: str,
    thread_id: str = "default-session",
    generate_package: bool = False,
    recursion_limit: int = 24,
) -> str:
    """Runs a single conversational turn and returns the agent's text response."""
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": recursion_limit,
    }
    try:
        result = agent_app.invoke(
            {
                "messages": [HumanMessage(content=prompt)],
                "generate_package": generate_package,
            },
            config=config,
        )
        return result["messages"][-1].text
    except GraphRecursionError:
        return f"[GUARDRAIL] Stopped '{thread_id}': hit recursion_limit={recursion_limit}."
    except Exception as e:
        return f"[ERROR] Agent run failed: {e}"
    

def run_job_prep(
    resume_path: str,
    company: str,
    role: str,
    job_description: str = "",
    thread_id: str = "prep-session",
) -> str:
    """Runs the full end-to-end 4-part Job Prep workflow for a specific application."""
    if job_description.strip():

        safe_jd = truncate_text(
            job_description,max_chars=MAX_JD_CHARS, label = "Job Description"
        )
        
        jd_block = (
            f"Here is the exact Job Description provided by the user:\n"
            f"\"\"\"\n{safe_jd}\n\"\"\"\n"
            "Extract required skills directly from this Job Description, and use search_web "
            "only once to gather brief context on the company's products or engineering culture."
        )
    else:
        jd_block = (
            "No Job Description was pasted. Use search_web (max 2 focused searches) "
            f"to find typical requirements and tech stack for a {role} role at {company}."
        )

    prompt = (
        f"Read my resume from '{resume_path}'.\n"
        f"I am applying for the '{role}' position at '{company}'.\n"
        f"{jd_block}\n"
        "Run check_skill_match for my exact ATS score, audit my key resume bullets with "
        "check_bullet_length (in parallel), and prepare my full application package."
    )

    return run_agent_turn(
        prompt=prompt,
        thread_id=thread_id,
        recursion_limit=24,
        generate_package=True,
    )

