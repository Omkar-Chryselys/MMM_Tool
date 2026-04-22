from __future__ import annotations

from typing import AsyncGenerator

from core.graph import agent_graph


async def agent_stream(messages: list[dict]) -> AsyncGenerator[str, None]:
    """
    Delegate to LangGraph three-phase agent (dispatch → execute → interpret).
    Yields tokens from final_output state field.
    """
    result = await agent_graph.ainvoke({"messages": messages})
    for token in result.get("final_output", []):
        yield token
