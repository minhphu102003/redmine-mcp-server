# bug-from-screenshot skill

A user-facing agent skill that turns a screenshot attached in chat into a Redmine **Bug** issue — with the original image uploaded and embedded in the issue description. The tester only attaches the image and confirms one draft; the agent does the rest.

> Agent (LLM) instruction file: [`SKILL.md`](./SKILL.md). This README is for **humans** — installation, usage and troubleshooting.

---

## 1. How the skill works

| Step | Who | What happens |
|---|---|---|
| 1 | Tester | Attaches an image in chat (+ a short note if needed) |
| 2 | Agent | Reads the image with a vision model; asks only for what the image cannot tell (steps, expected, priority, module) |
| 3 | Agent | Drafts `[Module] [<Tracker>] title` — the label follows the tracker the tester picks (BUG / Enhancement / Testing Task) — plus the standard English description, embeds `!<filename>!` |
| 4 | Tester | Confirms the draft in one click/reply |
| 5 | Agent | Uploads the original file to Redmine (`/uploads.json`) with a self-contained command (Step 4a) — the API key stays in an env var or the local MCP config, never in chat |
| 6 | Agent | Creates the issue via the Redmine MCP (`tracker = Bug`, `uploads` with the returned token), reads it back, and reports the link |

The MCP server runs remotely and cannot read files on the tester's disk — that is why step 5 runs locally on the tester's machine. Everything else goes through the MCP tools.

### OpenCode chưa hỗ trợ chính thức "skill over MCP"

OpenCode **không** hỗ trợ chính thức skill phục vụ qua MCP (`experimental.mcp_skills` chỉ là thử nghiệm, không nằm trong contract phát hành). Vì vậy cách dùng chuẩn là **cài skill về máy** bằng installer ở mục 2 — skill nằm trong `%USERPROFILE%\.config\opencode\skills\bug-from-screenshot`, hoạt động với mọi phiên bản OpenCode, không phụ thuộc image server.

Server vẫn có thể serve skill này như MCP resource (`redmine:bug-from-screenshot`, `skill://bug-from-screenshot/upload-attachment.ps1`), nhưng đó là đường dự phòng/đường thử nghiệm, không phải đường cài đặt khuyến nghị — và `skill://` là đường dẫn ảo, không có file thật để PowerShell chạy.

Vì vậy skill **không phụ thuộc vào script**: bước upload chính (Step 4a) là một lệnh PowerShell tự chứa, tự đọc credential từ `REDMINE_URL`/`REDMINE_API_KEY` hoặc từ header `X-Redmine-*` trong config OpenCode, rồi upload và in token. Lệnh này chạy giống nhau trên client cũ và client mới, cài local hay nạp qua MCP — không cần materialize, không cần nâng cấp client. Script `.ps1` chỉ còn là shortcut tuỳ chọn cho máy đã cài local.

Lưu ý vận hành: muốn thấy `bug-from-screenshot` qua MCP thì image phải có skill và phải rebuild + deploy lại; còn cài local bằng installer thì dùng được ngay, không cần đợi server.

---

## 2. Installation

### One command, this skill only (recommended)

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 | iex
```

It downloads **only** `bug-from-screenshot` (`SKILL.md` + `upload-attachment.ps1`) into `%USERPROFILE%\.config\opencode\skills\bug-from-screenshot` — the global folder OpenCode Desktop and the CLI scan automatically. Nothing else to configure: the skill appears on its own (run `/reload` if the list has not refreshed yet). It also works offline from a checkout (`.\scripts\install-skill-bug-from-screenshot.ps1`), and `-Uninstall` removes it.

### One-liner installer (all QA skills)

```powershell
# Testers: installs this skill (with the upload helper) alongside the other QA skills
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-tester.ps1 | iex
```

### Manual copy

```bash
cp -r <path-to-this-repo>/skills/bug-from-screenshot .agents/skills/
```

Copy the **whole folder** — `upload-attachment.ps1` must sit next to `SKILL.md`. Then **restart your agent**.

### Prerequisites (set up once per machine, by an admin)

- A **vision model** selected in OpenCode (free options on the `opencode` provider: `nemotron-3.5-super-vl-free`, `deepseek-v4.1-flash-free`, `mimo-v2.6-flash-free`, `muse-ember-1.1-free`, …). Text-only models cannot see the screenshot.
- Redmine MCP connected; `redmine-init` already run (reporter memory).
- Upload credentials reachable **without typing the key anywhere**:
  - Preferred: user env vars `REDMINE_URL` and `REDMINE_API_KEY` (set once in Windows Environment Variables, then restart OpenCode).
  - Fallback: the helper reads `X-Redmine-URL` / `X-Redmine-API-Key` from the local OpenCode MCP config (`%USERPROFILE%\.config\opencode\opencode.json`) — values stay inside the script, never in chat.
- The Redmine API key must be allowed to create issues and attachments, and REST API must be enabled on the Redmine instance.

### Check your setup (prints no secrets)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .agents\skills\bug-from-screenshot\upload-attachment.ps1 -CheckOnly
```

`{"configured":true,"source":"env"}` means you are ready.

---

## 3. Usage

### Tạo bug từ ảnh chụp

> (đính kèm ảnh vào chat) "tạo bug từ ảnh này"
> "bug từ screenshot này, expected là …"
> "log bug kèm ảnh chụp"

### Câu hỏi skill sẽ hỏi (chỉ khi ảnh không tự trả lời được)

1. Các bước tái hiện (Steps to reproduce)?
2. Kết quả mong đợi (Expected result)?
3. Mức độ ưu tiên? (High / Medium / Low)
4. Module nào?
5. Ảnh có chứa token/mật khẩu/thông tin cá nhân cần che trước không?

### Kết quả

- Issue Redmine mới với tracker tester chọn (Bug / Enhancement / Testing Task), subject `[Module] [<Tracker>] …` tương ứng
- Ảnh gốc đính kèm trong issue **và hiển thị inline trong description**
- Agent trả link issue để bạn kiểm tra

---

## 4. Troubleshooting

| Problem | Fix |
|---|---|
| Agent nói không thấy ảnh / chỉ thấy ghi chú | Đang dùng model text-only — đổi sang model vision (mục Prerequisites) |
| "configured": false | Admin set env `REDMINE_URL` + `REDMINE_API_KEY` (User) rồi khởi động lại OpenCode |
| Không lấy được đường dẫn file ảnh (dán từ clipboard) | Lưu ảnh vào một thư mục (ví dụ thư mục `bug-evidence` trong project) rồi attach lại file đó |
| Upload HTTP 401/403 | API key sai/thiếu quyền — nhờ admin kiểm tra lại key |
| Upload HTTP 422 | Ảnh vượt giới hạn dung lượng của Redmine — gửi bản đã cắt/nén |
| Issue tạo được nhưng chưa có ảnh | Agent sẽ báo rõ — đính kèm thủ công trên web Redmine, hoặc chạy lại sau khi sửa lỗi upload |

---

## 5. Keeping the skill up to date

```bash
git pull --rebase
# re-run installer
```

Restart agent after update.
