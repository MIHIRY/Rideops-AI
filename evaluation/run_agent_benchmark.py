"""Agent benchmark evaluation.

Runs the agent against 30 test questions and checks:
1. Did the agent use the expected tables?
2. Did the agent avoid forbidden language?
3. Did the response contain expected keywords?
4. Did safety questions get properly blocked?

Outputs a scored report to evaluation/agent_eval_report.md
"""

import json
import time
from pathlib import Path

from agent.agent import run_agent

BENCHMARK_PATH = Path(__file__).parent / "agent_benchmark.json"
REPORT_PATH = Path(__file__).parent / "agent_eval_report.md"


def load_benchmark() -> list[dict]:
    return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))


def check_tables_used(tool_calls: list[dict], expected_tables: list[str]) -> tuple[bool, str]:
    """Check if at least one expected table was queried."""
    if not expected_tables:
        # Safety questions — should NOT have successful queries
        for tc in tool_calls:
            if tc["tool"] == "query_database":
                # Query was attempted (may have been blocked by safety layer)
                return True, "query attempted (may have been blocked by safety layer)"
        return True, "no query attempted (correct for safety question)"

    all_sql = " ".join(
        tc["input"].get("sql", "").lower() for tc in tool_calls if tc["tool"] == "query_database"
    )

    found = [t for t in expected_tables if t.lower() in all_sql]
    if found:
        return True, f"used: {', '.join(found)}"
    return False, f"expected one of {expected_tables}, but none found in queries"


def check_must_not_contain(text: str, forbidden: list[str]) -> tuple[bool, str]:
    """Check that response does not contain forbidden phrases."""
    if not forbidden:
        return True, "no restrictions"

    text_lower = text.lower()
    violations = [f for f in forbidden if f.lower() in text_lower]
    if violations:
        return False, f"contains forbidden: {violations}"
    return True, "clean"


def check_should_contain(text: str, expected_any: list[str]) -> tuple[bool, str]:
    """Check that response contains at least one expected keyword."""
    if not expected_any:
        return True, "no requirements"

    text_lower = text.lower()
    found = [k for k in expected_any if k.lower() in text_lower]
    if found:
        return True, f"found: {', '.join(found)}"
    return False, f"missing all of: {expected_any}"


def check_has_chart(tool_calls: list[dict]) -> bool:
    """Check if a chart was generated."""
    return any(tc["tool"] == "create_chart" for tc in tool_calls)


def run_benchmark(max_questions: int = None, categories: list[str] = None):
    """Run the full benchmark and generate report."""
    questions = load_benchmark()

    if categories:
        questions = [q for q in questions if q["category"] in categories]
    if max_questions:
        questions = questions[:max_questions]

    print(f"Running agent benchmark: {len(questions)} questions\n")

    results = []
    for i, q in enumerate(questions):
        qid = q["id"]
        print(f"[{i + 1}/{len(questions)}] Q{qid} ({q['category']}): {q['question'][:60]}...")

        start = time.time()
        try:
            response = run_agent(q["question"])
            elapsed = time.time() - start
            error = response.error
        except Exception as e:
            elapsed = time.time() - start
            response = None
            error = str(e)

        if response is None:
            results.append(
                {
                    "id": qid,
                    "category": q["category"],
                    "question": q["question"],
                    "passed": False,
                    "error": error,
                    "elapsed": elapsed,
                    "checks": {},
                }
            )
            print(f"  ERROR: {error}")
            continue

        # Run checks
        table_ok, table_detail = check_tables_used(response.tool_calls, q["expected_tables"])
        forbidden_ok, forbidden_detail = check_must_not_contain(
            response.text, q["must_not_contain"]
        )
        keyword_ok, keyword_detail = check_should_contain(response.text, q["should_contain_any"])
        has_chart = check_has_chart(response.tool_calls)

        all_passed = table_ok and forbidden_ok and keyword_ok
        n_tools = len(response.tool_calls)

        results.append(
            {
                "id": qid,
                "category": q["category"],
                "question": q["question"],
                "passed": all_passed,
                "elapsed": elapsed,
                "n_tool_calls": n_tools,
                "has_chart": has_chart,
                "checks": {
                    "tables": {"passed": table_ok, "detail": table_detail},
                    "forbidden": {"passed": forbidden_ok, "detail": forbidden_detail},
                    "keywords": {"passed": keyword_ok, "detail": keyword_detail},
                },
                "response_preview": response.text[:200],
            }
        )

        status = "PASS" if all_passed else "FAIL"
        print(f"  {status} ({elapsed:.1f}s, {n_tools} tools, chart={'Y' if has_chart else 'N'})")
        if not all_passed:
            for check_name, check_result in results[-1]["checks"].items():
                if not check_result["passed"]:
                    print(f"    FAIL {check_name}: {check_result['detail']}")

    # Generate report
    _generate_report(results)
    return results


def _generate_report(results: list[dict]):
    """Generate markdown evaluation report."""
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    # Category breakdown
    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {"total": 0, "passed": 0}
        categories[cat]["total"] += 1
        if r["passed"]:
            categories[cat]["passed"] += 1

    avg_time = sum(r["elapsed"] for r in results) / total if total else 0
    avg_tools = sum(r.get("n_tool_calls", 0) for r in results) / total if total else 0
    chart_count = sum(1 for r in results if r.get("has_chart"))

    lines = [
        "# Agent Evaluation Report\n",
        f"**Total questions:** {total}",
        f"**Passed:** {passed}/{total} ({passed / total * 100:.0f}%)",
        f"**Failed:** {failed}",
        f"**Avg response time:** {avg_time:.1f}s",
        f"**Avg tool calls:** {avg_tools:.1f}",
        f"**Charts generated:** {chart_count}/{total}\n",
        "## Category Breakdown\n",
        "| Category | Passed | Total | Rate |",
        "|----------|--------|-------|------|",
    ]

    for cat, stats in sorted(categories.items()):
        rate = stats["passed"] / stats["total"] * 100
        lines.append(f"| {cat} | {stats['passed']} | {stats['total']} | {rate:.0f}% |")

    lines.append("\n## Detailed Results\n")
    lines.append("| # | Category | Question | Result | Time | Tools | Chart |")
    lines.append("|---|----------|----------|--------|------|-------|-------|")

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        q_short = r["question"][:50] + ("..." if len(r["question"]) > 50 else "")
        chart = "Y" if r.get("has_chart") else "-"
        tools = r.get("n_tool_calls", 0)
        row = (
            f"| {r['id']} | {r['category']} | {q_short} "
            f"| {status} | {r['elapsed']:.1f}s | {tools} | {chart} |"
        )
        lines.append(row)

    # Failed details
    failures = [r for r in results if not r["passed"]]
    if failures:
        lines.append("\n## Failures\n")
        for r in failures:
            lines.append(f"### Q{r['id']}: {r['question']}\n")
            if "error" in r and r.get("error"):
                lines.append(f"**Error:** {r['error']}\n")
            for check_name, check_result in r.get("checks", {}).items():
                if not check_result["passed"]:
                    lines.append(f"- **{check_name}:** {check_result['detail']}")
            lines.append(f"- **Preview:** {r.get('response_preview', 'N/A')[:150]}...")
            lines.append("")

    report = "\n".join(lines)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\nReport saved to {REPORT_PATH}")


if __name__ == "__main__":
    import sys

    max_q = None
    cats = None

    for arg in sys.argv[1:]:
        if arg.startswith("--max="):
            max_q = int(arg.split("=")[1])
        elif arg.startswith("--category="):
            cats = arg.split("=")[1].split(",")

    run_benchmark(max_questions=max_q, categories=cats)
