"""LangGraph StateGraph for three-phase MMM agent."""

from __future__ import annotations

import asyncio

from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict

# from config import MAX_OUTPUT_CHARS
from marketing_mix_agent.config import MAX_OUTPUT_CHARS
from core.bedrock import bedrock_complete, bedrock_stream
from core.dispatcher import FUNCTION_MAP, parse_dispatch, call_function, format_result
from utils.logger import log_function_calls, log_code_execution, log_code_generation_attempt
from utils.helpers import extract_code, run_code, _ensure_header
from core.prompts import interpreter_system, dispatch_system, code_gen_system, methodology_system, conversational_definition_system, conversational_analysis_system


class AgentState(TypedDict, total=False):
    """State for the three-phase agent."""
    messages: list[dict]
    user_question: str
    dispatch_response: str
    calls: list[dict]
    valid_calls: list[dict]
    special_calls: list[dict]
    raw_outcomes: list
    result_sections: list[str]
    had_error: bool
    log_entries: list[tuple[str, dict, str]]
    final_output: list[str]


# ─────────────────────────────────────────────────────────────────────────────
# Phase 1: Dispatch
# ─────────────────────────────────────────────────────────────────────────────
async def dispatch_phase(state: AgentState) -> AgentState:
    """LLM determines which functions to call."""
    messages = state.get("messages", [])
    user_question = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    recent = [m for m in messages if m["role"] != "system"][-6:]

    dispatch_messages = [{"role": "system", "content": dispatch_system()}] + recent

    try:
        dispatch_response = await bedrock_complete(dispatch_messages)
    except Exception as exc:
        dispatch_response = f"**Error during dispatch:** {exc}"

    calls = parse_dispatch(dispatch_response)

    # Validate & separate function calls
    valid_calls = [
        c for c in calls
        if isinstance(c, dict) and c.get("function") in FUNCTION_MAP
    ]
    special_calls = [
        c for c in calls
        if isinstance(c, dict) and c.get("function") in (
            "conversational", "unknown", "out_of_context", "needs_clarification",
            "custom_analysis", "run_custom_analysis"
        )
    ]

    return AgentState(
        messages=messages,
        user_question=user_question,
        dispatch_response=dispatch_response,
        calls=calls,
        valid_calls=valid_calls,
        special_calls=special_calls,
        final_output=[],
        log_entries=[],
    )


def router_dispatch(state: AgentState) -> str:
    """Route from dispatch to next phase based on function types."""
    special_calls = state.get("special_calls", [])
    valid_calls = state.get("valid_calls", [])

    # Handle special functions
    if special_calls:
        func_name = special_calls[0].get("function", "unknown")
        if func_name == "conversational":
            return "handle_conversational"
        elif func_name == "needs_clarification":
            return "handle_needs_clarification"
        elif func_name == "out_of_context":
            return "handle_out_of_context"
        elif func_name == "custom_analysis":
            return "handle_custom_analysis"
        elif func_name == "run_custom_analysis":
            return "handle_run_custom_analysis"

    # Handle function execution
    if valid_calls:
        return "execute_phase"

    # Fallback
    return "handle_no_match"


# ─────────────────────────────────────────────────────────────────────────────
# Handle: Conversational
# ─────────────────────────────────────────────────────────────────────────────
async def handle_conversational(state: AgentState) -> AgentState:
    """Handle conversational queries with intent-based routing (definition vs analysis)."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]
    special_calls = state.get("special_calls", [])
    args = special_calls[0].get("args", {}) if special_calls else {}

    # Determine intent type from args, default to "definition"
    intent = args.get("intent", "definition")

    # Select system prompt based on intent
    if intent == "analysis":
        system_prompt = conversational_analysis_system()
    else:  # "definition" or default
        system_prompt = conversational_definition_system()

    conv_parts: list[str] = await _stream_to_list(
        [{"role": "system", "content": system_prompt}] + recent
    )

    log_function_calls(user_question, [("conversational", {**args, "intent": intent}, "".join(conv_parts))])
    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=conv_parts,
        log_entries=[("conversational", {**args, "intent": intent}, "".join(conv_parts))],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: Needs Clarification
# ─────────────────────────────────────────────────────────────────────────────
async def handle_needs_clarification(state: AgentState) -> AgentState:
    """Ask for clarification."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    special_calls = state.get("special_calls", [])
    args = special_calls[0].get("args", {}) if special_calls else {}

    clarification_q = args.get("question", "Could you please clarify your question so I can give you a precise answer?")
    log_function_calls(user_question, [("needs_clarification", args, clarification_q)])

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=[clarification_q],
        log_entries=[("needs_clarification", args, clarification_q)],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: Out of Context
# ─────────────────────────────────────────────────────────────────────────────
async def handle_out_of_context(state: AgentState) -> AgentState:
    """Question is outside MMM scope."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]
    special_calls = state.get("special_calls", [])
    args = special_calls[0].get("args", {}) if special_calls else {}
    reason = args.get("reason", "")

    oc_messages = [{"role": "system", "content": interpreter_system()}]
    oc_messages += recent[:-1]
    oc_messages.append({
        "role": "user",
        "content": (
            f"The user asked: {user_question}\n\n"
            + (f"Why it is out of scope: {reason}\n\n" if reason else "")
            + "This question is outside the scope of this MMM analytics system. "
            "Politely explain that you can only help with Marketing Mix Modeling topics "
            "such as channel performance, ROI, MROI, spend analysis, sales impact, and investment recommendations. "
            "Keep the response brief and friendly."
        ),
    })

    oc_parts = await _stream_to_list(oc_messages)
    log_function_calls(user_question, [("out_of_context", args, "".join(oc_parts))])

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=oc_parts,
        log_entries=[("out_of_context", args, "".join(oc_parts))],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: Custom Analysis (explain methodology)
# ─────────────────────────────────────────────────────────────────────────────
async def handle_custom_analysis(state: AgentState) -> AgentState:
    """Explain custom analysis methodology."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]
    special_calls = state.get("special_calls", [])
    args = special_calls[0].get("args", {}) if special_calls else {}
    approach = args.get("approach", "")

    method_messages = [{"role": "system", "content": methodology_system()}]
    method_messages += recent[:-1]
    method_messages.append({
        "role": "user",
        "content": (
            f"Question: {user_question}\n"
            + (f"Intended approach: {approach}" if approach else "")
        ),
    })

    method_parts = await _stream_to_list(method_messages)
    log_function_calls(
        user_question,
        [("custom_analysis", {"approach": approach}, "".join(method_parts))],
    )

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=method_parts,
        log_entries=[("custom_analysis", {"approach": approach}, "".join(method_parts))],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: Run Custom Analysis (generate code, execute, interpret)
# ─────────────────────────────────────────────────────────────────────────────
async def handle_run_custom_analysis(state: AgentState) -> AgentState:
    """Generate code, execute, and interpret results."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]
    special_calls = state.get("special_calls", [])
    args = special_calls[0].get("args", {}) if special_calls else {}
    approach = args.get("approach", "")

    MAX_RETRIES = 2

    # Step 1: Generate Python code
    codegen_messages = [{"role": "system", "content": code_gen_system()}]
    codegen_messages += recent[:-1]
    codegen_messages.append({
        "role": "user",
        "content": (
            f"Question: {user_question}\n"
            + (f"Analytical approach: {approach}" if approach else "")
        ),
    })

    code = None
    stdout = stderr = ""
    for attempt in range(1 + MAX_RETRIES):
        raw = await bedrock_complete(codegen_messages)
        code = extract_code(raw)

        # Log the generation attempt with raw response
        log_code_generation_attempt(user_question, attempt + 1, raw, code, "")

        if not code:
            break

        code = _ensure_header(code)
        stdout, stderr = await asyncio.to_thread(run_code, code)

        if not stderr:  # success
            break

        if attempt < MAX_RETRIES:
            # Log the error for this attempt
            log_code_generation_attempt(user_question, attempt + 1, raw, code, stderr)

            codegen_messages.append({"role": "assistant", "content": raw})
            codegen_messages.append({
                "role": "user",
                "content": (
                    f"The code raised an error:\n```\n{stderr}\n```\n\n"
                    "Fix the code and return the corrected ```python ... ``` block only."
                ),
            })

    # Log code execution (final result with stdout/stderr)
    if code:
        log_code_execution(user_question, code, stdout, stderr)

    if not code:
        output = ["I wasn't able to generate code for that request. Could you rephrase or clarify what calculation you'd like me to perform?"]
        return AgentState(
            messages=messages,
            user_question=user_question,
            final_output=output,
            log_entries=[("run_custom_analysis", {"approach": approach}, output[0])],
        )

    # Step 2: Interpret the output
    output_for_interp = stdout if stdout else f"(no stdout)\nSTDERR: {stderr}"
    if len(output_for_interp) > MAX_OUTPUT_CHARS:
        output_for_interp = output_for_interp[:MAX_OUTPUT_CHARS] + "\n... [output truncated]"

    interp_messages = [{"role": "system", "content": interpreter_system()}]
    interp_messages += recent[:-1]
    interp_messages.append({
        "role": "user",
        "content": (
            f"Question: {user_question}\n\n"
            + (f"Approved approach: {approach}\n\n" if approach else "")
            + f"**Generated code**:\n```python\n{code}\n```\n\n"
            f"**Code output**:\n```\n{output_for_interp}\n```\n\n"
            "Start your response with a concise 'Methodology' section (1-2 sentences) "
            "naming the approach and formula used. Then provide the business interpretation."
        ),
    })

    interp_parts = await _stream_to_list(interp_messages)
    log_function_calls(user_question, [("run_custom_analysis", args, "".join(interp_parts))])

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=interp_parts,
        log_entries=[("run_custom_analysis", args, "".join(interp_parts))],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: No Match
# ─────────────────────────────────────────────────────────────────────────────
async def handle_no_match(state: AgentState) -> AgentState:
    """No matching function found."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]

    fallback_messages = [{"role": "system", "content": interpreter_system()}]
    fallback_messages += recent[:-1]
    fallback_messages.append({
        "role": "user",
        "content": (
            f"The user asked: {user_question}\n\n"
            "This question could not be matched to any analytics function. "
            "Politely let the user know what types of MMM questions you can help with "
            "and suggest how they might rephrase their question."
        ),
    })

    fallback_parts = await _stream_to_list(fallback_messages)
    log_function_calls(user_question, [("no_match", {}, "".join(fallback_parts))])

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=fallback_parts,
        log_entries=[("no_match", {}, "".join(fallback_parts))],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Phase 2: Execute (parallel function calls)
# ─────────────────────────────────────────────────────────────────────────────
async def execute_phase(state: AgentState) -> AgentState:
    """Execute all valid functions concurrently."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    valid_calls = state.get("valid_calls", [])

    async def _run_one(call: dict) -> tuple[str, str, str]:
        fname = call["function"]
        args = {k: v for k, v in (call.get("args") or {}).items() if v is not None}
        result = await asyncio.to_thread(call_function, fname, args)
        return fname, args, format_result(result)

    raw_outcomes = await asyncio.gather(
        *[_run_one(c) for c in valid_calls], return_exceptions=True
    )

    # Separate successes from failures
    result_sections: list[str] = []
    had_error = False
    log_entries: list[tuple[str, dict, str]] = []

    for call, outcome in zip(valid_calls, raw_outcomes):
        fname = call["function"]
        args = call.get("args") or {}

        if isinstance(outcome, Exception):
            log_entries.append((fname, args, f"ERROR: {outcome}"))
            had_error = True
        else:
            _, _, result_str = outcome
            log_entries.append((fname, args, result_str))
            if len(result_str) > MAX_OUTPUT_CHARS:
                result_str = result_str[:MAX_OUTPUT_CHARS] + "\n... [output truncated]"
            result_sections.append(f"### {fname}\n{result_str}")

    # Log all calls
    log_function_calls(user_question, log_entries)

    return AgentState(
        messages=messages,
        user_question=user_question,
        result_sections=result_sections,
        had_error=had_error,
        final_output=[],
    )


def router_execute(state: AgentState) -> str:
    """Route from execute to interpret or fallback."""
    result_sections = state.get("result_sections", [])
    return "interpret_phase" if result_sections else "handle_all_failed"


# ─────────────────────────────────────────────────────────────────────────────
# Phase 3: Interpret (stream final answer)
# ─────────────────────────────────────────────────────────────────────────────
async def interpret_phase(state: AgentState) -> AgentState:
    """Combine results and stream unified business answer."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    result_sections = state.get("result_sections", [])

    combined = "\n\n".join(result_sections)
    interp_messages = [{"role": "system", "content": interpreter_system()}]
    recent = [m for m in messages if m["role"] != "system"]
    interp_messages += recent[:-1] if recent else []
    interp_messages.append({
        "role": "user",
        "content": (
            f"Question: {user_question}\n\n"
            f"Data analysis output:\n```\n{combined}\n```\n\n"
            "Translate these results into a clear, unified business answer."
        ),
    })

    interp_parts = await _stream_to_list(interp_messages)

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=interp_parts,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Handle: All Functions Failed
# ─────────────────────────────────────────────────────────────────────────────
async def handle_all_failed(state: AgentState) -> AgentState:
    """Handle case where all functions failed."""
    messages = state.get("messages", [])
    user_question = state.get("user_question", "")
    recent = [m for m in messages if m["role"] != "system"][-6:]

    failed_messages = [{"role": "system", "content": interpreter_system()}]
    failed_messages += recent[:-1]
    failed_messages.append({
        "role": "user",
        "content": (
            f"The user asked: {user_question}\n\n"
            "All analytics functions returned errors. Explain what went wrong in plain terms "
            "and suggest how the user might rephrase or adjust their question to get a valid result."
        ),
    })

    failed_parts = await _stream_to_list(failed_messages)

    return AgentState(
        messages=messages,
        user_question=user_question,
        final_output=failed_parts,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Helper: Collect stream tokens into a list
# ─────────────────────────────────────────────────────────────────────────────
async def _stream_to_list(messages: list[dict]) -> list[str]:
    """Stream a Bedrock response and return all tokens as a list."""
    parts: list[str] = []
    async for token in bedrock_stream(messages):
        parts.append(token)
    return parts


# ─────────────────────────────────────────────────────────────────────────────
# Build the StateGraph
# ─────────────────────────────────────────────────────────────────────────────
def build_graph() -> StateGraph:
    """Build and return the complete StateGraph."""
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("dispatch", dispatch_phase)
    graph.add_node("handle_conversational", handle_conversational)
    graph.add_node("handle_needs_clarification", handle_needs_clarification)
    graph.add_node("handle_out_of_context", handle_out_of_context)
    graph.add_node("handle_custom_analysis", handle_custom_analysis)
    graph.add_node("handle_run_custom_analysis", handle_run_custom_analysis)
    graph.add_node("handle_no_match", handle_no_match)
    graph.add_node("execute_phase", execute_phase)
    graph.add_node("interpret_phase", interpret_phase)
    graph.add_node("handle_all_failed", handle_all_failed)

    # Add edges
    graph.add_conditional_edges("dispatch", router_dispatch)

    graph.add_edge("handle_conversational", END)
    graph.add_edge("handle_needs_clarification", END)
    graph.add_edge("handle_out_of_context", END)
    graph.add_edge("handle_custom_analysis", END)
    graph.add_edge("handle_run_custom_analysis", END)
    graph.add_edge("handle_no_match", END)

    graph.add_conditional_edges("execute_phase", router_execute)
    graph.add_edge("interpret_phase", END)
    graph.add_edge("handle_all_failed", END)

    # Set entry point
    graph.set_entry_point("dispatch")

    return graph


# Compile the graph
agent_graph = build_graph().compile()
