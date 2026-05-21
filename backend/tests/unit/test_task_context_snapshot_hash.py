from app.services.task_context_service import calculate_context_snapshot_hash


def test_context_snapshot_hash_is_stable_for_equal_snapshots() -> None:
    first_snapshot = {
        "task": {
            "id": "11111111-1111-1111-1111-111111111111",
            "updated_at": "2026-05-17T10:00:00+00:00",
        },
        "readiness": {"has_briefing": True, "has_task_blocks": False},
    }
    same_snapshot_with_different_key_order = {
        "readiness": {"has_task_blocks": False, "has_briefing": True},
        "task": {
            "updated_at": "2026-05-17T10:00:00+00:00",
            "id": "11111111-1111-1111-1111-111111111111",
        },
    }

    first_hash = calculate_context_snapshot_hash(first_snapshot)
    second_hash = calculate_context_snapshot_hash(same_snapshot_with_different_key_order)

    assert first_hash == second_hash
    assert first_hash is not None
    assert len(first_hash) == 64
    int(first_hash, 16)


def test_context_snapshot_hash_changes_for_different_snapshots() -> None:
    first_snapshot = {"task": {"status": "ready_for_briefing"}}
    different_snapshot = {"task": {"status": "briefing_ready"}}

    first_hash = calculate_context_snapshot_hash(first_snapshot)
    different_hash = calculate_context_snapshot_hash(different_snapshot)

    assert first_hash != different_hash


def test_context_snapshot_hash_is_none_without_snapshot() -> None:
    assert calculate_context_snapshot_hash(None) is None
