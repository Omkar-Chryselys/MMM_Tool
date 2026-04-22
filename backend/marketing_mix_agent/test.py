"""
Quick functional check for the mmx package.
Run:  python test.py
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

print("Importing mmx package...")
from marketing_mix_agent.main import router
print("  router:", router)
print("  routes:", [r.path for r in router.routes])

# Build a minimal app with the router mounted at /mmx_agent_home
app = FastAPI()
app.include_router(router, prefix="/mmx_agent_home")
client = TestClient(app, raise_server_exceptions=False)

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"

def check(label: str, resp, expected_status: int = 200) -> bool:
    ok = resp.status_code == expected_status
    tag = PASS if ok else FAIL
    print(f"{tag}  [{resp.status_code}] {label}")
    if not ok:
        print(f"       body: {resp.text[:200]}")
    return ok

print("\n── Endpoints ───────────────────────────────")

# 1. Health
resp = client.get("/mmx_agent_home/health")
if check("GET /mmx_agent_home/health", resp):
    print(f"       {resp.json()}")

# 2. Sample queries
resp = client.get("/mmx_agent_home/api/sample-queries")
if check("GET /mmx_agent_home/api/sample-queries", resp):
    queries = resp.json().get("queries", [])
    print(f"       {len(queries)} sample queries loaded")
    if queries:
        print(f"       first: {queries[0]}")

# 3. Logs
resp = client.get("/mmx_agent_home/api/logs?limit=3")
if check("GET /mmx_agent_home/api/logs?limit=3", resp):
    entries = resp.json().get("entries", [])
    print(f"       {len(entries)} log entries returned")

# 4. Query - bad payload should 422
resp = client.post("/mmx_agent_home/api/query", json={})
check("POST /mmx_agent_home/api/query  (missing body -> 422)", resp, expected_status=422)

# 5. Custom prefix
app2 = FastAPI()
app2.include_router(router, prefix="/custom")
c2 = TestClient(app2, raise_server_exceptions=False)
resp = c2.get("/custom/health")
check("GET /custom/health  (custom prefix)", resp)

print("\n── Done ─────────────────────────────────────")
