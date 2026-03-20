"""AI Assistant — Natural language chat interface."""

import json

import plotly.io as pio
import streamlit as st

st.title("AI Assistant")

st.caption(
    "Ask questions about NYC taxi demand, forecasts, anomalies, congestion pricing, "
    "and zone patterns. Powered by Claude Sonnet 4.6."
)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("charts"):
            for chart in msg["charts"]:
                st.plotly_chart(chart, use_container_width=True)
        if msg.get("tool_calls"):
            with st.expander(f"Tool calls ({len(msg['tool_calls'])})"):
                for tc in msg["tool_calls"]:
                    st.markdown(f"**{tc['tool']}** (turn {tc['turn']})")
                    if tc["tool"] == "query_database":
                        st.code(tc["input"].get("sql", ""), language="sql")
                        st.caption(tc["input"].get("purpose", ""))
                    elif tc["tool"] == "create_chart":
                        st.caption(tc["input"].get("title", ""))

# Chat input
if prompt := st.chat_input("Ask a question about NYC taxi data..."):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Run agent
    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            try:
                from agent.agent import run_agent

                result = run_agent(
                    prompt,
                    conversation_history=st.session_state.conversation_history,
                )

                if result.error and not result.text:
                    st.error(f"Error: {result.error}")
                    response_text = f"Error: {result.error}"
                    charts = []
                    tool_calls = []
                else:
                    response_text = result.text
                    charts = result.charts
                    tool_calls = result.tool_calls

                    st.markdown(response_text)

                    for chart_spec in charts:
                        fig = pio.from_json(json.dumps(chart_spec))
                        st.plotly_chart(fig, use_container_width=True)

                    if tool_calls:
                        with st.expander(f"Tool calls ({len(tool_calls)})"):
                            for tc in tool_calls:
                                st.markdown(f"**{tc['tool']}** (turn {tc['turn']})")
                                if tc["tool"] == "query_database":
                                    st.code(tc["input"].get("sql", ""), language="sql")
                                    st.caption(tc["input"].get("purpose", ""))
                                elif tc["tool"] == "create_chart":
                                    st.caption(tc["input"].get("title", ""))

            except Exception as e:
                st.error(f"Agent error: {e}")
                response_text = f"Error: {e}"
                charts = []
                tool_calls = []

    # Update session state
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response_text,
            "charts": [json.loads(json.dumps(c, default=str)) for c in charts],
            "tool_calls": tool_calls,
        }
    )

    # Update conversation history for multi-turn
    st.session_state.conversation_history.append({"role": "user", "content": prompt})
    st.session_state.conversation_history.append({"role": "assistant", "content": response_text})

# Sidebar with example questions
with st.sidebar:
    st.subheader("Example Questions")
    examples = [
        "What are the top 5 busiest taxi zones in 2025?",
        "Compare Manhattan demand before and after congestion pricing",
        "Which zones had severe anomalies this month?",
        "What archetype is zone 79?",
        "Show me JFK vs LaGuardia daily pickups",
        "How does forecast accuracy vary by time of day?",
    ]
    for ex in examples:
        if st.button(ex, key=ex):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.rerun()
