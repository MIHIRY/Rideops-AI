"""AI Agent for NYC taxi demand analysis.

Uses the standard Anthropic Python SDK with tool-use to answer
natural language questions about taxi demand, forecasts, anomalies,
and congestion pricing comparisons.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from agent.config import MAX_TURNS, MODEL, PROMPTS_DIR
from agent.tools import TOOL_DEFINITIONS, execute_tool

# Load .env from project root (after imports, before any API calls)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass
class AgentResponse:
    """Response from the agent."""

    text: str
    charts: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    error: str | None = None


def _load_system_prompt() -> str:
    """Load the system prompt from file."""
    prompt_path = PROMPTS_DIR / "system_prompt.txt"
    return prompt_path.read_text(encoding="utf-8")


def run_agent(
    user_message: str,
    conversation_history: list | None = None,
    api_key: str | None = None,
) -> AgentResponse:
    """Run the agent on a user message.

    Args:
        user_message: The user's question or request.
        conversation_history: Optional list of prior messages for multi-turn chat.
            Each message is a dict with "role" and "content" keys.
        api_key: Optional Anthropic API key. If None, uses ANTHROPIC_API_KEY env var.

    Returns:
        AgentResponse with text, charts, tool call log, and optional error.
    """
    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = _load_system_prompt()

    # Build message list
    messages = list(conversation_history or [])
    messages.append({"role": "user", "content": user_message})

    charts = []
    tool_call_log = []

    for turn in range(MAX_TURNS):
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=system_prompt,
                tools=TOOL_DEFINITIONS,
                messages=messages,
            )
        except anthropic.APIError as e:
            return AgentResponse(text="", error=f"API error: {e}")

        # Process response content blocks
        text_parts = []
        tool_use_blocks = []

        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_use_blocks.append(block)

        # If no tool calls, we're done — return the text
        if not tool_use_blocks:
            return AgentResponse(
                text="\n".join(text_parts),
                charts=charts,
                tool_calls=tool_call_log,
            )

        # Append assistant message with all content blocks
        messages.append({"role": "assistant", "content": response.content})

        # Execute each tool call and collect results
        tool_results = []
        for tool_block in tool_use_blocks:
            tool_name = tool_block.name
            tool_input = tool_block.input

            # Log the tool call
            tool_call_log.append(
                {
                    "tool": tool_name,
                    "input": tool_input,
                    "turn": turn + 1,
                }
            )

            # Execute
            result_str = execute_tool(tool_name, tool_input)

            # Extract charts from create_chart results
            if tool_name == "create_chart":
                try:
                    result_data = json.loads(result_str)
                    if "chart" in result_data:
                        charts.append(result_data["chart"])
                except json.JSONDecodeError:
                    pass

            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result_str,
                }
            )

        # Send tool results back
        messages.append({"role": "user", "content": tool_results})

    # Hit max turns
    return AgentResponse(
        text="I reached the maximum number of analysis steps. Here's what I found so far.",
        charts=charts,
        tool_calls=tool_call_log,
        error="Max turns reached",
    )


if __name__ == "__main__":
    import io
    import sys

    # Fix Windows console encoding for Unicode output
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = "What are the top 5 busiest taxi zones by total trips in 2025?"

    print(f"Question: {question}\n")
    result = run_agent(question)

    if result.error:
        print(f"Error: {result.error}")

    print(result.text)

    if result.tool_calls:
        print(f"\n--- Tool calls: {len(result.tool_calls)} ---")
        for tc in result.tool_calls:
            detail = tc["input"].get("purpose", tc["input"].get("title", ""))
            print(f"  [{tc['turn']}] {tc['tool']}: {detail}")

    if result.charts:
        print(f"\n--- Charts generated: {len(result.charts)} ---")
