"""Tool definitions and execution for the AI agent.

Two tools:
1. query_database — Execute read-only SQL against the analytics database
2. create_chart — Generate a Plotly chart specification from data
"""

import json

from agent.safe_query import execute_safe_query

# Tool definitions (Anthropic tool-use JSON schema format)
TOOL_DEFINITIONS = [
    {
        "name": "query_database",
        "description": (
            "Execute a read-only SQL query against the NYC taxi analytics database (DuckDB). "
            "Use this to retrieve data for analysis. Only SELECT queries are allowed. "
            "Results are limited to 500 rows. Always use the tables and columns from the "
            "schema provided in your instructions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "The SQL query to execute. Must be a SELECT or WITH statement.",
                },
                "purpose": {
                    "type": "string",
                    "description": "Brief explanation of what this query retrieves and why.",
                },
            },
            "required": ["sql", "purpose"],
        },
    },
    {
        "name": "create_chart",
        "description": (
            "Generate a Plotly chart specification from data. Use this after querying "
            "data to create visualizations. Returns a Plotly JSON spec that can be "
            "rendered by the frontend."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "chart_type": {
                    "type": "string",
                    "enum": ["line", "bar", "scatter", "heatmap", "pie"],
                    "description": "Type of chart to create.",
                },
                "title": {
                    "type": "string",
                    "description": "Chart title.",
                },
                "data": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": (
                        "Array of data objects (rows) from a previous query result. "
                        "Each object has column names as keys."
                    ),
                },
                "x_column": {
                    "type": "string",
                    "description": "Column name for the x-axis.",
                },
                "y_column": {
                    "type": "string",
                    "description": "Column name for the y-axis.",
                },
                "color_column": {
                    "type": "string",
                    "description": (
                        "Optional column name for color grouping (creates multiple traces)."
                    ),
                },
                "x_label": {
                    "type": "string",
                    "description": "Optional x-axis label. Defaults to x_column.",
                },
                "y_label": {
                    "type": "string",
                    "description": "Optional y-axis label. Defaults to y_column.",
                },
            },
            "required": ["chart_type", "title", "data", "x_column", "y_column"],
        },
    },
]


def execute_tool(tool_name: str, tool_input: dict) -> str:
    """Execute a tool and return the result as a string."""
    if tool_name == "query_database":
        return _execute_query_tool(tool_input)
    elif tool_name == "create_chart":
        return _execute_chart_tool(tool_input)
    else:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})


def _execute_query_tool(tool_input: dict) -> str:
    """Execute a SQL query and return formatted results."""
    sql = tool_input.get("sql", "")
    result = execute_safe_query(sql)

    if not result["success"]:
        return json.dumps({"error": result["error"]})

    columns = result["columns"]
    rows = result["rows"]

    if not rows:
        return json.dumps(
            {
                "message": "Query returned no rows.",
                "columns": columns,
                "row_count": 0,
            }
        )

    # Convert to list of dicts for readability
    data = []
    for row in rows:
        row_dict = {}
        for col, val in zip(columns, row):
            # Handle non-serializable types
            if hasattr(val, "isoformat"):
                val = val.isoformat()
            elif val is not None and not isinstance(val, (str, int, float, bool)):
                val = str(val)
            row_dict[col] = val
        data.append(row_dict)

    return json.dumps(
        {
            "columns": columns,
            "row_count": len(data),
            "data": data,
        },
        default=str,
    )


def _execute_chart_tool(tool_input: dict) -> str:
    """Generate a Plotly chart spec from data."""
    chart_type = tool_input["chart_type"]
    title = tool_input["title"]
    data = tool_input["data"]
    x_col = tool_input["x_column"]
    y_col = tool_input["y_column"]
    color_col = tool_input.get("color_column")
    x_label = tool_input.get("x_label", x_col)
    y_label = tool_input.get("y_label", y_col)

    if not data:
        return json.dumps({"error": "No data provided for chart."})

    traces = []

    if color_col:
        # Group by color column
        groups = {}
        for row in data:
            key = str(row.get(color_col, "unknown"))
            if key not in groups:
                groups[key] = {"x": [], "y": []}
            groups[key]["x"].append(row.get(x_col))
            groups[key]["y"].append(row.get(y_col))

        for group_name, group_data in groups.items():
            trace = {
                "x": group_data["x"],
                "y": group_data["y"],
                "name": group_name,
                "type": _plotly_trace_type(chart_type),
            }
            if chart_type == "bar":
                trace["type"] = "bar"
            traces.append(trace)
    else:
        x_vals = [row.get(x_col) for row in data]
        y_vals = [row.get(y_col) for row in data]

        trace = {
            "x": x_vals,
            "y": y_vals,
            "type": _plotly_trace_type(chart_type),
        }

        if chart_type == "bar":
            trace["type"] = "bar"
        elif chart_type == "pie":
            trace = {
                "labels": x_vals,
                "values": y_vals,
                "type": "pie",
            }

        traces.append(trace)

    layout = {
        "title": {"text": title},
        "xaxis": {"title": {"text": x_label}},
        "yaxis": {"title": {"text": y_label}},
        "template": "plotly_white",
    }

    if chart_type == "bar" and color_col:
        layout["barmode"] = "group"

    plotly_spec = {
        "data": traces,
        "layout": layout,
    }

    return json.dumps({"chart": plotly_spec}, default=str)


def _plotly_trace_type(chart_type: str) -> str:
    """Map our chart type names to Plotly trace types."""
    mapping = {
        "line": "scatter",
        "scatter": "scatter",
        "bar": "bar",
        "heatmap": "heatmap",
        "pie": "pie",
    }
    return mapping.get(chart_type, "scatter")
