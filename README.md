# todo-mcp

A session-scoped TODO management MCP server built with Python, SQLAlchemy, and SQLite.

## Installation

```bash
# Install globally as a tool
uv tool install /path/to/todo-mcp

# Or run directly without installing
uvx --from /path/to/todo-mcp todo-mcp
```

## MCP Client Configuration

After installing with `uv tool install`:

```json
{
  "mcpServers": {
    "todo-mcp": {
      "command": "todo-mcp"
    }
  }
}
```

Or without installing (using `uvx`):

```json
{
  "mcpServers": {
    "todo-mcp": {
      "command": "uvx",
      "args": ["--from", "/path/to/todo-mcp", "todo-mcp"]
    }
  }
}
```

## Features

- **Session-scoped TODOs** — Create sessions and scope tasks to them
- **Status management** — Track progress: `pending`, `in-progress`, `blocked`, `completed`
- **Annotations** — Add timestamped notes to any task
- **Tags & metadata** — Categorize with tags and flexible key/value metadata
- **Querying** — Filter tasks by status and tags
- **Reporting** — Generate "today" and "yesterday" activity reports
- **Global tools** — Query and manage TODOs across all sessions

## Tools

| Tool | Scope | Description |
|------|-------|-------------|
| `create_session` | — | Create a new session, returns UUID |
| `list_sessions` | — | List all sessions |
| `create_todo` | Session | Create a TODO in a session |
| `list_todos` | Session | List/filter TODOs in a session |
| `update_todo_status` | Session | Change TODO status |
| `add_annotation` | Session | Add a note to a TODO |
| `add_tags` | Session | Add tags to a TODO |
| `add_metadata` | Session | Add key/value metadata |
| `get_todo` | Session | Get a single TODO |
| `session_report` | Session | Activity report (today/yesterday) |
| `global_create_todo` | Global | Create a TODO (optionally session-scoped) |
| `global_list_todos` | Global | List all TODOs across sessions |
| `global_get_todo` | Global | Get any TODO by ID |
| `global_update_todo_status` | Global | Update any TODO's status |
| `global_add_annotation` | Global | Annotate any TODO |
| `global_report` | Global | Activity report across all sessions |
| `delete_todo` | Global | Delete a TODO |

## Configuration

The database is stored at `~/.todo-mcp/todos.db`. Override with:

```bash
export TODO_MCP_DB_DIR=/custom/path
```