Codex 專案設定指南
參考資料：

OpenAI Codex Config basics：https://developers.openai.com/codex/config-basic
OpenAI Codex Configuration Reference：https://developers.openai.com/codex/config-reference
OpenAI Codex Advanced Configuration：https://developers.openai.com/codex/config-advanced
OpenAI Codex MCP：https://developers.openai.com/codex/mcp
OpenAI Codex Hooks：https://developers.openai.com/codex/hooks
OpenAI Codex Agent Skills：https://developers.openai.com/codex/skills
OpenAI Codex Subagents：https://developers.openai.com/codex/subagents
一、概述
在專案中導入 Codex 的重點，建議把 Codex 的設定拆成幾個層次：

AGENTS.md：提供專案脈絡、架構原則、開發規範與任務約束。
~/.codex/config.toml：使用者層級設定，放個人預設模型、approval policy、sandbox policy、MCP、profiles 等。
.codex/config.toml：專案層級覆蓋設定，放團隊共用、與專案相關的設定。
.codex/hooks.json 或 .codex/config.toml 內的 [hooks]：定義 Codex 生命週期中的自動化檢查。
.agents/skills/：封裝可重複使用的工作流程與專門能力。
.codex/agents/ 或 config.toml 的 [agents]：定義專門用途的 subagents。
MCP 設定：讓 Codex 存取外部文件、設計工具、瀏覽器、自動化工具或內部開發服務。
二、建議的專案資料夾結構
以下是一個偏完整的 Codex 專案設定範例。實務上不需要一次全部建立，可以依照專案規模逐步導入。

your-project/
├── AGENTS.md
├── .gitignore
│
├── .codex/
│   ├── config.toml
│   ├── hooks.json
│   │
│   ├── rules/
│   │   ├── api.md
│   │   ├── db.md
│   │   ├── naming.md
│   │   └── security.md
│   │
│   ├── hooks/
│   │   ├── pre_tool_use_policy.py
│   │   ├── lint.sh
│   │   ├── security-check.sh
│   │   └── stop-validation.sh
│   │
│   └── agents/
│       ├── db-agent.md
│       ├── api-agent.md
│       └── security-agent.md
│
├── .agents/
│   └── skills/
│       ├── deploy/
│       │   └── SKILL.md
│       ├── review/
│       │   └── SKILL.md
│       ├── migrate/
│       │   └── SKILL.md
│       └── create-pr/
│           └── SKILL.md
│
├── docs/
│   └── codex/
│       ├── workflows/
│       │   ├── fix-issue.md
│       │   ├── release-note.md
│       │   └── prepare-deploy.md
│       └── checklists/
│           ├── review-checklist.md
│           └── deployment-checklist.md
│
├── src/
├── tests/
└── docs/
結構設計原則
專案脈絡放在 AGENTS.md

AGENTS.md 應該是 Codex 進入專案時最先閱讀的高價值 context。它不應該只是 README 的複製，而應該包含架構理由、不可違反的限制、開發流程、domain rules 與 review 重點。

執行設定放在 .codex/config.toml

專案層級的 model、approval、sandbox、hooks、MCP、profiles 等設定，建議集中於 .codex/config.toml。其中涉及個人憑證、provider、通知、telemetry 或本機私有設定者，應放在 ~/.codex/config.toml。

可重複工作流程放在 .agents/skills/

如果某個任務常常重複，例如 code review、migration、deployment、issue 修復，就適合封裝成 skill。

防呆與驗證放在 Hooks

不應該靠開發者或 Codex 記住的規則，例如禁止讀取敏感檔、禁止危險指令、提交前格式檢查、停止前驗證等，適合用 Hooks 固化。

複雜任務才使用 subagents

Subagents 適合大型探索、多模組分析、平行 review、跨領域檢查等情境。小型專案不必一開始就導入。

三、設定檔詳細說明
3.1 AGENTS.md
功能定位
AGENTS.md 是提供給 Codex 的專案指令與上下文文件。它的目的不是取代 README，而是讓 Codex 理解專案中「很重要但不一定能從程式碼直接推導出來」的資訊。

適合放入的內容
架構決策原因
Domain 規則
不可違反的限制
專案內部慣例
開發流程與交付要求
Review 時特別要注意的事項
測試策略與品質門檻
安全與敏感資訊處理規範
不建議放入的內容
太基本的 build 指令
套件清單
可由專案結構直接看出的資料夾說明
README 已完整記錄的操作流程
太短期、太局部、個人化的筆記
API key、密碼、token、私鑰或連線字串
設計原則
只寫高價值 context

內容應偏向「為什麼這樣設計」與「有哪些不可違反的規則」，而不是單純列出檔案結構。

聚焦不可推導資訊

如果 Codex 可以從 code、tests、config 或目錄結構自動看出，就不要在這裡重複寫。

保持可維護

AGENTS.md 太長會降低可讀性。建議把全域規則放在根目錄 AGENTS.md，細節規範放到 .codex/rules/ 或 docs/codex/，再由 AGENTS.md 引用。

使用明確語氣

對於安全、架構、資料一致性、測試要求，使用「必須」、「禁止」、「不可」等明確字眼，避免模糊指令。

範例
# Project Instructions

## Architecture

本系統採用 Clean Architecture。

- API Layer 不可直接存取資料庫
- 所有資料存取必須透過 Application Service 與 Repository
- Domain Model 不可依賴 Infrastructure
- Infrastructure 可以依賴 Application interface，但不可反向依賴

## Domain Rules

- 所有金額欄位必須四捨五入至小數點後兩位
- 不允許建立負數交易
- 匯入資料時，原始來源欄位不可被覆蓋
- 修改交易狀態時，必須保留 audit trail

## Constraints

- legacy_table 不可修改 schema
- 既有外部報表依賴固定欄位名稱，禁止任意 rename
- 所有 SQL Server Stored Procedure 需維持向下相容
- 不可在 production script 中使用 destructive migration

## Coding Conventions

- C# public member 使用 PascalCase
- private field 使用 _camelCase
- API response 必須使用統一 envelope
- 所有例外必須記錄 log
- 不可吞掉 exception 後直接回傳成功

## Testing Requirements

- 修改 domain rule 時必須補 unit test
- 修改 API contract 時必須更新 integration test
- 修 bug 時必須新增 regression test
- 無法補測試時，必須在最終回覆中說明原因

## Development Flow

- 禁止直接 push 到 main
- 所有修改必須經過 Pull Request
- 修改資料庫 schema 時，必須同步更新 migration 與 deployment note
- 完成任務前，必須檢查 git diff 並摘要主要變更
實務建議
AGENTS.md 可以視為專案的 AI 協作守則。企業系統特別適合把以下內容放進去：

架構守則
Domain 不變量
安全規範
PR 檢查要求
測試最低門檻
禁止操作清單
3.2 ~/.codex/config.toml
功能定位
~/.codex/config.toml 是使用者層級的 Codex 設定檔。它適合存放個人偏好與本機環境設定，例如預設模型、approval policy、sandbox policy、profiles、MCP、provider、本機通知、credential 相關設定等。

此檔案通常不屬於專案，不應提交到版本控制。

常見用途
設定預設模型
設定 approval policy
設定 sandbox mode
設定 user-level MCP server
設定 model provider 或 base URL
設定個人 profiles
設定本機通知或 telemetry
範例
model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "workspace-write"

[profiles.fast]
model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "workspace-write"

[profiles.review]
model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "read-only"

[mcp_servers.github]
command = "npx"
args = ["-y", "@modelcontextprotocol/server-github"]
env = { GITHUB_PERSONAL_ACCESS_TOKEN = "${GITHUB_PERSONAL_ACCESS_TOKEN}" }
實務建議
個人 API key、token、provider、base URL、通知設定，放在 user-level config。
專案共享規則不要放在 user-level config，否則團隊其他人不會自動取得。
使用 profile 管理不同任務模式，例如 review、migration、debug、high-safety。
3.3 .codex/config.toml
功能定位
.codex/config.toml 是專案層級的 Codex 設定檔，用來定義與 repo 相關的設定覆蓋。它適合提交到版本控制，作為團隊共同遵守的 Codex 執行策略。

Codex 會讀取多層設定。一般而言，CLI flags 與 --config 覆蓋優先度最高，其次是 project config，再來是 profiles、user config、system config 與內建預設。

適合放入的內容
專案預設 model
專案 approval policy
專案 sandbox policy
專案 root markers
專案 instructions file
專案 hooks
與專案直接相關的 MCP server 設定
專案層級自訂 agent 設定
不建議放入的內容
個人 token
API key
私有 provider base URL
本機通知設定
telemetry routing
與特定開發者機器相關的設定
範例
model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "workspace-write"

model_instructions_file = "../AGENTS.md"
project_root_markers = [".git"]

[features]
hooks = true

[[hooks.PreToolUse]]
matcher = "^Bash$"

[[hooks.PreToolUse.hooks]]
type = "command"
command = "python .codex/hooks/pre_tool_use_policy.py"
timeout = 30
statusMessage = "Checking command policy"

[[hooks.Stop]]
matcher = ".*"

[[hooks.Stop.hooks]]
type = "command"
command = "bash .codex/hooks/stop-validation.sh"
timeout = 60
statusMessage = "Running final validation"
欄位說明
model
指定 Codex 預設使用的模型。

model = "gpt-5.5"
approval_policy
控制 Codex 在執行命令或工具前，何時需要要求使用者批准。

常見策略包括：

on-request：需要時請求批准，適合大多數開發情境。
never：不要求批准，風險較高，通常只適合受控環境。
更嚴格的策略可依團隊安全要求配置。
sandbox_mode
控制 Codex 可存取與修改的範圍。常見情境：

read-only：只允許讀取，適合 review 或分析。
workspace-write：允許在 workspace 內寫入，適合一般開發。
更寬鬆的模式應謹慎使用。
model_instructions_file
指定額外的模型指令檔。專案中通常可指向 AGENTS.md。

model_instructions_file = "../AGENTS.md"
project_root_markers
定義 Codex 判斷專案根目錄的標記。

project_root_markers = [".git", "package.json", "Directory.Build.props"]
實務建議
對企業專案而言，.codex/config.toml 建議納入版本控制，讓團隊所有人擁有一致的 Codex 執行邊界。涉及憑證、個人偏好或本機 provider 的設定，應留在 ~/.codex/config.toml。

3.4 .codex/hooks.json 與 Hooks
功能定位
Hooks 是 Codex 的生命週期擴充機制。你可以在 Codex 執行任務的特定階段，插入 deterministic scripts，用來做安全檢查、稽核、格式驗證、prompt 檢查、停止前驗證等。

Hooks 可以放在：

~/.codex/hooks.json
~/.codex/config.toml
<repo>/.codex/hooks.json
<repo>/.codex/config.toml
專案層級 Hooks 通常建議放在 .codex/hooks.json 或 .codex/config.toml，並搭配 .codex/hooks/ 存放實際腳本。

常見用途
禁止執行危險 Bash 指令
阻擋讀取 .env、private key、憑證檔
檢查 prompt 中是否意外包含 API key
在 Codex 停止前執行 lint 或 test
將對話或操作送到內部稽核系統
依照目前目錄注入額外提示
範例一：.codex/hooks.json
{
  "PreToolUse": [
    {
      "matcher": "^Bash$",
      "hooks": [
        {
          "type": "command",
          "command": "python .codex/hooks/pre_tool_use_policy.py",
          "timeout": 30,
          "statusMessage": "Checking Bash command policy"
        }
      ]
    }
  ],
  "Stop": [
    {
      "matcher": ".*",
      "hooks": [
        {
          "type": "command",
          "command": "bash .codex/hooks/stop-validation.sh",
          "timeout": 60,
          "statusMessage": "Running final validation"
        }
      ]
    }
  ]
}
範例二：.codex/hooks/pre_tool_use_policy.py
#!/usr/bin/env python3
import json
import re
import sys

payload = json.load(sys.stdin)
command = ""

try:
    command = payload.get("tool_input", {}).get("command", "")
except Exception:
    command = ""

blocked_patterns = [
    r"rm\s+-rf\s+/",
    r"git\s+push\s+--force",
    r"dropdb\b",
    r"DROP\s+DATABASE",
    r"cat\s+\.env",
    r"BEGIN\s+PRIVATE\s+KEY",
]

for pattern in blocked_patterns:
    if re.search(pattern, command, re.IGNORECASE):
        print(f"Blocked unsafe command: {command}", file=sys.stderr)
        sys.exit(1)

sys.exit(0)
範例三：.codex/hooks/stop-validation.sh
#!/bin/bash
set -e

if command -v dotnet >/dev/null 2>&1; then
  dotnet build
fi

if [ -f "package.json" ]; then
  npm test -- --runInBand
fi

exit 0
實務建議
Hooks 適合處理「不能只靠 AI 或人類記憶」的規則，例如：

不可洩漏敏感資訊
不可執行 destructive command
不可跳過格式檢查
不可在測試失敗時宣稱完成
對企業專案而言，建議至少建立一個 PreToolUse hook 與一個 Stop hook。

3.5 MCP 設定
功能定位
MCP（Model Context Protocol）讓 Codex 可以連接外部工具與 context，例如第三方文件、瀏覽器、Figma、GitHub、內部 API、資料庫查詢工具、issue 系統等。

Codex 支援在 CLI 與 IDE extension 中使用 MCP server。常見 MCP server 類型包括：

STDIO server：以本機 command 啟動。
Streamable HTTP server：透過網址連線。
支援 bearer token 或 OAuth 的 server。
常見用途
讀取 GitHub issue、PR、repo metadata
存取設計稿或產品文件
查詢內部 API 文件
連接瀏覽器或自動化工具
查詢 ticket 系統
查詢 schema metadata 或資料庫工具
範例一：STDIO MCP server
[mcp_servers.github]
command = "npx"
args = ["-y", "@modelcontextprotocol/server-github"]
env = { GITHUB_PERSONAL_ACCESS_TOKEN = "${GITHUB_PERSONAL_ACCESS_TOKEN}" }
範例二：HTTP MCP server
[mcp_servers.internal_docs]
url = "https://mcp.company.com/docs"
auth_token_env_var = "INTERNAL_DOCS_MCP_TOKEN"
範例三：依用途拆分 MCP server
[mcp_servers.github]
command = "npx"
args = ["-y", "@modelcontextprotocol/server-github"]
env = { GITHUB_PERSONAL_ACCESS_TOKEN = "${GITHUB_PERSONAL_ACCESS_TOKEN}" }

[mcp_servers.figma]
url = "https://mcp.company.com/figma"
auth_token_env_var = "FIGMA_MCP_TOKEN"

[mcp_servers.db_tools]
url = "https://mcp.company.com/database"
auth_token_env_var = "DB_TOOLS_MCP_TOKEN"
設計原則
不要硬編碼敏感資訊

Token、密碼、API key 應透過環境變數或安全的 credential manager 注入。

將外部能力明確分層

GitHub、設計工具、資料庫、內部文件、ticket 系統應拆成不同 MCP server，方便控管權限。

只配置必要工具

MCP server 的能力越多，Codex 可操作的外部範圍越大。企業專案應採最小權限原則。

區分 user-level 與 project-level

個人 token 與 credential 放在 user-level config；專案可共享的 server 名稱與用途，可以放在 project-level config。

3.6 .codex/rules/
功能定位
.codex/rules/ 用來放模組化規範文件。Codex 不一定會自動讀取整個目錄，因此建議在 AGENTS.md 中明確引用重要 rules，或在任務提示中要求 Codex 讀取對應規範。

適合拆分的規則類型
API 規範
Database 命名規範
錯誤處理規範
Logging 規範
Security 規範
前端元件規範
測試規範
Migration 規範
範例一：.codex/rules/api.md
# API Rules

適用範圍：`src/api/**`

所有 API 必須符合以下規範：

- 使用 DTO 作為 request / response model
- 不可直接回傳 Entity
- 回傳格式需為統一 envelope：

  ```json
  {
    "success": true,
    "data": {},
    "error": null
  }
所有輸入需做 validation
所有例外需記錄 log
不可把 internal exception message 直接回傳給外部使用者
### 範例二：`.codex/rules/db.md`

```md
# Database Rules

適用範圍：`src/database/**`、`migrations/**`

所有 SQL Server 物件需符合以下規範：

- Table 名稱使用 PascalCase
- Stored Procedure 使用 usp_ 前綴
- View 使用 vw_ 前綴
- 所有 migration script 必須可重複執行
- 禁止直接 drop production table
- 修改欄位型別時，必須確認既有資料轉換策略
範例三：.codex/rules/security.md
# Security Rules

- 禁止讀取、輸出或提交 `.env`、`*.pem`、`*.key`、credential 檔案
- 不可將 API key、token、password 寫入 source code
- 所有外部輸入都必須 validation
- SQL query 必須使用 parameterized query
- 不可在 log 中記錄 password、token、身分證字號、信用卡號
實務建議
對中大型專案而言，不建議把所有規範塞進 AGENTS.md。較好的方式是：

AGENTS.md 放總則與索引。
.codex/rules/ 放細節。
Codex 任務提示中明確要求讀取相關 rule。
3.7 .agents/skills/
功能定位
Agent Skills 用來擴充 Codex 的任務能力。每個 skill 是一個資料夾，裡面至少包含 SKILL.md。SKILL.md 需要包含 name 與 description，並提供 Codex 執行特定 workflow 所需的指令。

Skills 適合封裝可重複、步驟明確、需要一致執行品質的工作流程。

建議結構
.agents/
└── skills/
    ├── review/
    │   ├── SKILL.md
    │   ├── references/
    │   │   └── review-checklist.md
    │   └── scripts/
    │       └── collect-diff.sh
    │
    ├── migrate/
    │   ├── SKILL.md
    │   └── references/
    │       └── migration-rules.md
    │
    └── deploy/
        ├── SKILL.md
        ├── scripts/
        │   └── preflight.sh
        └── references/
            └── deployment-checklist.md
範例一：.agents/skills/review/SKILL.md
---
name: review
description: Review changed files before a pull request. Use when asked to inspect git diff, find risks, or prepare PR review notes.
---

# Review Workflow

1. 讀取 git status 與 git diff
2. 摘要本次變更目的
3. 檢查是否有 hard-coded secret
4. 檢查是否有 breaking change
5. 檢查是否符合命名規範
6. 檢查是否需要補測試
7. 依照 severity 分類問題
8. 產出 review summary 與 suggested fixes

# Output Format

- Summary
- High-risk issues
- Medium-risk issues
- Low-risk suggestions
- Missing tests
- Recommended next steps
範例二：.agents/skills/migrate/SKILL.md
---
name: migrate
description: Prepare and review database migration changes. Use when a task changes schema, stored procedures, seed data, or deployment scripts.
---

# Migration Workflow

1. 確認 schema 變更需求
2. 找出受影響 table、view、stored procedure、API、report
3. 建立 migration script
4. 確認 script 可重複執行
5. 檢查是否需要 data backfill
6. 檢查 rollback strategy
7. 更新 deployment note
8. 標示 production risk

# Rules

- 禁止 destructive migration，除非使用者明確批准
- 欄位 rename 必須確認所有外部依賴
- migration script 必須可重複執行
範例三：.agents/skills/deploy/SKILL.md
---
name: deploy
description: Prepare deployment checklist and preflight validation. Use when asked to prepare a release or deployment.
---

# Deployment Workflow

1. 確認 git working tree 狀態
2. 執行 build
3. 執行 test
4. 檢查 migration script
5. 檢查環境變數與 feature flags
6. 產出 deployment checklist
7. 產出 rollback checklist
8. 標示需要人工確認的步驟

# Safety

Codex 不應直接執行 production deployment，除非使用者明確要求，且 approval policy 允許。
設計原則
description 要清楚

Codex 會依照 skill 的描述判斷何時使用它。描述應包含明確觸發情境與邊界。

步驟要可執行

Skill 不應只是抽象原則，而應提供 Codex 可以遵循的操作流程。

副作用任務要明確限制

部署、刪除、migration、資料修復等任務應加上安全要求與人工確認點。

複雜資料放 references

很長的規範、checklist、範本，不要全部塞進 SKILL.md，可以放在 references/。

3.8 Subagents 與 .codex/agents/
功能定位
Subagents 用於把大型任務拆成多個專門代理平行處理，再由 Codex 彙整結果。這對大型 codebase 探索、多模組 review、跨領域分析、複雜 feature planning 很有幫助。

適合使用 subagents 的情境
同時分析 API、DB、Frontend、Security
大型 codebase 中尋找相關影響範圍
針對同一個 PR 進行多角度 review
將 migration、API contract、測試策略拆開分析
需要平行探索多個候選方案
不適合使用 subagents 的情境
小型修改
單一檔案 bug fix
簡單文件更新
token 成本敏感的任務
任務本身高度序列化，無法平行拆分
範例一：.codex/agents/db-agent.md
# db-agent

## Role

專責處理資料庫相關工作。

## Responsibilities

- schema 設計
- SQL 分析
- Stored Procedure review
- migration script 檢查
- data backfill 風險評估
- rollback strategy 檢查

## Review Focus

- 是否破壞既有資料
- 是否影響報表或外部整合
- migration 是否可重複執行
- 是否需要 downtime
範例二：.codex/agents/api-agent.md
# api-agent

## Role

專責處理 API 相關工作。

## Responsibilities

- request / response DTO 設計
- API validation 檢查
- response contract review
- Swagger / OpenAPI 文件一致性檢查
- backward compatibility 檢查

## Review Focus

- 是否破壞既有 client
- 是否洩漏 internal model
- error response 是否一致
- validation 是否完整
範例三：.codex/agents/security-agent.md
# security-agent

## Role

專責處理安全檢查。

## Responsibilities

- secret 偵測
- 權限設定檢查
- 危險指令檢查
- sensitive file exposure review
- injection risk review
- log exposure review

## Review Focus

- 是否有 hard-coded secret
- 是否讀取敏感檔案
- 是否將敏感資訊寫入 log
- 是否存在 SQL injection 或 command injection 風險
使用提示範例
請使用 subagents 平行檢查這次變更：

1. db-agent：檢查 migration 與資料相容性
2. api-agent：檢查 API contract 與 validation
3. security-agent：檢查 secret、權限與 injection 風險

最後請彙整成一份 review summary，並依照 High / Medium / Low 風險分類。
實務建議
Subagents 會消耗更多 tokens，且每個 subagent 都可能執行自己的工具操作。因此建議只在大型任務、平行探索或高風險 review 時使用。

3.9 docs/codex/workflows/
功能定位
docs/codex/workflows/ 用來存放不一定要做成 skill，但仍希望 Codex 參考的固定流程。它比較像是團隊流程文件，可以被 AGENTS.md 或 skill 引用。

常見用途
修 issue 流程
建立 release note 流程
準備部署流程
PR checklist
hotfix 流程
incident review 流程
範例一：docs/codex/workflows/fix-issue.md
# Fix Issue Workflow

1. 讀取 issue 描述與重現步驟
2. 找出相關檔案
3. 先寫 failing test 或補 regression test
4. 修改程式碼
5. 執行相關測試
6. 檢查 git diff
7. 產出修正摘要與風險說明
範例二：docs/codex/workflows/release-note.md
# Release Note Workflow

1. 讀取指定範圍內的 git log
2. 分類功能、修正、文件更新、重構、breaking changes
3. 將 commit message 改寫成使用者可理解的描述
4. 標示 migration、環境變數、手動部署步驟
5. 產出正式 release note
範例三：docs/codex/workflows/prepare-deploy.md
# Prepare Deploy Workflow

1. 確認 build 成功
2. 確認 test 通過
3. 確認 migration script 已準備
4. 確認環境變數設定
5. 確認 feature flag 狀態
6. 確認 rollback plan
7. 產出 deployment checklist
實務建議
如果某個流程只是文件，不需要 Codex 自動判斷何時啟用，可以放在 docs/codex/workflows/。如果希望 Codex 能在任務符合條件時自動使用，則適合做成 skill。

四、設定檔之間的關係
可以用以下方式理解各設定檔的職責：

AGENTS.md                    → 提供整體 context、架構原則、專案規範
~/.codex/config.toml          → 使用者層級設定與個人環境設定
.codex/config.toml            → 專案層級設定與團隊共用執行策略
.codex/hooks.json             → Codex 生命週期 hook 設定
.codex/hooks/                 → Hook 實際執行腳本
.codex/rules/                 → 模組化規範文件
.agents/skills/               → 可重複使用的 workflow 與能力封裝
.codex/agents/                → 自訂 subagent 角色說明或設定
MCP settings                  → 外部工具、文件、服務與 context 整合
docs/codex/workflows/         → 團隊流程文件與 checklist
設定載入優先順序
Codex 的設定會依來源分層載入。實務上可以這樣規劃：

CLI flags / --config          → 單次執行覆蓋
.codex/config.toml            → 專案層級設定
~/.codex/<profile>.config.toml → 指定 profile
~/.codex/config.toml          → 使用者層級設定
/etc/codex/config.toml        → 系統層級設定
built-in defaults             → 內建預設值
信任專案的影響
專案層級 .codex/ 設定通常需要在 trusted project 下才會載入。若專案未被信任，Codex 會忽略專案內的 .codex/config.toml、project-local hooks 與 project-local rules，但 user-level 與 system-level 設定仍可載入。

五、建議的最小配置與成長路徑
5.1 最小可用版本
AGENTS.md
適合：

個人專案
小型 PoC
初次導入 Codex
還沒有明確團隊規範的專案
此階段的重點是先讓 Codex 理解專案：

架構原則
coding conventions
測試要求
禁止事項
任務完成標準
5.2 基礎團隊版本
AGENTS.md
.codex/config.toml
.codex/hooks.json
.codex/hooks/
適合：

小型團隊
有固定 coding 規範
需要控制 Codex 權限與 sandbox
希望在 Codex 執行指令前後做安全檢查
此階段的重點是建立基本安全邊界：

approval policy
sandbox mode
project-level config
PreToolUse hook
Stop validation hook
5.3 中型專案版本
AGENTS.md
.codex/config.toml
.codex/hooks.json
.codex/hooks/
.codex/rules/
.agents/skills/
docs/codex/workflows/
適合：

有固定 review 流程
有 CI / lint / test 規範
有 migration 或部署流程
希望降低重複操作
需要更一致的 AI 協作結果
此階段的重點是流程標準化：

把 API、DB、Security 規則拆成 rules
把 review、migration、deployment 做成 skills
把 PR、release、deploy checklist 文件化
5.4 大型企業專案版本
AGENTS.md
.codex/config.toml
.codex/hooks.json
.codex/hooks/
.codex/rules/
.codex/agents/
.agents/skills/
docs/codex/workflows/
~/.codex/config.toml
MCP servers
適合：

多模組系統
有 DB / API / Security 分工
有外部整合需求
有嚴格權限控管需求
有內部文件、ticket、設計工具或資料庫工具需要整合
此階段的重點是治理與可控性：

明確區分 user-level 與 project-level config
將外部工具透過 MCP 分層管理
用 subagents 處理大型平行分析
用 hooks 固化安全與品質檢查
用 skills 固化高頻 workflow
六、實務配置範本
6.1 安全優先型 .codex/config.toml
model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "workspace-write"
model_instructions_file = "../AGENTS.md"

[features]
hooks = true

[[hooks.PreToolUse]]
matcher = "^Bash$"

[[hooks.PreToolUse.hooks]]
type = "command"
command = "python .codex/hooks/pre_tool_use_policy.py"
timeout = 30
statusMessage = "Checking command safety"

[[hooks.Stop]]
matcher = ".*"

[[hooks.Stop.hooks]]
type = "command"
command = "bash .codex/hooks/stop-validation.sh"
timeout = 60
statusMessage = "Running validation before completion"
6.2 Review 專用 Profile
可放在 ~/.codex/review.config.toml：

model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "read-only"

[features]
hooks = true
使用方式：

codex --profile review
6.3 Migration 專用 Profile
可放在 ~/.codex/migration.config.toml：

model = "gpt-5.5"
approval_policy = "on-request"
sandbox_mode = "workspace-write"

[features]
hooks = true
搭配提示：

請使用 migrate skill 檢查這次 schema 變更，並產出 migration script、rollback strategy 與 deployment note。
七、常見錯誤
7.1 把 AGENTS.md 寫成 README
AGENTS.md 應該放 Codex 需要遵守的開發指令，而不是一般使用者閱讀的產品介紹。README 可以說明如何啟動專案，AGENTS.md 則應說明 Codex 修改專案時不能違反什麼。

7.2 在專案設定中放入個人憑證
.codex/config.toml 若會提交到 Git，就不應包含 token、API key、password、private endpoint 等私有資訊。這類資訊應透過環境變數、credential manager 或 ~/.codex/config.toml 管理。

7.3 沒有設定 Hooks
只靠自然語言要求 Codex 不要做危險操作並不夠。對高風險專案，應用 Hooks 阻擋危險命令與敏感檔案存取。

7.4 Skills 太抽象
Skill 如果只寫「請仔細 review」，效果有限。好的 skill 應提供明確步驟、輸出格式、檢查清單與安全限制。

7.5 過早導入太多 subagents
Subagents 適合大型任務，但會增加 token 成本與執行複雜度。小型任務用單一 Codex 流程通常更有效率。

八、總結
Codex 的專案設定重點不在單一檔案，而在整體配置是否清楚分工。

從實務角度來看：

AGENTS.md 負責提供高價值 context 與專案規範。
~/.codex/config.toml 負責使用者層級偏好與本機環境設定。
.codex/config.toml 負責專案層級設定、approval、sandbox 與團隊共用策略。
Hooks 負責安全檢查、品質門檻與生命週期自動化。
MCP 負責外部工具、文件與服務整合。
.codex/rules/ 負責模組化規範。
.agents/skills/ 負責封裝可重複 workflow。
Subagents 負責大型任務的平行拆分與專業化分析。
docs/codex/workflows/ 負責團隊流程文件與 checklist。