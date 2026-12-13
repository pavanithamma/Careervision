"""
LeetCode-style DSA Coding Arena module.

Executes Python 3 and Java solutions against visible/hidden test cases inside an
isolated temporary directory with strict timeouts and generates AI complexity &
edge-case feedback.

Security note: For local academic execution on Windows without Docker/Judge0,
code runs in a subprocess inside a temporary working directory with a 5-second
timeout. For public multi-tenant hosting, replace the runner with Judge0 or
Docker containers with cgroup limits.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List


DSA_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "dsa_problems.json"


def load_dsa_problems(path: Path = DSA_DATA_PATH) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f).get("problems", [])


def get_problem_by_id(problem_id: str) -> Dict[str, Any]:
    for prob in load_dsa_problems():
        if prob["id"] == problem_id:
            return prob
    raise ValueError(f"Unknown DSA problem '{problem_id}'.")


def recommend_next_dsa_problem(accepted_problem_ids: List[str]) -> Dict[str, Any] | None:
    """Recommend the next unsolved DSA problem progressing Easy -> Medium."""
    problems = load_dsa_problems()
    solved = set(accepted_problem_ids)
    unsolved = [p for p in problems if p["id"] not in solved]
    if not unsolved:
        return problems[0] if problems else None
    diff_rank = {"Easy": 0, "Medium": 1, "Hard": 2}
    unsolved.sort(key=lambda p: diff_rank.get(p.get("difficulty", "Medium"), 1))
    return unsolved[0]


def _build_python_harness(user_code: str, fn_name: str, test_cases: List[Dict[str, Any]]) -> str:
    cases_json = json.dumps(test_cases)
    return f"""
import json, time

{user_code}

_cases = json.loads({cases_json!r})
_results = []
for idx, tc in enumerate(_cases):
    args = tc["args"]
    expected = tc["expected"]
    t0 = time.perf_counter()
    try:
        actual = {fn_name}(*args)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        passed = actual == expected
        _results.append({{
            "case_index": idx + 1,
            "hidden": tc.get("hidden", False),
            "passed": passed,
            "input": args if not tc.get("hidden", False) else "Hidden test case",
            "expected": expected if not tc.get("hidden", False) else "Hidden",
            "actual": actual if not tc.get("hidden", False) else ("Matched" if passed else "Mismatch"),
            "runtime_ms": round(elapsed_ms, 3),
            "error": ""
        }})
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        _results.append({{
            "case_index": idx + 1,
            "hidden": tc.get("hidden", False),
            "passed": False,
            "input": args if not tc.get("hidden", False) else "Hidden test case",
            "expected": expected if not tc.get("hidden", False) else "Hidden",
            "actual": None,
            "runtime_ms": round(elapsed_ms, 3),
            "error": f"{{type(exc).__name__}}: {{exc}}"
        }})

print("__CV_RESULT__" + json.dumps(_results))
"""


def _java_literal(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return json.dumps(val)
    if isinstance(val, list):
        if not val:
            return "new int[]{}"
        if all(isinstance(x, int) for x in val):
            return "new int[]{" + ", ".join(str(x) for x in val) + "}"
        if all(isinstance(x, list) and all(isinstance(y, int) for y in x) for x in val):
            inner = ", ".join("{" + ", ".join(str(y) for y in row) + "}" for row in val)
            return "new int[][]{" + inner + "}"
        if all(isinstance(x, list) and all(isinstance(y, str) for y in x) for x in val):
            inner = ", ".join("{" + ", ".join(json.dumps(y) for y in row) + "}" for row in val)
            return "new String[][]{" + inner + "}"
    return str(val)


def _java_serialize_expr(expected: Any, var_name: str) -> str:
    if isinstance(expected, bool) or isinstance(expected, int):
        return f"String.valueOf({var_name})"
    if isinstance(expected, list) and all(isinstance(x, int) for x in expected):
        return f"Arrays.toString({var_name}).replaceAll(\" \", \"\")"
    if isinstance(expected, list) and all(isinstance(x, list) for x in expected):
        return f"Arrays.deepToString({var_name}).replaceAll(\" \", \"\")"
    return f"String.valueOf({var_name})"


def _expected_java_str(expected: Any) -> str:
    if isinstance(expected, bool):
        return "true" if expected else "false"
    if isinstance(expected, int):
        return str(expected)
    if isinstance(expected, list):
        return json.dumps(expected).replace(" ", "")
    return str(expected)


def _build_java_runner(problem: Dict[str, Any], test_cases: List[Dict[str, Any]]) -> str:
    method = problem["java_method"]
    blocks: List[str] = []
    for idx, tc in enumerate(test_cases):
        arg_exprs = ", ".join(_java_literal(a) for a in tc["args"])
        ret_type = "int"
        exp = tc["expected"]
        if isinstance(exp, bool):
            ret_type = "boolean"
        elif isinstance(exp, list) and all(isinstance(x, int) for x in exp):
            ret_type = "int[]"
        elif isinstance(exp, list) and all(isinstance(x, list) for x in exp):
            ret_type = "int[][]"

        ser = _java_serialize_expr(exp, "res")
        exp_str = _expected_java_str(exp)
        blocks.append(
            f"""
            try {{
                long t0 = System.nanoTime();
                {ret_type} res = Solution.{method}({arg_exprs});
                double ms = (System.nanoTime() - t0) / 1_000_000.0;
                String actualStr = {ser};
                String expStr = {json.dumps(exp_str)};
                boolean ok = actualStr.equals(expStr);
                System.out.println("CASE|" + {idx + 1} + "|" + ok + "|" + String.format(Locale.US, "%.3f", ms) + "|" + actualStr + "|" + expStr);
            }} catch (Exception e) {{
                System.out.println("CASE|" + {idx + 1} + "|false|0.0|ERROR|" + e.getMessage());
            }}
            """
        )

    joined = "\n".join(blocks)
    return f"""
import java.util.*;

public class MainRunner {{
    public static void main(String[] args) {{
        {joined}
    }}
}}
"""


def _analyze_python_complexity(code: str, problem: Dict[str, Any]) -> Dict[str, Any]:
    """Lightweight AST inspection for complexity estimation and hints."""
    loop_depth = 0
    max_depth = 0
    uses_dict_or_set = False
    uses_sort = ".sort(" in code or "sorted(" in code
    uses_recursion = f"{problem['function_name']}(" in code.split(f"def {problem['function_name']}", 1)[-1]
    hardcoded_branches = 0
    quality_notes: List[str] = []

    try:
        tree = ast.parse(code)

        def walk(node: ast.AST, depth: int) -> None:
            nonlocal max_depth, uses_dict_or_set, hardcoded_branches
            is_loop = isinstance(node, (ast.For, ast.While))
            new_depth = depth + (1 if is_loop else 0)
            if new_depth > max_depth:
                max_depth = new_depth
            if isinstance(node, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)):
                uses_dict_or_set = True
            # Detect anti-hardcoding pattern: `if arg == <literal>: return <literal>`
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                if any(isinstance(op, ast.Eq) for op in node.test.ops) and any(
                    isinstance(c, (ast.Constant, ast.List)) for c in node.test.comparators
                ):
                    if any(isinstance(stmt, ast.Return) for stmt in node.body):
                        hardcoded_branches += 1
            for child in ast.iter_child_nodes(node):
                walk(child, new_depth)

        walk(tree, loop_depth)
    except SyntaxError:
        pass

    if hardcoded_branches >= 2:
        quality_notes.append(
            f"Anti-hardcoding alert: {hardcoded_branches} literal input-matching return branches detected. Implement general algorithmic logic."
        )
    if uses_recursion and "memo" not in code and "@lru_cache" not in code and "@cache" not in code:
        quality_notes.append("Recursive calls detected without memoization; verify base cases and stack depth.")

    if max_depth >= 2:
        est_time = "O(n^2) (nested loops detected)"
    elif uses_sort:
        est_time = "O(n log n) (sorting detected)"
    elif max_depth == 1:
        est_time = "O(n) (single-pass / linear loop)"
    elif uses_recursion:
        est_time = "Recursive (check memoization to avoid exponential blowup)"
    else:
        est_time = "O(1) or helper-driven"

    est_space = "O(n) auxiliary structure" if uses_dict_or_set else "O(1) extra variables (excluding output)"
    return {"estimated_time": est_time, "estimated_space": est_space, "quality_notes": quality_notes}


def execute_dsa_code(
    problem_id: str,
    language: str,
    code: str,
    mode: str = "run",
    assessment_mode: bool = False,
) -> Dict[str, Any]:
    """
    Execute user code in Python or Java against sample ('run') or all ('submit') test cases.
    """
    problem = get_problem_by_id(problem_id)
    all_cases = problem["test_cases"]
    cases = [tc for tc in all_cases if not tc.get("hidden", False)] if mode == "run" else all_cases
    if not cases:
        cases = all_cases

    lang = language.lower().strip()
    if lang not in ("python", "java"):
        raise ValueError("Supported languages are 'python' and 'java'.")

    t_start = time.perf_counter()
    results: List[Dict[str, Any]] = []
    compile_error = ""

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        safe_env = {"PATH": os.environ.get("PATH", ""), "SystemRoot": os.environ.get("SystemRoot", "")}

        if lang == "python":
            script = _build_python_harness(code, problem["function_name"], cases)
            script_file = tmp_path / "runner.py"
            script_file.write_text(script, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", str(script_file)],
                    cwd=str(tmp_path),
                    capture_output=True,
                    text=True,
                    timeout=5,
                    env=safe_env,
                )
                if proc.returncode != 0:
                    compile_error = (proc.stderr or proc.stdout or "Python runtime error")[:800]
                else:
                    marker_line = next(
                        (ln for ln in proc.stdout.splitlines() if ln.startswith("__CV_RESULT__")),
                        "",
                    )
                    if marker_line:
                        results = json.loads(marker_line.replace("__CV_RESULT__", "", 1))
                    else:
                        compile_error = (proc.stderr or "No test output produced.")[:600]
            except subprocess.TimeoutExpired:
                compile_error = "Time Limit Exceeded (5.0s). Check for infinite loops."

        elif lang == "java":
            sol_file = tmp_path / "Solution.java"
            runner_file = tmp_path / "MainRunner.java"
            sol_file.write_text(code, encoding="utf-8")
            runner_file.write_text(_build_java_runner(problem, cases), encoding="utf-8")

            try:
                comp = subprocess.run(
                    ["javac", str(sol_file), str(runner_file)],
                    cwd=str(tmp_path),
                    capture_output=True,
                    text=True,
                    timeout=8,
                    env=safe_env,
                )
                if comp.returncode != 0:
                    compile_error = (comp.stderr or comp.stdout or "Java compilation failed")[:900]
                else:
                    run_proc = subprocess.run(
                        ["java", "-cp", str(tmp_path), "MainRunner"],
                        cwd=str(tmp_path),
                        capture_output=True,
                        text=True,
                        timeout=5,
                        env=safe_env,
                    )
                    if run_proc.returncode != 0:
                        compile_error = (run_proc.stderr or "Java runtime error")[:800]
                    else:
                        for ln in run_proc.stdout.splitlines():
                            if ln.startswith("CASE|"):
                                parts = ln.split("|", 5)
                                idx = int(parts[1])
                                ok = parts[2] == "true"
                                ms = float(parts[3])
                                act = parts[4]
                                exp = parts[5]
                                tc = cases[idx - 1]
                                is_hidden = tc.get("hidden", False)
                                results.append(
                                    {
                                        "case_index": idx,
                                        "hidden": is_hidden,
                                        "passed": ok,
                                        "input": tc["args"] if not is_hidden else "Hidden test case",
                                        "expected": tc["expected"] if not is_hidden else "Hidden",
                                        "actual": act if not is_hidden else ("Matched" if ok else "Mismatch"),
                                        "runtime_ms": round(ms, 3),
                                        "error": "" if act != "ERROR" else exp,
                                    }
                                )
            except FileNotFoundError:
                compile_error = "Java compiler (`javac`) is not available on PATH."
            except subprocess.TimeoutExpired:
                compile_error = "Time Limit Exceeded (5.0s)."

    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(cases)

    if compile_error:
        status = "Error"
    elif passed_count == total_count and total_count > 0:
        status = "Accepted"
    elif passed_count > 0:
        status = "Partially Accepted"
    else:
        status = "Wrong Answer"

    complexity = (
        _analyze_python_complexity(code, problem)
        if lang == "python"
        else {"estimated_time": f"Target: {problem['target_time_complexity']}", "estimated_space": f"Target: {problem['target_space_complexity']}", "quality_notes": []}
    )

    feedback_tips: List[str] = list(complexity.get("quality_notes", []))
    if compile_error:
        feedback_tips.append("Fix the syntax, compilation, or runtime error shown in the console output.")
    elif status == "Accepted":
        feedback_tips.append(
            f"All {total_count} test cases passed! Target complexity is Time {problem['target_time_complexity']}, Space {problem['target_space_complexity']}."
        )
        if "O(n^2)" in complexity["estimated_time"] and "O(n)" in problem["target_time_complexity"]:
            feedback_tips.append("Your nested loop solution works on small inputs, but consider optimizing toward O(n) using a hash map or two pointers.")
    else:
        failed_indices = [str(r["case_index"]) for r in results if not r["passed"]]
        feedback_tips.append(
            f"Passed {passed_count}/{total_count} test cases (failed case(s): {', '.join(failed_indices)}). Check edge cases such as empty inputs, duplicates, or boundary indices."
        )
        if not assessment_mode and problem.get("hints"):
            feedback_tips.append(f"Hint: {problem['hints'][0]}")

    return {
        "problem_id": problem["id"],
        "problem_title": problem["title"],
        "language": lang,
        "mode": mode,
        "status": status,
        "passed_count": passed_count,
        "total_count": total_count,
        "runtime_ms": round(sum(r["runtime_ms"] for r in results), 2) if results else total_ms,
        "compile_error": compile_error,
        "results": results,
        "feedback": {
            "estimated_time_complexity": complexity["estimated_time"],
            "estimated_space_complexity": complexity["estimated_space"],
            "target_time_complexity": problem["target_time_complexity"],
            "target_space_complexity": problem["target_space_complexity"],
            "tips": feedback_tips,
        },
    }
