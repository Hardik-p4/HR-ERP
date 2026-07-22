import logging
import json
from typing import Dict, Any, List, Optional, Sequence
from typing_extensions import Annotated, TypedDict
from uuid import UUID

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_openai import ChatOpenAI

from app.config.settings import settings
from app.ai.memory.qdrant_memory import qdrant_memory
from app.database.models.auth import Employee
from app.security.context import current_user_ctx

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 1. State Schema
# ---------------------------------------------------------
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    organization_id: str
    actor_id: str
    past_memories: List[str]


# ---------------------------------------------------------
# 2. Service Tools (Clean Architecture - Services Only)
# ---------------------------------------------------------
@tool
def list_departments(organization_id: str, actor_id: str) -> str:
    """Lists all departments in the specified organization."""
    try:
        from app.services.stubs import department_service
        from app.utils.query import QueryParams
        res = department_service.list(UUID(organization_id), QueryParams(limit=100))
        items = res.get("items", [])
        if not items:
            return "No departments found for this organization."
        dept_info = [f"Name: {d['name']}, ID: {d['id']}, Manager ID: {d.get('manager_id')}" for d in items]
        return f"Found {len(items)} department(s):\n" + "\n".join(dept_info)
    except Exception as e:
        return f"Failed to list departments: {e}"


@tool
def list_employees(organization_id: str, actor_id: str) -> str:
    """Lists all active employees in the specified organization."""
    try:
        from app.services.stubs import employee_service
        from app.utils.query import QueryParams
        res = employee_service.list(UUID(organization_id), QueryParams(limit=100))
        items = res.get("items", [])
        if not items:
            return "No employees found for this organization."
        emp_info = [
            f"Name: {e.get('first_name', '')} {e.get('last_name', '')}, Email: {e.get('email', '')}, ID: {e.get('id')}, "
            f"Department ID: {e.get('department_id')}, Designation ID: {e.get('designation_id')}"
            for e in items
        ]
        return f"Found {len(items)} employee(s):\n" + "\n".join(emp_info)
    except Exception as e:
        return f"Failed to list employees: {e}"


@tool
def get_leave_balances(organization_id: str, actor_id: str) -> str:
    """Gets leave balance and leave request records for the active employee."""
    try:
        from app.services.stubs import leave_service
        from app.utils.query import QueryParams
        res = leave_service.list(UUID(organization_id), QueryParams(limit=100))
        items = [l for l in res.get("items", []) if str(l.get("employee_id")) == actor_id]
        return f"Leave records ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to retrieve leave balances: {e}"


@tool
def list_attendances(organization_id: str, actor_id: str) -> str:
    """Gets attendance records for the requesting employee."""
    try:
        from app.services.stubs import attendance_service
        from app.utils.query import QueryParams
        res = attendance_service.list(UUID(organization_id), QueryParams(limit=100))
        items = [a for a in res.get("items", []) if str(a.get("employee_id")) == actor_id]
        return f"Attendance records ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to list attendances: {e}"


@tool
def get_salary_structure(target_employee_id: str, organization_id: str, actor_id: str) -> str:
    """Looks up salary structure for a specified employee. Access is restricted by RLS rules (non-admins can only view their own salary)."""
    try:
        from app.services.stubs import hr_salary_structure_service
        struct = hr_salary_structure_service.get_by_employee_id(UUID(target_employee_id), UUID(organization_id), UUID(actor_id))
        if not struct:
            return "Access denied or no salary structure found for the requested employee."
        return f"Salary Structure details: {json.dumps(struct)}"
    except Exception as e:
        return f"Failed to retrieve salary structure: {e}"


@tool
def get_loa_cases(organization_id: str, actor_id: str) -> str:
    """Retrieves Leave of Absence cases for the active employee."""
    try:
        from app.services.stubs import hr_loa_case_service
        from app.utils.query import QueryParams
        res = hr_loa_case_service.list(UUID(organization_id), QueryParams(limit=100))
        items = [c for c in res.get("items", []) if str(c.get("employee_id")) == actor_id]
        return f"LOA Cases ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to retrieve LOA cases: {e}"


@tool
def list_document_expiries(organization_id: str, actor_id: str) -> str:
    """Retrieves document expiry alerts in the organization."""
    try:
        from app.services.stubs import hr_document_expiry_alert_service
        from app.utils.query import QueryParams
        res = hr_document_expiry_alert_service.list(UUID(organization_id), QueryParams(limit=100))
        items = res.get("items", [])
        return f"Document Expiry Alerts ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to list document expiries: {e}"


@tool
def list_job_postings(organization_id: str, actor_id: str) -> str:
    """Lists active recruitment job postings in the organization."""
    try:
        from app.services.stubs import hr_job_posting_service
        from app.utils.query import QueryParams
        res = hr_job_posting_service.list(UUID(organization_id), QueryParams(limit=100))
        items = res.get("items", [])
        return f"Active Job Postings ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to list job postings: {e}"


@tool
def get_performance_goals(organization_id: str, actor_id: str) -> str:
    """Retrieves performance goals for the active employee."""
    try:
        from app.services.stubs import hr_goal_service
        from app.utils.query import QueryParams
        res = hr_goal_service.list(UUID(organization_id), QueryParams(limit=100))
        items = [g for g in res.get("items", []) if str(g.get("employee_id")) == actor_id]
        return f"Performance Goals ({len(items)} found): " + json.dumps(items)
    except Exception as e:
        return f"Failed to retrieve performance goals: {e}"


TOOLS = [
    list_departments,
    list_employees,
    get_leave_balances,
    list_attendances,
    get_salary_structure,
    get_loa_cases,
    list_document_expiries,
    list_job_postings,
    get_performance_goals
]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}


# ---------------------------------------------------------
# 3. LangGraph Nodes & Edges
# ---------------------------------------------------------
def reason_node(state: AgentState) -> Dict[str, Any]:
    """Reasoning node that calls ChatOpenAI with system context, long-term memory, and message history."""
    api_key = settings.LITELLM_API_KEY or settings.OPENAI_API_KEY
    if not api_key:
        return {
            "messages": [
                AIMessage(
                    content="API key is not configured (LITELLM_API_KEY / OPENAI_API_KEY). "
                    "Cannot process query with LLM reasoning."
                )
            ]
        }

    model_name = settings.LITELLM_MODEL_NAME or settings.OPENAI_MODEL_NAME or "azure_ai/kimi-k2.6"
    base_url = settings.LITELLM_BASE_URL or settings.OPENAI_API_BASE

    kwargs: Dict[str, Any] = {
        "model": model_name,
        "temperature": 0,
        "api_key": api_key,
    }
    if base_url:
        kwargs["base_url"] = base_url

    llm = ChatOpenAI(**kwargs).bind_tools(TOOLS)

    past_mem_str = ""
    if state.get("past_memories"):
        past_mem_str = (
            "\n\nRelevant Historical Context (Long-Term Semantic Memory from past sessions):\n"
            + "\n".join([f"- {m}" for m in state["past_memories"]])
        )

    sys_msg = SystemMessage(
        content=(
            "You are Aegra, the AI assistant for Eerly HR ERP.\n"
            f"Active Organization ID: {state['organization_id']}\n"
            f"Active User/Actor ID: {state['actor_id']}\n"
            "Guidelines:\n"
            "- Always pass organization_id and actor_id to tool calls.\n"
            "- Enforce strict tenant boundaries and user confidentiality.\n"
            "- Utilize long-term memory context to answer recall questions across separate sessions."
            f"{past_mem_str}"
        )
    )

    full_messages = [sys_msg] + list(state["messages"])
    response = llm.invoke(full_messages)
    return {"messages": [response]}


def tools_node(state: AgentState) -> Dict[str, Any]:
    """Tool execution node that executes tool calls generated by the LLM."""
    last_msg = state["messages"][-1]
    tool_outputs = []

    if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
        for tc in last_msg.tool_calls:
            tname = tc["name"]
            args = dict(tc["args"])
            # Enforce active user's organization_id and actor_id to preserve tenant isolation
            args["organization_id"] = state["organization_id"]
            if "actor_id" in args or "actor_id" in getattr(TOOLS_BY_NAME.get(tname), "args", {}):
                args["actor_id"] = state["actor_id"]

            tool_func = TOOLS_BY_NAME.get(tname)
            if tool_func:
                output = tool_func.invoke(args)
            else:
                output = f"Unknown tool: {tname}"

            tool_outputs.append(
                ToolMessage(
                    content=str(output),
                    tool_call_id=tc["id"]
                )
            )

    return {"messages": tool_outputs}


def should_continue(state: AgentState) -> str:
    """Conditional edge routing to tools or END."""
    last_msg = state["messages"][-1]
    if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
        return "tools"
    return END


# ---------------------------------------------------------
# 4. StateGraph Assembly & Compilation
# ---------------------------------------------------------
builder = StateGraph(AgentState)  # type: ignore[arg-type]
builder.add_node("agent", reason_node)
builder.add_node("tools", tools_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", should_continue, ["tools", END])
builder.add_edge("tools", "agent")

compiled_graph = builder.compile()


# ---------------------------------------------------------
# 5. AegraAgent Interface Class
# ---------------------------------------------------------
class AegraAgent:
    """LangGraph ReAct Agent orchestrating conversational HR workflows."""

    def process_query(
        self,
        query: str,
        current_user: Employee,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        logger.info(f"Aegra LangGraph Agent processing query: '{query}' for user {current_user.email}")

        # Set security context for RLS filters during service calls
        current_user_ctx.set(current_user)

        if not current_user.organization_id:
            raise ValueError("User must belong to an organization")

        org_id_str = str(current_user.organization_id)
        user_id_str = str(current_user.id)

        # 0. Privacy Intercept check for sensitive keywords
        query_lower = query.lower()
        sensitive_keywords = [
            "medical", "health case", "rehabilitation", "rehab", "return to work",
            "rtw plan", "eap", "grievance", "disciplinary", "investigation",
            "whistleblower", "incident report", "posh", "complaint", "breach", "occupational health"
        ]
        if any(kw in query_lower for kw in sensitive_keywords):
            from app.services.stubs import hr_helpdesk_ticket_service
            ticket_data = {
                "employee_id": str(current_user.id),
                "category": "Restricted Data Inquiry",
                "question": query,
                "agent_response": "I cannot assist with restricted-tier medical, EAP, or employee relations data. Escalating to HR.",
                "status": "Escalated"
            }
            result = hr_helpdesk_ticket_service.create(current_user.organization_id, ticket_data, current_user.id)
            return {
                "query": query,
                "intent": "helpdesk_ticket_create",
                "entities": {"category": "Restricted Data Inquiry", "question": query},
                "status": "Access denied: Aegra cannot assist with restricted-tier medical or employee relations data. A helpdesk ticket has been created and escalated to HR.",
                "response_data": result,
                "history": [],
                "past_memories_found": []
            }

        # 1. Search long-term semantic memory (Qdrant) scoped by organization_id AND employee_id
        past_memories = qdrant_memory.search_memory(
            query_vector=None,
            organization_id=org_id_str,
            employee_id=user_id_str,
            text=query
        )

        # 2. Build input messages from short-term conversation history
        messages: List[BaseMessage] = []
        if conversation_history:
            for turn in conversation_history:
                role = turn.get("role")
                content = turn.get("content", "")
                if role == "user":
                    messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=query))

        # 3. Invoke LangGraph execution loop
        initial_state: AgentState = {
            "messages": messages,
            "organization_id": org_id_str,
            "actor_id": user_id_str,
            "past_memories": [m["text"] for m in past_memories if m.get("text")]
        }

        final_state = compiled_graph.invoke(initial_state)
        last_response_msg = final_state["messages"][-1]
        response_text = last_response_msg.content if hasattr(last_response_msg, "content") else str(last_response_msg)

        # 4. Save turn to Qdrant semantic memory (scoped by organization_id AND employee_id)
        qdrant_memory.add_memory(
            session_id=f"session_{user_id_str}",
            text=f"User asked: '{query}' -> Agent answered: '{response_text}'",
            vector=None,
            organization_id=org_id_str,
            employee_id=user_id_str
        )

        # 5. Build serializable history for multi-turn REST client responses
        updated_history = []
        for m in final_state["messages"]:
            if isinstance(m, HumanMessage):
                updated_history.append({"role": "user", "content": m.content})
            elif isinstance(m, AIMessage) and m.content:
                updated_history.append({"role": "assistant", "content": m.content})

        return {
            "query": query,
            "status": "Success",
            "response_data": response_text,
            "history": updated_history,
            "past_memories_found": [m["text"] for m in past_memories if m.get("text")]
        }


aegra_agent = AegraAgent()
