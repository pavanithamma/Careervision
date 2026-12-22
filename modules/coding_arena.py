"""
LeetCode-style DSA Coding Arena module with Multi-Tier Sandbox Isolation.

Supports:
1. Docker isolated containers (`--network=none`, `--read-only`, `--memory=256m`, `--pids-limit=64`, `--cap-drop=ALL`)
2. Judge0 remote/self-hosted execution API (`JUDGE0_URL`)
3. Hardened restricted local subprocess fallback (AST/static security filter, isolated mode `-I`,
   minimal stripped environment with zero `.env` secrets, 5s timeout, 32 KB output cap)
"""

from __future__ import annotations

import ast
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from utils.llm_client import call_configured_llm_json, has_configured_llm


DSA_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "dsa_problems.json"
_BLOCKED_PY_MODULES = {
    "os",
    "sys",
    "subprocess",
    "socket",
    "ctypes",
    "shutil",
    "pathlib",
    "urllib",
    "http",
    "ftplib",
    "multiprocessing",
    "threading",
    "importlib",
    "pty",
    "resource",
}
_BLOCKED_PY_CALLS = {"__import__", "eval", "exec", "compile", "open", "breakpoint"}
_JAVA_FORBIDDEN_RE = re.compile(
    r"\b(ProcessBuilder|Runtime\.getRuntime|java\.io\.File|java\.nio\.file|java\.net|Socket|ServerSocket|System\.exit)\b"
)


def get_sandbox_info() -> Dict[str, Any]:
    """Report the active DSA execution isolation backend."""
    mode = os.getenv("CAREERVISION_SANDBOX_MODE", "auto").strip().lower() or "auto"
    judge0_url = os.getenv("JUDGE0_URL", "").strip()
    has_docker = shutil.which("docker") is not None
    if mode == "judge0" or (mode == "auto" and judge0_url):
        return {"mode": "judge0", "label": "Judge0 Isolated Sandbox", "docker_available": has_docker}
    if mode == "docker" or (mode == "auto" and has_docker):
        return {"mode": "docker", "label": "Docker Container Sandbox (--network=none)", "docker_available": True}
    return {"mode": "subprocess", "label": "Hardened Restricted Subprocess (AST + Stripped Env)", "docker_available": has_docker}


def _check_code_safety(lang: str, code: str) -> Optional[str]:
    """Reject unsafe OS, filesystem, network, or reflection calls before execution."""
    if len(code.encode("utf-8", errors="ignore")) > 64_000:
        return "Security Policy Violation: Submission exceeds 64 KB source limit."
    if lang == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return None  # Let Python report normal syntax error cleanly
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if root_mod in _BLOCKED_PY_MODULES:
                        return f"Security Policy Violation: Importing '{root_mod}' is disabled in the coding sandbox."
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in _BLOCKED_PY_MODULES:
                    return f"Security Policy Violation: Importing from '{root_mod}' is disabled in the coding sandbox."
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in _BLOCKED_PY_CALLS:
                    return f"Security Policy Violation: Builtin '{node.func.id}()' is disabled in the coding sandbox."
    elif lang == "java":
        m = _JAVA_FORBIDDEN_RE.search(code)
        if m:
            return f"Security Policy Violation: '{m.group(1)}' is disabled in the Java coding sandbox."
    return None


def load_dsa_problems(path: Path = DSA_DATA_PATH) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f).get("problems", [])


def get_problem_by_id(
    problem_id: str,
    user_problems: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    for prob in (user_problems or []):
        if prob["id"] == problem_id:
            return prob
    for prob in load_dsa_problems():
        if prob["id"] == problem_id:
            return prob
    raise ValueError(f"Unknown DSA problem '{problem_id}'.")


def recommend_next_dsa_problem(
    accepted_problem_ids: List[str],
    user_problems: Optional[List[Dict[str, Any]]] = None,
    preferred_difficulty: Optional[str] = None,
) -> Dict[str, Any] | None:
    """Recommend an unsolved DSA problem adapting across Easy -> Medium -> Hard."""
    problems = list(user_problems or []) + load_dsa_problems()
    solved = set(accepted_problem_ids)
    unsolved = [p for p in problems if p["id"] not in solved]
    if not unsolved:
        return random.choice(problems) if problems else None
    if preferred_difficulty:
        matched = [p for p in unsolved if p.get("difficulty") == preferred_difficulty]
        if matched:
            return random.choice(matched)
    diff_rank = {"Easy": 0, "Medium": 1, "Hard": 2}
    unsolved.sort(key=lambda p: (0 if p.get("ai_generated") else 1, diff_rank.get(p.get("difficulty", "Medium"), 1)))
    best_diff = unsolved[0].get("difficulty")
    pool = [p for p in unsolved if p.get("difficulty") == best_diff]
    return random.choice(pool) if pool else unsolved[0]


def generate_llm_dsa_problem(
    difficulty: str = "Medium",
    category: str = "Arrays",
    student_skills: Optional[List[str]] = None,
    target_role: str = "Software Engineer",
    existing_titles: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Generate a brand-new LeetCode-style DSA problem via configured internal LLM
    and self-verify its `test_cases` by running the LLM's `reference_python` solution
    inside the isolated Python sandbox before accepting it.
    """
    if not has_configured_llm():
        return None

    diff = difficulty if difficulty in ("Easy", "Medium", "Hard") else "Medium"
    cat = category.strip() or random.choice(
        ["Arrays", "Strings", "Two Pointers", "Stacks", "Searching", "Sorting", "Graphs", "Dynamic Programming"]
    )
    avoid = [t.strip() for t in (existing_titles or []) if t.strip()][:20]
    seed_tag = random.randint(1000, 9999)

    prompt = (
        f"Create ONE original LeetCode-style {diff} coding problem in category '{cat}' "
        f"(seed #{seed_tag}) suitable for a CS student targeting '{target_role}' "
        f"(skills: {', '.join((student_skills or [])[:6]) or 'Python, Algorithms'}).\n"
        + ("Do NOT repeat any of these existing problem titles:\n" + "\n".join(f"- {t}" for t in avoid) + "\n\n" if avoid else "")
        + "IMPORTANT COMPATIBILITY RULES:\n"
        "- Function inputs/outputs must strictly use JSON primitives/arrays: int, bool, str, list[int], list[str], or list[list[int]].\n"
        "- Python function must accept positional arguments and RETURN the value (do not print).\n"
        "- Java static method inside `public class Solution` must match those exact parameter/return types.\n"
        "- Include a working `reference_python` implementation AND 4 deterministic `test_cases` (2 visible, 2 hidden) that pass `reference_python` 100%.\n"
        "Return STRICT JSON with keys:\n"
        '{"title": "...", "difficulty": "'
        + diff
        + '", "category": "'
        + cat
        + '", "target_time_complexity": "O(n)", "target_space_complexity": "O(n)", '
        '"description": "Clear 2-4 sentence problem statement with constraints", '
        '"examples": [{"input": "...", "output": "..."}, {"input": "...", "output": "..."}], '
        '"hints": ["hint 1", "hint 2"], '
        '"function_name": "snake_case_name", "java_method": "camelCaseName", '
        '"python_starter": "def snake_case_name(...):\\n    pass\\n", '
        '"java_starter": "import java.util.*;\\n\\npublic class Solution {\\n    public static ... camelCaseName(...) {\\n        ...\\n    }\\n}\\n", '
        '"reference_python": "def snake_case_name(...):\\n    ...", '
        '"test_cases": [{"args": [...], "expected": ..., "hidden": false}, ...]}'
    )

    for _ in range(2):
        parsed, provider = call_configured_llm_json(prompt, timeout=18, temperature=0.75)
        if not isinstance(parsed, dict):
            continue
        title = str(parsed.get("title", "")).strip()
        fn_name = str(parsed.get("function_name", "")).strip()
        java_method = str(parsed.get("java_method", "")).strip()
        ref_py = str(parsed.get("reference_python", "")).strip()
        cases = parsed.get("test_cases") or []
        if not (title and fn_name and re.match(r"^[a-z_][a-z0-9_]*$", fn_name) and ref_py and len(cases) >= 3):
            continue
        if _check_code_safety("python", ref_py):
            continue

        # Self-verify reference_python against generated test_cases inside sandbox
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                script = _build_python_harness(ref_py, fn_name, cases)
                sf = Path(tmpdir) / "verify.py"
                sf.write_text(script, encoding="utf-8")
                safe_env = {"PATH": os.environ.get("PATH", ""), "SystemRoot": os.environ.get("SystemRoot", "")}
                proc = subprocess.run(
                    [sys.executable, "-I", str(sf)],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                    timeout=4,
                    env=safe_env,
                )
                if proc.returncode != 0:
                    continue
                marker = next((ln for ln in proc.stdout.splitlines() if ln.startswith("__CV_RESULT__")), "")
                if not marker:
                    continue
                res_list = json.loads(marker.replace("__CV_RESULT__", "", 1))
                if not res_list or not all(r.get("passed") for r in res_list):
                    continue
        except Exception:
            continue

        slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:36]
        prob_id = f"ai_{slug}_{int(time.time()) % 100000}"
        return {
            "id": prob_id,
            "title": title,
            "difficulty": diff,
            "category": str(parsed.get("category") or cat),
            "target_time_complexity": str(parsed.get("target_time_complexity") or "O(n)"),
            "target_space_complexity": str(parsed.get("target_space_complexity") or "O(n)"),
            "description": str(parsed.get("description") or title),
            "examples": (parsed.get("examples") or [])[:2],
            "hints": (parsed.get("hints") or ["Break down edge cases and optimize brute force."])[:3],
            "function_name": fn_name,
            "java_method": java_method or fn_name,
            "starter_code": {
                "python": str(parsed.get("python_starter") or f"def {fn_name}():\n    pass\n"),
                "java": str(parsed.get("java_starter") or "public class Solution {\n}\n"),
            },
            "test_cases": cases[:5],
            "ai_generated": True,
            "provider": provider,
        }
    return None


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
        if all(isinstance(x, int) and not isinstance(x, bool) for x in val):
            return "new int[]{" + ", ".join(str(x) for x in val) + "}"
        if all(isinstance(x, str) for x in val):
            return "new String[]{" + ", ".join(json.dumps(x) for x in val) + "}"
        if all(isinstance(x, list) and all(isinstance(y, int) for y in x) for x in val):
            inner = ", ".join("{" + ", ".join(str(y) for y in row) + "}" for row in val)
            return "new int[][]{" + inner + "}"
        if all(isinstance(x, list) and all(isinstance(y, str) for y in x) for x in val):
            inner = ", ".join("{" + ", ".join(json.dumps(y) for y in row) + "}" for row in val)
            return "new String[][]{" + inner + "}"
    return str(val)


def _java_serialize_expr(expected: Any, var_name: str) -> str:
    if isinstance(expected, (bool, int, float, str)):
        return f"String.valueOf({var_name})"
    if isinstance(expected, list) and all(isinstance(x, int) for x in expected):
        return f"Arrays.toString({var_name}).replaceAll(\" \", \"\")"
    if isinstance(expected, list) and all(isinstance(x, str) for x in expected):
        return f"Arrays.toString({var_name})"
    if isinstance(expected, list) and all(isinstance(x, list) for x in expected):
        return f"Arrays.deepToString({var_name}).replaceAll(\" \", \"\")"
    return f"String.valueOf({var_name})"


def _expected_java_str(expected: Any) -> str:
    if isinstance(expected, bool):
        return "true" if expected else "false"
    if isinstance(expected, (int, float)):
        return str(expected)
    if isinstance(expected, str):
        return expected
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
        elif isinstance(exp, float):
            ret_type = "double"
        elif isinstance(exp, str):
            ret_type = "String"
        elif isinstance(exp, list) and all(isinstance(x, int) for x in exp):
            ret_type = "int[]"
        elif isinstance(exp, list) and all(isinstance(x, str) for x in exp):
            ret_type = "String[]"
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


def _run_docker_python(tmp_path: Path, script_name: str) -> Tuple[str, str]:
    img = os.getenv("CAREERVISION_DOCKER_PY_IMAGE", "python:3.12-alpine").strip() or "python:3.12-alpine"
    cmd = [
        "docker",
        "run",
        "--rm",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--memory=256m",
        "--cpus=0.5",
        "--pids-limit=64",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "-v",
        f"{tmp_path}:/work:ro",
        img,
        "python3",
        "-I",
        f"/work/{script_name}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    if proc.returncode != 0:
        return "", (proc.stderr or proc.stdout or "Docker Python execution error")[:800]
    return proc.stdout[:32_000], ""


def _run_judge0(lang: str, source_code: str) -> Tuple[str, str]:
    base_url = os.getenv("JUDGE0_URL", "").strip().rstrip("/")
    lang_id = 71 if lang == "python" else 62  # Python 3 (71) / Java (62)
    payload = json.dumps({"source_code": source_code, "language_id": lang_id, "cpu_time_limit": 4.0, "memory_limit": 256000}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    api_key = os.getenv("JUDGE0_API_KEY", "").strip()
    if api_key:
        headers["X-Auth-Token"] = api_key
    req = urllib.request.Request(f"{base_url}/submissions?base64_encoded=false&wait=true", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("compile_output") or data.get("stderr"):
        err = (data.get("compile_output") or data.get("stderr") or "")[:900]
        if not data.get("stdout"):
            return "", err
    return (data.get("stdout") or "")[:32_000], ""


def execute_dsa_code(
    problem_id: str,
    language: str,
    code: str,
    mode: str = "run",
    assessment_mode: bool = False,
    problem_obj: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Execute user code in Python or Java against sample ('run') or all ('submit') test cases.
    """
    problem = problem_obj or get_problem_by_id(problem_id)
    all_cases = problem["test_cases"]
    cases = [tc for tc in all_cases if not tc.get("hidden", False)] if mode == "run" else all_cases
    if not cases:
        cases = all_cases

    lang = language.lower().strip()
    if lang not in ("python", "java"):
        raise ValueError("Supported languages are 'python' and 'java'.")

    safety_violation = _check_code_safety(lang, code)
    sandbox = get_sandbox_info()
    t_start = time.perf_counter()
    results: List[Dict[str, Any]] = []
    compile_error = safety_violation or ""

    if not compile_error:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            safe_env = {"PATH": os.environ.get("PATH", ""), "SystemRoot": os.environ.get("SystemRoot", "")}

            if lang == "python":
                script = _build_python_harness(code, problem["function_name"], cases)
                script_file = tmp_path / "runner.py"
                script_file.write_text(script, encoding="utf-8")
                try:
                    stdout_text = ""
                    if sandbox["mode"] == "judge0":
                        stdout_text, compile_error = _run_judge0("python", script)
                    elif sandbox["mode"] == "docker":
                        stdout_text, compile_error = _run_docker_python(tmp_path, "runner.py")
                    else:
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
                            stdout_text = proc.stdout[:32_000]

                    if not compile_error:
                        marker_line = next(
                            (ln for ln in stdout_text.splitlines() if ln.startswith("__CV_RESULT__")),
                            "",
                        )
                        if marker_line:
                            results = json.loads(marker_line.replace("__CV_RESULT__", "", 1))
                        else:
                            compile_error = "No test output produced."
                except subprocess.TimeoutExpired:
                    compile_error = "Time Limit Exceeded (5.0s). Check for infinite loops."

            elif lang == "java":
                sol_file = tmp_path / "Solution.java"
                runner_file = tmp_path / "MainRunner.java"
                sol_file.write_text(code, encoding="utf-8")
                runner_text = _build_java_runner(problem, cases)
                runner_file.write_text(runner_text, encoding="utf-8")

                try:
                    stdout_text = ""
                    if sandbox["mode"] == "judge0":
                        combined_java = f"{runner_text}\n\n{code.replace('public class Solution', 'class Solution')}"
                        stdout_text, compile_error = _run_judge0("java", combined_java)
                    else:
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
                                ["java", "-Xmx128m", "-cp", str(tmp_path), "MainRunner"],
                                cwd=str(tmp_path),
                                capture_output=True,
                                text=True,
                                timeout=5,
                                env=safe_env,
                            )
                            if run_proc.returncode != 0:
                                compile_error = (run_proc.stderr or "Java runtime error")[:800]
                            else:
                                stdout_text = run_proc.stdout[:32_000]

                    if not compile_error and stdout_text:
                        for ln in stdout_text.splitlines():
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
        "sandbox_mode": sandbox["label"],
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
