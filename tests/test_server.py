"""Integration tests for the TODO MCP server."""

import asyncio
import os
import tempfile

# Use a temporary database for testing
TEST_DB_DIR = tempfile.mkdtemp()
os.environ["TODO_MCP_DB_DIR"] = TEST_DB_DIR

from todo_mcp.server import (
    create_session,
    list_sessions,
    create_todo,
    list_todos,
    update_todo_status,
    add_annotation,
    add_tags,
    add_metadata,
    get_todo,
    session_report,
    global_create_todo,
    global_list_todos,
    global_get_todo,
    global_update_todo_status,
    global_add_annotation,
    global_report,
    delete_todo,
)


async def test_full_workflow():
    print("=== Testing TODO MCP Server ===\n")

    # 1. Create a session
    print("1. Creating session...")
    session = await create_session(name="Test Session")
    assert session["name"] == "Test Session"
    assert "id" in session
    session_id = session["id"]
    print(f"   Session created: {session_id}")

    # 2. List sessions
    print("2. Listing sessions...")
    sessions = await list_sessions()
    assert len(sessions) >= 1
    print(f"   Found {len(sessions)} session(s)")

    # 3. Create a TODO in session
    print("3. Creating session-scoped TODO...")
    todo = await create_todo(
        session_id=session_id,
        summary="Implement feature X",
        tags=["backend", "urgent"],
        metadata={"priority": "high", "sprint": "42"},
    )
    assert todo["summary"] == "Implement feature X"
    assert todo["status"] == "pending"
    assert "backend" in todo["tags"]
    assert "urgent" in todo["tags"]
    assert todo["metadata"]["priority"] == "high"
    todo_id = todo["id"]
    print(f"   TODO created: {todo_id}")

    # 4. Update status
    print("4. Updating TODO status...")
    updated = await update_todo_status(session_id=session_id, todo_id=todo_id, status="in-progress")
    assert updated["status"] == "in-progress"
    print(f"   Status updated to: {updated['status']}")

    # 5. Add annotation
    print("5. Adding annotation...")
    annotated = await add_annotation(session_id=session_id, todo_id=todo_id, content="Started working on this")
    assert len(annotated["annotations"]) == 1
    assert annotated["annotations"][0]["content"] == "Started working on this"
    print(f"   Annotation added: {annotated['annotations'][0]['content']}")

    # 6. Add more tags
    print("6. Adding tags...")
    tagged = await add_tags(session_id=session_id, todo_id=todo_id, tags=["python"])
    assert "python" in tagged["tags"]
    print(f"   Tags: {tagged['tags']}")

    # 7. Add metadata
    print("7. Adding metadata...")
    meta = await add_metadata(session_id=session_id, todo_id=todo_id, metadata={"assignee": "dev1"})
    assert meta["metadata"]["assignee"] == "dev1"
    print(f"   Metadata: {meta['metadata']}")

    # 8. Get single TODO
    print("8. Getting TODO...")
    got = await get_todo(session_id=session_id, todo_id=todo_id)
    assert got["id"] == todo_id
    print(f"   Got: {got['summary']}")

    # 9. List TODOs with filters
    print("9. Filtering TODOs by status...")
    filtered = await list_todos(session_id=session_id, status="in-progress")
    assert len(filtered) >= 1
    print(f"   Found {len(filtered)} in-progress TODO(s)")

    print("   Filtering by tags...")
    filtered_tags = await list_todos(session_id=session_id, tags=["backend"])
    assert len(filtered_tags) >= 1
    print(f"   Found {len(filtered_tags)} TODO(s) with 'backend' tag")

    # 10. Create another TODO
    print("10. Creating another TODO...")
    todo2 = await create_todo(
        session_id=session_id,
        summary="Write tests",
        tags=["testing"],
        status="pending",
    )
    print(f"   TODO 2 created: {todo2['id']}")

    # 11. Session report
    print("11. Generating session report (today)...")
    report = await session_report(session_id=session_id, period="today")
    assert report["summary"]["todos_created"] >= 2
    print(f"   Report: {report['summary']}")

    # 12. Global TODO (no session)
    print("12. Creating global TODO...")
    global_todo = await global_create_todo(
        summary="Global maintenance task",
        tags=["ops"],
    )
    assert global_todo["session_id"] is None
    global_todo_id = global_todo["id"]
    print(f"   Global TODO: {global_todo_id}")

    # 13. Global list
    print("13. Listing all TODOs globally...")
    all_todos = await global_list_todos()
    assert len(all_todos) >= 3
    print(f"   Total TODOs: {len(all_todos)}")

    # 14. Global get
    print("14. Getting global TODO...")
    got_global = await global_get_todo(todo_id=global_todo_id)
    assert got_global["summary"] == "Global maintenance task"
    print(f"   Got: {got_global['summary']}")

    # 15. Global update status
    print("15. Updating global TODO status...")
    updated_global = await global_update_todo_status(todo_id=global_todo_id, status="completed")
    assert updated_global["status"] == "completed"
    print(f"   Status: {updated_global['status']}")

    # 16. Global annotation
    print("16. Adding global annotation...")
    ann_global = await global_add_annotation(todo_id=global_todo_id, content="Done!")
    assert len(ann_global["annotations"]) == 1
    print(f"   Annotation: {ann_global['annotations'][0]['content']}")

    # 17. Global report
    print("17. Generating global report...")
    g_report = await global_report(period="today")
    assert g_report["summary"]["todos_created"] >= 3
    print(f"   Global report: {g_report['summary']}")

    # 18. Delete TODO
    print("18. Deleting TODO...")
    deleted = await delete_todo(todo_id=todo2["id"], session_id=session_id)
    assert deleted["deleted"] == todo2["id"]
    print(f"   Deleted: {deleted['deleted']}")

    # 19. Verify deletion
    remaining = await list_todos(session_id=session_id)
    assert all(t["id"] != todo2["id"] for t in remaining)
    print(f"   Remaining TODOs in session: {len(remaining)}")

    # 20. Error handling
    print("19. Testing error cases...")
    err = await create_todo(session_id="nonexistent-id", summary="Should fail")
    assert "error" in err
    print(f"   Expected error: {err['error']}")

    err2 = await update_todo_status(session_id=session_id, todo_id="bad-id", status="pending")
    assert "error" in err2
    print(f"   Expected error: {err2['error']}")

    print("\n=== All tests passed! ===")


if __name__ == "__main__":
    asyncio.run(test_full_workflow())
