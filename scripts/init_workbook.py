"""Initialize or update the Excel test and evidence workbook."""

from __future__ import annotations

from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

HEADER_FILL = PatternFill(start_color="FF23395B", end_color="FF23395B", fill_type="solid")
HEADER_FONT = Font(color="FFFFFFFF", bold=True)

API_TEST_MATRIX_HEADERS = [
    "ID", "Area", "Method", "Endpoint", "Purpose", "Auth", "Required Headers",
    "Request Body / Params", "Expected HTTP", "Expected Response / Behaviour",
    "curl Example", "Test Type", "Actual HTTP", "Actual Response (sanitized)",
    "Evidence / Timestamp", "Result", "Notes / Preconditions",
]

API_TEST_MATRIX_ROWS = [
    ["API-001", "Health", "GET", "/health/live", "Liveness", "None", "Accept: application/json", "—", "200", '{"status":"ok"}', "curl -i http://localhost:8000/api/v1/health/live", "curl + integration", "", "", "", "Not run", "Process only; should not require DB."],
    ["API-002", "Health", "GET", "/health/ready", "DB readiness", "None", "Accept: application/json", "—", "200", '{"status":"ready","database":"ok"}', "curl -i http://localhost:8000/api/v1/health/ready", "curl + integration", "", "", "", "Not run", "Return 503 when DB is unavailable."],
    ["API-003", "OAuth", "GET", "/auth/linkedin/start", "Begin OAuth", "Local app auth if configured", "—", "—", "302", "Redirect to LinkedIn; correct client_id, callback, scopes, random state", "curl -i http://localhost:8000/api/v1/auth/linkedin/start", "Mock + curl", "", "", "", "Not run", "Do not save state value in evidence."],
    ["API-004", "OAuth", "GET", "/auth/linkedin/callback", "Successful callback", "One-time OAuth state", "—", "?code=MOCK_CODE&state=<valid-state>", "200", '{"status":"connected","provider":"linkedin"}', "curl -i 'http://localhost:8000/api/v1/auth/linkedin/callback?code=MOCK_CODE&state=$OAUTH_STATE'", "Mock integration", "", "", "", "Not run", "Mock provider in CI; live requires consent."],
    ["API-005", "OAuth", "GET", "/auth/linkedin/callback", "Reject invalid/replayed state", "None", "—", "?code=MOCK_CODE&state=wrong", "401", '{"detail":"Invalid or expired OAuth state"}', "curl -i 'http://localhost:8000/api/v1/auth/linkedin/callback?code=MOCK_CODE&state=wrong'", "Negative", "", "", "", "Not run", "Do not disclose whether state existed."],
    ["API-006", "Integration", "GET", "/integrations/linkedin", "Read connection status", "App auth", "Accept: application/json", "—", "200", '{"provider":"linkedin","status":"connected","scopes":["w_member_social"],"expires_at":"<ISO-8601>"}', "curl -i http://localhost:8000/api/v1/integrations/linkedin", "Integration", "", "", "", "Not run", "Must never return tokens."],
    ["API-007", "Integration", "DELETE", "/integrations/linkedin", "Disconnect", "App auth", "Accept: application/json", "—", "200", '{"status":"disconnected"}', "curl -i -X DELETE http://localhost:8000/api/v1/integrations/linkedin", "Integration", "", "", "", "Not run", "Local credential deletion; remote revoke only if supported."],
    ["API-008", "Posts", "POST", "/posts", "Create scheduled post", "App auth", "Content-Type: application/json; Idempotency-Key: test-001", '{"content":"Hello scheduler","scheduled_at":"2030-01-01T10:30:00+05:30"}', "201", '{"id":"<uuid>","status":"scheduled","scheduled_at":"2030-01-01T05:00:00Z","created_at":"<UTC>"}', "curl -i -X POST http://localhost:8000/api/v1/posts -H 'Content-Type: application/json' -H 'Idempotency-Key: test-001' -d '{\"content\":\"Hello scheduler\",\"scheduled_at\":\"2030-01-01T10:30:00+05:30\"}'", "Integration + curl", "", "", "", "Not run", "Use a future timestamp relative to test clock."],
    ["API-009", "Posts", "POST", "/posts", "Default schedule", "App auth", "Content-Type: application/json; Idempotency-Key: test-002", '{"content":"Default schedule"}', "201", "scheduled_at is approximately now + 2 minutes", "curl -i -X POST http://localhost:8000/api/v1/posts -H 'Content-Type: application/json' -H 'Idempotency-Key: test-002' -d '{\"content\":\"Default schedule\"}'", "Integration + curl", "", "", "", "Not run", "Allow clock tolerance; configurable default."],
    ["API-010", "Posts", "POST", "/posts", "Reject blank content", "App auth", "Content-Type: application/json; Idempotency-Key: test-003", '{"content":"   "}', "422", "Validation error identifies content", "curl -i -X POST http://localhost:8000/api/v1/posts -H 'Content-Type: application/json' -H 'Idempotency-Key: test-003' -d '{\"content\":\"   \"}'", "Negative", "", "", "", "Not run", ""],
    ["API-011", "Posts", "POST", "/posts", "Reject past schedule", "App auth", "Content-Type: application/json; Idempotency-Key: test-004", '{"content":"Past","scheduled_at":"2020-01-01T10:00:00Z"}', "422", "scheduled_at validation error", "curl -i -X POST http://localhost:8000/api/v1/posts -H 'Content-Type: application/json' -H 'Idempotency-Key: test-004' -d '{\"content\":\"Past\",\"scheduled_at\":\"2020-01-01T10:00:00Z\"}'", "Negative", "", "", "", "Not run", ""],
    ["API-012", "Posts", "POST", "/posts", "Idempotent repeated create", "App auth", "Content-Type: application/json; Idempotency-Key: test-005", "Repeat identical request with same key", "201 first; documented replay status", "Both responses return same post ID; one DB row", "curl -i -X POST http://localhost:8000/api/v1/posts -H 'Content-Type: application/json' -H 'Idempotency-Key: test-005' -d '{\"content\":\"Idempotency check\"}'", "Integration", "", "", "", "Not run", "Choose and document replay status (200 or 201)."],
    ["API-013", "Posts", "GET", "/posts", "List posts", "App auth", "Accept: application/json", "?status=scheduled&limit=20&offset=0", "200", '{"items":[...],"total":1,"limit":20,"offset":0}', "curl -i 'http://localhost:8000/api/v1/posts?status=scheduled&limit=20&offset=0'", "Integration", "", "", "", "Not run", "Owner scoping and pagination."],
    ["API-014", "Posts", "GET", "/posts/{post_id}", "Post detail", "App auth", "Accept: application/json", "UUID path parameter", "200", '{"id":"<uuid>","status":"scheduled","attempt_count":0}', "curl -i http://localhost:8000/api/v1/posts/$POST_ID", "Integration", "", "", "", "Not run", ""],
    ["API-015", "Posts", "POST", "/posts/{post_id}/cancel", "Cancel scheduled post", "App auth", "Content-Type: application/json", "{}", "200", '{"id":"<uuid>","status":"cancelled"}', "curl -i -X POST http://localhost:8000/api/v1/posts/$POST_ID/cancel -H 'Content-Type: application/json' -d '{}'", "Integration", "", "", "", "Not run", "Processing/published conflict should return 409."],
    ["API-016", "Posts", "POST", "/posts/{post_id}/retry", "Explicit retry", "App auth", "Content-Type: application/json", "{}", "202", '{"id":"<uuid>","status":"scheduled"}', "curl -i -X POST http://localhost:8000/api/v1/posts/$POST_ID/retry -H 'Content-Type: application/json' -d '{}'", "Integration", "", "", "", "Not run", "Never blindly retry publish_unknown."],
    ["API-017", "Attempts", "GET", "/posts/{post_id}/attempts", "Attempt history", "App auth", "Accept: application/json", "UUID path parameter", "200", '{"items":[{"attempt_number":1,"outcome":"retryable_error","http_status":503}]}', "curl -i http://localhost:8000/api/v1/posts/$POST_ID/attempts", "Integration", "", "", "", "Not run", "Sanitized error only."],
    ["API-018", "Operations", "GET", "/ops/dead-letter", "Dead-letter/unknown list", "Operator auth", "Accept: application/json", "?limit=20&offset=0", "200", '{"items":[...],"total":0}', "curl -i http://localhost:8000/api/v1/ops/dead-letter", "Integration", "", "", "", "Not run", "Unauthorized caller gets 401/403."],
    ["TEST-019", "Worker", "Internal", "Worker claim", "Concurrent claim", "Worker DB", "DB transaction", "Two workers contend for same due row", "N/A", "Only one lease owner for a post", "docker compose logs worker", "Concurrency test", "", "", "", "Not run", "Use FOR UPDATE SKIP LOCKED."],
    ["TEST-020", "Publishing", "External", "LinkedIn POST /rest/posts", "Live text publish", "LinkedIn OAuth", "Authorization; Linkedin-Version; X-Restli-Protocol-Version: 2.0.0; Content-Type", "Verified member author URN + text payload", "201 / documented success", "Post URN persisted; status published", "Worker-triggered; inspect sanitized result", "Live opt-in only", "", "", "", "Not run", "Mock pass is not live proof. User approval required."],
    ["TEST-021", "Retry", "Internal", "Retry policy", "Retry 429/5xx", "Worker", "Retry-After if supplied", "Simulate 429 then success", "N/A", "Bounded retry delay; attempt history recorded", "pytest -q tests", "Unit + integration", "", "", "", "Not run", ""],
    ["TEST-022", "Reliability", "Internal", "Ambiguous publish result", "Prevent duplicate on timeout", "Worker", "Provider request", "Simulate connection reset after send", "N/A", 'status="publish_unknown"; no second automatic POST', "pytest -q tests", "Unit + integration", "", "", "", "Not run", "Critical acceptance criterion."],
    ["TEST-023", "Security", "Internal", "Secret redaction", "No secrets in logs", "API + worker", "Log capture", "Inject sentinel secret values", "N/A", "Logs do not contain sentinel values", "pytest -q tests/security", "Unit", "", "", "", "Not run", ""],
]

RUN_EVIDENCE_HEADERS = [
    "Evidence ID", "API/Test ID", "Run Date UTC", "Environment",
    "Command / Postman Request", "Actual HTTP / Exit Code",
    "Sanitized Actual Response / Output", "Expected Result",
    "Pass/Fail/Blocked", "Evidence File / Screenshot", "Reviewer Notes",
]

RUN_EVIDENCE_ROWS = [
    ["EV-001", "API-001", "", "Docker local", "curl -i http://localhost:8000/api/v1/health/live", "", "", "HTTP 200 and status=ok", "Not run", "", "Paste sanitized output after running"],
    ["EV-002", "API-020", "", "LinkedIn live opt-in", "Worker-triggered test post", "", "", "LinkedIn confirms post and returned URN persisted", "Blocked", "", "Only after explicit user approval; never paste tokens"],
]

TASK_TRACKER_HEADERS = [
    "Task", "Name", "Deliverables", "Unit Tests", "Integration Tests",
    "curl Tests", "Postman Tests", "ASCII + Mermaid", "User Approval",
    "Status", "Review Notes",
]

TASK_TRACKER_ROWS = [
    ["1/12", "Repository reconnaissance and skeleton", "Minimal FastAPI skeleton, config, README, env template", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["2/12", "PostgreSQL, models, migrations", "Postgres, SQLAlchemy, Alembic, constraints, ERD", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["3/12", "OAuth start and state", "OAuth start endpoint, hashed one-time state", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["4/12", "OAuth callback and encrypted integration", "Callback, verified identity, token encryption, status/disconnect", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["5/12", "Post creation, validation, idempotency", "Create/list/get, schedule rules, idempotency", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["6/12", "Worker, row claiming, lease recovery", "Separate worker, SKIP LOCKED, leases", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["7/12", "LinkedIn client and text publishing", "httpx client, headers, payload, response mapping", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["8/12", "State machine, attempts, retry, unknown outcomes", "Backoff, attempt audit, publish_unknown", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["9/12", "Post management and operator APIs", "Cancel/retry/attempts/dead-letter", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["10/12", "Observability and security", "Correlation ID, redaction, health, security checks", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["11/12", "Docker, Postman, curl and workbook", "Compose, Postman collection, smoke script, evidence", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
    ["12/12", "Full regression and handoff", "README, full test report, final review; no commit/push", "Pending", "Pending", "Pending", "Pending", "Required", "Pending", "Not started", "Stop for review before next task"],
]


def _style_sheet(ws, headers: list[str], rows: list[list[str]]) -> None:
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for row in rows:
        ws.append(row)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=len(rows) + 1, column=len(headers)).coordinate}"


def build_workbook(path: Path) -> None:
    """Create the initial evidence workbook."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    ws_matrix = wb.active
    ws_matrix.title = "API Test Matrix"
    _style_sheet(ws_matrix, API_TEST_MATRIX_HEADERS, API_TEST_MATRIX_ROWS)

    ws_evidence = wb.create_sheet("Run Evidence")
    _style_sheet(ws_evidence, RUN_EVIDENCE_HEADERS, RUN_EVIDENCE_ROWS)

    ws_tracker = wb.create_sheet("12 Task Tracker")
    _style_sheet(ws_tracker, TASK_TRACKER_HEADERS, TASK_TRACKER_ROWS)

    wb.save(path)


if __name__ == "__main__":
    target = Path("docs/evidence/linkedin_scheduler_test_workbook.xlsx")
    build_workbook(target)
    print(f"Created {target}")
