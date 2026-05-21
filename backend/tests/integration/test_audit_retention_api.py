from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_audit_retention_policy_endpoint_is_read_only_and_reports_critical_records() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/audit-retention/policy")

    assert response.status_code == 200, response.text
    body = response.json()
    tables = {record["table_name"] for record in body["critical_records"]}
    assert body["policy_version"] == "audit-retention-beta-v1"
    assert body["operational_delete_enabled"] is False
    assert body["delete_routes_present"] == []
    assert body["automatic_cleanup_enabled"] is False
    assert body["worker_scheduler_queue_enabled"] is False
    assert body["schema_change_deferred"] is True
    assert "remote_pull_requests" in tables
    assert "execution_artifacts" in tables
    assert "critical_records_still_have_cascade_foreign_keys" in body["warnings"]
