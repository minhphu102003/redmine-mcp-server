# AI Agent CLI Integrations

Hướng dẫn kết nối Redmine MCP Server với các AI agent CLI. Mỗi CLI là một mục nhỏ trong file này.

| CLI | Hướng dẫn | Trạng thái |
|-----|-----------|------------|
| **Grok CLI** | [bên dưới](#grok-cli) | Sẵn sàng |
| **opencode** | [bên dưới](#opencode) | Sẵn sàng |

## Trước khi bắt đầu

- Server chạy **stateless Streamable HTTP** tại `/mcp` (protocol 2026-07-28). Không còn SSE (`/sse`) và không có chế độ `stdio` — mọi client đều kết nối qua HTTP.
- Endpoint chuẩn là `http://<host>:8000/mcp/` (có dấu `/` cuối). Gọi `/mcp` vẫn được nhưng server trả `307` sang `/mcp/`, tốn thêm một round-trip.
- Mặc định agent chỉ thấy **22 tool**. Muốn wiki/personnel/sheets/memory thì gửi header `X-MCP-Tools: wiki,personnel,sheets,memory` (tổng 42). Xem [tool groups](./mcp-tools.md#tool-groups-per-connection-filtering).
- Muốn server phục vụ luôn skill (SEP-2640) thay vì cài local: xem [Skills over MCP](./mcp-skills.md).
- Image public: `tobitobi123/redmine-mcp:latest` ([Docker Hub](https://hub.docker.com/repository/docker/tobitobi123/redmine-mcp/tags)).

| Auth mode | Header cần thiết |
|-----------|------------------|
| `dynamic` (khuyến nghị cho VPS/public) | `X-Redmine-URL` + `X-Redmine-API-Key` — **bắt buộc** |
| `legacy` (mặc định, local) | Không cần header |
| `oauth` | Client tự chạy browser flow ở lần dùng đầu |

---

## Grok CLI

Kết nối Grok (xAI) với Redmine MCP Server qua giao thức HTTP MCP.

### Yêu cầu

- Grok CLI đã cài đặt và đăng nhập: `grok --version`
- Redmine MCP Server đang chạy (mặc định tại `http://127.0.0.1:8000`)

### Cách nhanh (CLI)

```bash
grok mcp add redmine --transport http http://127.0.0.1:8000/mcp/ \
  -H "X-Redmine-URL: https://redmine.example.com" \
  -H "X-Redmine-API-Key: YOUR_PERSONAL_API_KEY" \
  -H "X-MCP-Tools: wiki,personnel,sheets,memory"
```

Lệnh này ghi vào `~/.grok/config.toml` (phạm vi user, dùng được ở mọi project). Muốn giới hạn trong project hiện tại, thêm `-s project` (ghi vào `.grok/config.toml` trong thư mục dự án).

### Cách thủ công (TOML)

Sửa `~/.grok/config.toml` (hoặc `.grok/config.toml` nếu dùng `-s project`):

```toml
[mcp_servers.redmine]
url = "http://127.0.0.1:8000/mcp/"
enabled = true

[mcp_servers.redmine.headers]
X-Redmine-URL = "https://redmine.example.com"
X-Redmine-API-Key = "YOUR_PERSONAL_API_KEY"
X-MCP-Tools = "wiki,personnel,sheets,memory"
```

### Xác minh

1. Kiểm tra server đã được load: `grok mcp list` và `grok inspect`
2. **Khởi động lại Grok** sau khi sửa config
3. Thử hỏi Grok: *"list redmine issues"* — nếu tool chạy được là thành công

### Troubleshooting

| Hiện tượng | Nguyên nhân | Xử lý |
|------------|-------------|-------|
| `401` trên `/.well-known/*` trong log server | Bước dò OAuth của Grok trước khi fallback sang headers | Bình thường, vô hại |
| `401` trên `POST /mcp` | Thiếu header, hoặc entry MCP có nhưng không có headers | Thêm `X-Redmine-URL` + `X-Redmine-API-Key`; xóa entry cũ bằng `grok mcp remove <tên>` |
| `307` rồi `200` trên `/mcp` | Client gọi `/mcp` thay vì `/mcp/` | Đổi URL sang `/mcp/` nếu client không tự follow redirect |
| `POST /mcp 200` + `ListToolsRequest` | Kết nối thành công | Không cần làm gì |

> **Lưu ý:** Định dạng `{"servers": {...}}` (`"type": "http"`, `"url"`, `"headers"`) là định dạng của VS Code (`.vscode/mcp.json`), **không phải** định dạng Grok CLI. Grok CLI dùng TOML trong `~/.grok/config.toml` như trên.

---

## opencode

Kết nối opencode với Redmine MCP Server qua HTTP MCP.

### Yêu cầu

- opencode v2 (`opencode --version`)
- Redmine MCP Server đang chạy (mặc định tại `http://127.0.0.1:8000`)

### Cấu hình

opencode v2 dùng **`mcp.servers`**. Sửa `~/.config/opencode/opencode.json` (Windows: `C:\Users\<user>\.config\opencode\opencode.json`):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "redmine": {
        "type": "remote",
        "url": "http://127.0.0.1:8000/mcp/",
        "headers": {
          "X-Redmine-URL": "https://redmine.example.com",
          "X-Redmine-API-Key": "YOUR_PERSONAL_API_KEY",
          "X-MCP-Tools": "wiki,personnel,sheets,memory"
        }
      }
    }
  },
  "experimental": {
    "mcp_skills": true
  }
}
```

- **`experimental.mcp_skills`** — bật đọc skill qua MCP (SEP-2640). Không có flag này opencode vẫn kết nối và dùng tool bình thường nhưng **bỏ qua** danh sách skill, không báo lỗi. Khi bật, skill hiện dạng `redmine:<tên-skill>` (namespace theo tên server) nên không đè lên skill cài local.
- **`X-MCP-Tools`** — tùy chọn; bỏ header thì chỉ có 22 tool mặc định.
- **Global**: config trên áp dụng cho mọi project.
- **Project**: đặt `opencode.json` ngay trong thư mục dự án — cấu hình project ghi đè global.
- **Không lộ key trong git**: dùng biến môi trường thay cho key dạng literal: `"X-Redmine-API-Key": "{env:REDMINE_API_KEY}"`.

Có thể thêm bằng CLI thay vì sửa tay:

```bash
opencode mcp add redmine --url http://127.0.0.1:8000/mcp/ \
  --header X-Redmine-URL=https://redmine.example.com \
  --header X-Redmine-API-Key=YOUR_PERSONAL_API_KEY \
  --header X-MCP-Tools=wiki,personnel,sheets,memory
```

### Xác minh

```bash
opencode mcp list                    # phải thấy: ✓ redmine connected
opencode api GET /api/mcp            # danh sách server + trạng thái
opencode api GET /api/skill          # có mcp_skills → thấy redmine:<skill>
```

Sau đó hỏi: *"list redmine issues"* — nếu tool chạy được là thành công.

### Troubleshooting

| Hiện tượng | Nguyên nhân | Xử lý |
|------------|-------------|-------|
| `401` trên `POST /mcp` | Thiếu header, hoặc `type` sai (`"http"` thay vì `"remote"`) | Dùng `"type": "remote"` + đủ 2 header `X-Redmine-*` |
| Tool không xuất hiện sau khi sửa config | opencode không hot-reload config | Khởi động lại opencode (hoặc `opencode api POST /api/location/reload`) |
| Chỉ thấy 22 tool | Chưa gửi `X-MCP-Tools` | Thêm header với `wiki,personnel,sheets,memory` để có 42 tool |
| Không thấy skill nào từ server | Thiếu `experimental.mcp_skills` | Bật flag rồi restart; xem [Skills over MCP](./mcp-skills.md) |
| Skill trùng tên với bản cài local | opencode namespace theo server | Bản từ MCP có dạng `redmine:<skill>` — chọn đúng bản bạn muốn |
