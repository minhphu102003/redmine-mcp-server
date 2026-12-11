# Google Sheets Schema

Testers only. Maps Redmine projects to QA spreadsheets. Stored in server-side memory under the key `.google-sheets`.

## Service Account

`redmine-mcp-sheets@robotic-jet-430316-k5.iam.gserviceaccount.com`

Users create their own Google Sheet and share it with this email (Editor permission).

## Schema

```json
{
  "projects": [
    {
      "redmine_project_id": 12,
      "redmine_project_name": "Example Project",
      "spreadsheet_id": "abc123XYZ",
      "spreadsheet_url": "https://docs.google.com/spreadsheets/d/abc123XYZ/edit",
      "spreadsheet_title": "Example Project - QA Test Management",
      "sheets": {
        "testcases": "TestCases",
        "bugs": "Bugs"
      },
      "us_color_index": 0,
      "us_id_counter": 1
    }
  ],
  "fetched_at": "2026-08-29T00:00:00Z"
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `projects` | array | yes | One mapping per Redmine project. |
| `redmine_project_id` | int | yes | Must match `project.id` in `.redmine`. |
| `redmine_project_name` | string | yes | Redmine project name. |
| `spreadsheet_id` | string | yes | Google Sheets ID (between `/d/` and `/edit`). |
| `spreadsheet_url` | string | yes | Full spreadsheet URL. |
| `spreadsheet_title` | string | no | Spreadsheet title, when known. |
| `sheets.testcases` | string | yes | TestCases tab name (default `TestCases`). |
| `sheets.bugs` | string | yes | Bugs tab name (default `Bugs`). |
| `us_color_index` | int | yes | Palette index 0-7 for US header colors; auto-incremented by `create_test_cases_on_sheet`. |
| `us_id_counter` | int | yes | Next US number (`US-1`, `US-2`, ...); auto-incremented by `create_test_cases_on_sheet`. |
| `fetched_at` | string | yes | ISO 8601 UTC timestamp of the last refresh (TTL 14 days). |

## Rules

- One mapping per Redmine project; a tester can map multiple projects.
- Never store secrets. The service account email is safe to keep; its key stays server-side.
- Strip `<insecure-content-...>` wrapper tags from names before saving.
- `us_color_index` and `us_id_counter` must exist; the test-case tool reads and increments them.
