<!-- ai-audit-reference -->
# ai-audit 进阶参考（Stage 3 按需加载）

> 只有在任务明确用到下面某一项时才读取对应小节；日常预检、主人验收、改动评审与零基础查词只需主 `SKILL.md`。

## 1. 零基础 AI 工程化大白话学习引擎（`auditkit learn` / MCP `explain_terms`）

面向不懂英语、不懂编程、不懂工程化的用户（0 Token，离线可用，全部附中文谐音、生活类比、AI 常见原话、反忽悠反问与一手出处）：

```bash
"{{PYTHON_BIN}}" {{BRIDGE_PY}} learn path                                         # 6 阶段学习路线与进度
"{{PYTHON_BIN}}" {{BRIDGE_PY}} learn term "幻觉" --mark-learned                   # 大白话精讲并记入学习日志
"{{PYTHON_BIN}}" {{BRIDGE_PY}} learn translate --text "<粘贴一段 AI 原话>"        # 黑话实时翻译机
"{{PYTHON_BIN}}" {{BRIDGE_PY}} learn quiz --stage 4 --show-answers                # 随堂自测题与解析
"{{PYTHON_BIN}}" {{BRIDGE_PY}} learn handbook --out "docs/零基础AI工程化手册.md"  # 导出离线手册
```

- 如有 MCP，优先调用只读工具 `explain_terms`（`action: path | term | translate | quiz`）。
- 普通审计默认不主动开课；仅当用户点名术语、粘贴不懂的话或要求讲解时触发（参见 `AGENTS.md` §8）。

## 2. 人类可读摘要输出（`--human`）

以下确定性命令默认输出 JSON（便于脚本/AI 解析），加上 `--human` 即可直接打印人类一眼看懂的中文摘要：

- `precheck --target "<目录>" --human`
- `deliverable-check --files "<文件>" --human`
- `review-change collect --target "<目录>" --human`
- `review-change adjudicate --cr-id "<cr_id>" --human`
- `score --slug "<slug>" --human`

## 3. 函数级臃肿线索与业务边界冻结样本

- 跑 `deepchecks` 后读 `modules.function_complexity`（启发式线索、非行业标准、不直接扣分；非 Python 文件列为未覆盖；lambda 单独计入 `lambda_functions`）。
- 边界样本冻结：`acceptance --slug "<slug>" --boundaries empty_input max_size invalid_input` → `evalset --slug "<slug>" --name main --files <主交付物...> --boundary empty_input=<样本路径>`（漏配判 `incomplete`；手改会被 `frozen_hash`/`samples_hash` v2 复算拒绝）。

## 4. IMPLEMENT 范围校验与安全开源

- `authorize --entry` 可选 `runtime_excludes`（如 `logs/*`，禁 `*`/`**` 通配或与 `allowed_paths` 重叠）；新一轮工作可用 `auditkit authorize --slug <slug> --suggest` 只读生成候选 `allowed_paths`。
- **安全开源**：`auditkit opensource` 默认只读演练，确认后才 `--apply`；必须复检敏感信息与本地路径，公开需人工确认。
- **SARIF 导出**：
  ```bash
  "{{PYTHON_BIN}}" {{AUDITKIT_PY}} --home "{{AI_AUDIT_HOME}}" sarif --slug "<slug>" --cr-id "<cr_id>" --out "<临时目录>/ai-audit.sarif"
  ```
  确定性规则 ID（`AIAUD001`–`AIAUD015`），详见 `docs/SARIF与GitHubAction.md`。
