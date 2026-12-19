from app import app
from rishi.sandbox import execute_python_tests, execute_sandbox_sql


def test_login_routes_rishi_vs_muskan():
    c = app.test_client()
    r_rishi = c.post("/login", data={"student_name": "Rishi"}, follow_redirects=False)
    assert r_rishi.status_code == 302
    assert "/rishi" in r_rishi.headers["Location"]

    r_muskan = c.post("/login", data={"student_name": "Muskan"}, follow_redirects=False)
    assert r_muskan.status_code == 302
    assert r_muskan.headers["Location"].endswith("/")


def test_rishi_pages_return_200():
    c = app.test_client()
    for url in [
        "/rishi/",
        "/rishi/lab",
        "/rishi/questions",
        "/rishi/concepts",
        "/rishi/design",
        "/rishi/mentor",
        "/rishi/mock",
        "/rishi/tracker",
        "/rishi/api/flashcards/export.csv",
    ]:
        r = c.get(url)
        assert r.status_code == 200, f"{url} returned {r.status_code}"


def test_sql_sandbox_execution_and_guard():
    ok_res = execute_sandbox_sql("SELECT dept, COUNT(*) AS c FROM employees GROUP BY dept")
    assert ok_res["ok"] is True
    assert ok_res["row_count"] == 3

    warn_res = execute_sandbox_sql("SELECT * FROM users")
    assert warn_res["ok"] is True
    assert any("SELECT *" in w for w in warn_res["warnings"])

    bad_res = execute_sandbox_sql("DROP TABLE employees")
    assert bad_res["ok"] is False


def test_python_sandbox_runner():
    code = "def dedupe_latest(records):\n    best = {}\n    for r in records:\n        if r['id'] not in best or r['ts'] > best[r['id']]['ts']:\n            best[r['id']] = r\n    return [best[k] for k in sorted(best)]"
    res = execute_python_tests(code, [
        {"call": "dedupe_latest([{'id':'a','ts':1},{'id':'a','ts':3}])", "expected": [{"id": "a", "ts": 3}]}
    ])
    assert res["ok"] is True and res["passed"] == 1

    bad = execute_python_tests("import os\nos.system('echo hi')", [])
    assert bad["ok"] is False


def test_rishi_exp_band_api():
    c = app.test_client()
    assert c.post("/rishi/api/exp-band", json={"exp_band": "4-6"}).status_code == 200
    assert c.post("/rishi/api/exp-band", json={"exp_band": "99-100"}).status_code == 400
