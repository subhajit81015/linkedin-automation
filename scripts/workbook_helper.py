"""Reusable helpers to update the test and evidence Excel workbook."""

from __future__ import annotations

from pathlib import Path
from openpyxl import load_workbook

DEFAULT_WORKBOOK = Path("docs/evidence/linkedin_scheduler_test_workbook.xlsx")


def _update_row_by_key(
    ws,
    key_col: int,
    key_value: str,
    updates: dict[str, str],
) -> None:
    headers = {
        str(ws.cell(row=1, column=c).value): c
        for c in range(1, ws.max_column + 1)
    }
    for row_idx in range(2, ws.max_row + 1):
        if str(ws.cell(row=row_idx, column=key_col).value) == key_value:
            for col_name, value in updates.items():
                if col_name not in headers:
                    raise KeyError(f"Column {col_name!r} not found in sheet {ws.title!r}")
                ws.cell(row=row_idx, column=headers[col_name], value=value)
            return
    raise KeyError(f"Row {key_value!r} not found in sheet {ws.title!r}")


def update_task_1_evidence(workbook_path: Path = DEFAULT_WORKBOOK) -> None:
    """Record Task 1 verified test, curl, and tracker evidence."""
    wb = load_workbook(workbook_path)

    _update_row_by_key(
        wb["API Test Matrix"],
        key_col=1,
        key_value="API-001",
        updates={
            "Actual HTTP": "200",
            "Actual Response (sanitized)": '{"status":"ok"}',
            "Evidence / Timestamp": "2026-12-11T15:30:17Z (Local uvicorn + TestClient)",
            "Result": "Pass",
        },
    )

    _update_row_by_key(
        wb["Run Evidence"],
        key_col=1,
        key_value="EV-001",
        updates={
            "Run Date UTC": "2026-12-11T15:30:17Z",
            "Environment": "Local uvicorn (127.0.0.1:8000)",
            "Command / Postman Request": "C:\\WINDOWS\\system32\\curl.exe -s -i -H \"Accept: application/json\" http://127.0.0.1:8000/api/v1/health/live",
            "Actual HTTP / Exit Code": "HTTP 200 / Exit 0",
            "Sanitized Actual Response / Output": '{"status":"ok"}',
            "Pass/Fail/Blocked": "Pass",
            "Evidence File / Screenshot": "docs/tasks/task-01-reconnaissance-and-skeleton.md",
            "Reviewer Notes": "Verified via pytest (17 unit, 1 integration) and curl.exe. Postman not run (collection added in Task 11; newman CLI not installed).",
        },
    )

    _update_row_by_key(
        wb["12 Task Tracker"],
        key_col=1,
        key_value="1/12",
        updates={
            "Unit Tests": "17 passed / 0 failed",
            "Integration Tests": "1 passed / 0 failed",
            "curl Tests": "1 passed / 0 failed (API-001)",
            "Postman Tests": "Not run (collection scheduled for Task 11; newman not installed)",
            "ASCII + Mermaid": "Included (docs/tasks/task-01-reconnaissance-and-skeleton.md)",
            "User Approval": "Pending",
            "Status": "Awaiting review",
            "Review Notes": "uv configured (uv.lock, .python-version); stop for APPROVE TASK 1",
        },
    )

    wb.save(workbook_path)


def _upsert_evidence_row(ws, row_values: list[str]) -> None:
    evidence_id = row_values[0]
    for row_idx in range(2, ws.max_row + 1):
        if str(ws.cell(row=row_idx, column=1).value) == evidence_id:
            for col_idx, val in enumerate(row_values, start=1):
                ws.cell(row=row_idx, column=col_idx, value=val)
            return
    ws.append(row_values)


def update_task_2_evidence(workbook_path: Path = DEFAULT_WORKBOOK) -> None:
    """Record Task 2 verified tests, curl checks, and honest Docker DB gap."""
    wb = load_workbook(workbook_path)

    _update_row_by_key(
        wb["12 Task Tracker"],
        key_col=1,
        key_value="1/12",
        updates={
            "User Approval": "Approved",
            "Status": "Done",
            "Review Notes": "User instructed to proceed to next task",
        },
    )

    _update_row_by_key(
        wb["API Test Matrix"],
        key_col=1,
        key_value="API-002",
        updates={
            "Actual HTTP": "200 (DB up); 503 (DB unavailable)",
            "Actual Response (sanitized)": '{"status":"ready","database":"ok"}',
            "Evidence / Timestamp": "2026-12-11T15:59:31Z (PostgreSQL Docker localhost:5433/devdb + curl + pytest)",
            "Result": "Pass",
        },
    )

    _upsert_evidence_row(
        wb["Run Evidence"],
        [
            "EV-003",
            "API-002",
            "2026-12-11T15:59:31Z",
            "Local uvicorn (127.0.0.1:8009) + Docker PostgreSQL (localhost:5433/devdb)",
            'C:\\WINDOWS\\system32\\curl.exe -s -i -H "Accept: application/json" http://127.0.0.1:8009/api/v1/health/ready',
            "HTTP 200 / Exit 0",
            '{"status":"ready","database":"ok"}',
            "HTTP 200 when DB up; HTTP 503 when DB unavailable",
            "Pass",
            "docs/tasks/task-02-postgresql-models-migrations.md",
            "Verified 200 ready against PostgreSQL container on localhost:5433/devdb and 503 not_ready when DB unreachable. Alembic upgrade/downgrade and all constraints verified by pytest.",
        ],
    )

    _update_row_by_key(
        wb["12 Task Tracker"],
        key_col=1,
        key_value="2/12",
        updates={
            "Unit Tests": "23 passed / 0 failed",
            "Integration Tests": "4 passed / 0 failed",
            "curl Tests": "3 passed / 0 failed (/health/live 200, /health/ready 200 with DB & 503 without DB)",
            "Postman Tests": "Not run (collection scheduled for Task 11; newman not installed)",
            "ASCII + Mermaid": "Included (docs/tasks/task-02-postgresql-models-migrations.md)",
            "User Approval": "Pending",
            "Status": "Awaiting review",
            "Review Notes": "Verified against PostgreSQL container on localhost:5433/devdb; container restart persistence via Compose CLI pending Docker Desktop CLI access; stop for APPROVE TASK 2",
        },
    )

    wb.save(workbook_path)


if __name__ == "__main__":
    update_task_1_evidence()
    update_task_2_evidence()
    print("Updated Task 1 & 2 evidence in workbook.")
