import json
import re
import sqlite3
import subprocess
import sys

SANDBOX_SCHEMA_SQL = """
CREATE TABLE employees (
    emp_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    dept TEXT NOT NULL,
    salary INTEGER NOT NULL
);
INSERT INTO employees VALUES
    (1, 'Aarav', 'DataEng', 180000),
    (2, 'Diya', 'DataEng', 180000),
    (3, 'Kabir', 'DataEng', 150000),
    (4, 'Meera', 'GenAI', 210000),
    (5, 'Rohan', 'GenAI', 195000),
    (6, 'Sana', 'GenAI', 160000),
    (7, 'Vikram', 'Platform', 170000);

CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    signup_date TEXT NOT NULL,
    country TEXT NOT NULL
);
INSERT INTO users VALUES
    (101, '2026-11-01 09:00:00', 'IN'),
    (102, '2026-11-01 14:00:00', 'US'),
    (103, '2026-11-02 10:30:00', 'IN'),
    (104, '2026-11-03 08:00:00', 'UK');

CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    event_name TEXT NOT NULL,
    event_ts TEXT NOT NULL
);
INSERT INTO events VALUES
    (1, 101, 'page_view', '2026-11-01 09:05:00'),
    (2, 101, 'purchase', '2026-11-01 18:00:00'),
    (3, 102, 'page_view', '2026-11-01 15:00:00'),
    (4, 102, 'purchase', '2026-11-04 12:00:00'),
    (5, 103, 'purchase', '2026-11-02 12:00:00');

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    order_date TEXT NOT NULL
);
INSERT INTO orders VALUES
    (1001, 101, 49.0, '2026-11-01'),
    (1002, 101, 120.0, '2026-11-05'),
    (1003, 102, 89.0, '2026-11-04'),
    (1004, 103, 250.0, '2026-11-02');

CREATE TABLE rag_queries (
    query_id INTEGER PRIMARY KEY,
    model TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    tokens_used INTEGER NOT NULL,
    retrieval_hits INTEGER NOT NULL,
    created_date TEXT NOT NULL
);
INSERT INTO rag_queries VALUES
    (1, 'gemini-3.5-flash-lite', 420, 1200, 5, '2026-12-01'),
    (2, 'gemini-3.5-flash-lite', 460, 1400, 6, '2026-12-01'),
    (3, 'gemini-3.5-flash-lite', 980, 3200, 5, '2026-12-02'),
    (4, 'gemini-2.5-pro', 1400, 2200, 8, '2026-12-01'),
    (5, 'gemini-2.5-pro', 1450, 2100, 7, '2026-12-02');
"""

_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|REPLACE|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)


def _check_sql_antipatterns(sql: str) -> list[str]:
    warnings = []
    if re.search(r"\bSELECT\s+\*", sql, re.IGNORECASE):
        warnings.append("Avoid `SELECT *` in production DE/warehouse queries—project only required columns for columnar pruning.")
    if re.search(r"\bORDER\s+BY\b", sql, re.IGNORECASE) and not re.search(r"\bLIMIT\b|\bOVER\s*\(", sql, re.IGNORECASE):
        warnings.append("Sorting an entire result without `LIMIT` is expensive at TB-scale; ensure downstream actually requires global order.")
    return warnings


def execute_sandbox_sql(sql: str, max_rows: int = 100) -> dict:
    """Execute a read-only SELECT/WITH SQL query against an isolated in-memory FAANG schema."""
    q = (sql or "").strip().rstrip(";")
    if not q:
        return {"ok": False, "error": "SQL query cannot be empty."}
    if _FORBIDDEN_SQL.search(q):
        return {"ok": False, "error": "Only read-only SELECT / WITH queries are allowed in the SQL Sandbox."}
    if not re.match(r"^(SELECT|WITH)\b", q, re.IGNORECASE):
        return {"ok": False, "error": "Query must start with SELECT or WITH."}
    if ";" in q:
        return {"ok": False, "error": "Single statement only in sandbox."}

    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(SANDBOX_SCHEMA_SQL)
        cur = conn.execute(q)
        cols = [d[0] for d in (cur.description or [])]
        rows = cur.fetchmany(max_rows)
        plan_rows = [r[3] for r in conn.execute(f"EXPLAIN QUERY PLAN {q}").fetchall()]
        return {
            "ok": True,
            "columns": cols,
            "rows": [list(r) for r in rows],
            "row_count": len(rows),
            "query_plan": plan_rows,
            "warnings": _check_sql_antipatterns(q),
        }
    except Exception as e:
        return {"ok": False, "error": f"SQL Error: {e}"}
    finally:
        conn.close()


def execute_python_tests(user_code: str, test_cases: list[dict]) -> dict:
    """Run user's Python code in an isolated subprocess with 5s timeout against test cases."""
    code = (user_code or "").strip()
    if not code:
        return {"ok": False, "error": "Python code cannot be empty."}

    blocked = ["import os", "import subprocess", "import sys", "open(", "__import__", "eval(", "exec(", "shutil"]
    if any(b in code for b in blocked):
        return {"ok": False, "error": "Restricted builtin/import detected in sandbox code."}

    runner = f"""
import json
{code}

tests = {json.dumps(test_cases)}
results = []
passed = 0
for t in tests:
    try:
        actual = eval(t['call'])
        ok = (actual == t['expected'])
        if ok:
            passed += 1
        results.append({{"call": t['call'], "expected": t['expected'], "actual": actual, "passed": ok}})
    except Exception as e:
        results.append({{"call": t['call'], "expected": t['expected'], "actual": f"Error: {{e}}", "passed": False}})
print(json.dumps({{"passed": passed, "total": len(tests), "results": results}}))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", runner],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return {"ok": False, "error": (proc.stderr or "Execution failed")[:500]}
        data = json.loads(proc.stdout.strip())
        data["ok"] = True
        return data
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Execution timed out (5s limit) — check for infinite loops."}
    except Exception as e:
        return {"ok": False, "error": str(e)}
